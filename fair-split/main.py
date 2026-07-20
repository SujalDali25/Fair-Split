import os
import json
import base64
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import google.generativeai as genai
from decimal import Decimal

from image_utils import resize_base64_image
from prompt import RECEIPT_EXTRACTION_PROMPT
from calculator import run_calculator

load_dotenv()

app = FastAPI(title="Fair Split API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SplitRequest(BaseModel):
    receipt_base64: str
    description: str


# ── Gemini setup ──────────────────────────────────────────────────────────────
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)


# ── Helpers ───────────────────────────────────────────────────────────────────

def clean_json_response(raw_text: str) -> dict:
    """Strip markdown fences and parse JSON."""
    text = raw_text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return json.loads(text.strip())


def _int(value: Decimal) -> int:
    """Convert Decimal to int for JSON output."""
    return int(value)


@app.post("/api/split")
async def split_bill(request: SplitRequest):
    load_dotenv(override=True)
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY environment variable is missing.")
    genai.configure(api_key=api_key)

    if not request.receipt_base64.strip():
        raise HTTPException(status_code=422, detail="receipt_base64 must not be empty")
    if not request.description.strip():
        raise HTTPException(status_code=422, detail="description must not be empty")

    flags: list[str] = []
    assumptions: list[str] = []

    # ── Step 1: Resize image ──────────────────────────────────────────────────
    try:
        resized_b64 = resize_base64_image(request.receipt_base64)
        image_bytes = base64.b64decode(resized_b64)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")

    # ── Step 2: Call Gemini ───────────────────────────────────────────────────
    try:
        image_part = {"mime_type": "image/jpeg", "data": image_bytes}
        user_content = [
            RECEIPT_EXTRACTION_PROMPT,
            image_part,
            f"Description: {request.description}",
        ]

        model = genai.GenerativeModel(
            model_name="gemini-2.0-flash",
            generation_config={"response_mime_type": "application/json"},
        )
        response = model.generate_content(user_content)

        try:
            extracted = json.loads(response.text)
        except (json.JSONDecodeError, AttributeError):
            extracted = clean_json_response(response.text)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gemini API error: {str(e)}")

    # ── Step 3: Guard — no line items ─────────────────────────────────────────
    if not extracted.get("line_items"):
        return {
            "error": "Could not parse receipt",
            "flags": ["No line items extracted from image"],
            "assumptions": [],
        }

    # ── Step 4: Run calculator ────────────────────────────────────────────────
    calc = run_calculator(extracted)

    # ── Step 5: Build flags ───────────────────────────────────────────────────

    # Items on bill but not in any ownership clause
    unassigned_from_gemini = extracted.get("unassigned_items", [])
    for item in unassigned_from_gemini:
        flags.append(f"'{item}' appears on the bill but was not mentioned in the description — not assigned to anyone.")

    # Items in description but not found on bill
    for item in extracted.get("mentioned_but_not_on_bill", []):
        flags.append(f"'{item}' was mentioned in the description but does not match any item on the bill.")

    # No payer stated
    paid_by = extracted.get("paid_by")
    if not paid_by:
        flags.append("No payer was specified in the description. Settle-up cannot be computed.")

    # Items that ownership clauses referenced but calculator couldn't match to line items
    for item in calc.get("unmatched_items", []):
        flags.append(f"'{item}' was mentioned in the description but could not be matched to a bill line item.")

    # Reconciliation: sum of per-person totals vs printed grand total
    printed_grand = calc["grand_total"]
    sum_of_totals = sum(calc["per_person_totals"].values())
    matches_bill = abs(sum_of_totals - printed_grand) <= Decimal("1")
    if not matches_bill:
        diff = sum_of_totals - printed_grand
        flags.append(
            f"Sum of per-person totals (₹{sum_of_totals}) does not match the printed grand total (₹{printed_grand}). Discrepancy: ₹{abs(diff)}."
        )

    # Line-item sum vs printed subtotal
    item_sum = sum(Decimal(str(i["total_price"])) for i in extracted.get("line_items", []))
    printed_subtotal = Decimal(str(extracted.get("printed_subtotal", 0)))
    if printed_subtotal > 0 and abs(item_sum - printed_subtotal) > Decimal("1"):
        flags.append(
            f"Extracted line items sum to ₹{item_sum} but printed subtotal is ₹{printed_subtotal} — ₹{abs(item_sum - printed_subtotal)} unexplained."
        )

    # ── Step 6: Merge assumptions ─────────────────────────────────────────────
    assumptions = list(calc.get("assumptions", []))

    # ── Step 7: Build per_person output ──────────────────────────────────────
    per_person_output = []
    for person in extracted.get("mentioned_people", []):
        person_items = calc["person_items"].get(person, [])
        item_names = [
            f"{it['name']} (₹{int(it['price'])})" for it in person_items
        ]
        subtotal     = _int(calc["subtotals"].get(person, Decimal("0")))
        tax_share    = _int(calc["tax_shares"].get(person, Decimal("0")))
        svc_share    = _int(calc["service_shares"].get(person, Decimal("0")))
        disc_share   = _int(calc["discount_shares"].get(person, Decimal("0")))
        total        = _int(calc["per_person_totals"].get(person, Decimal("0")))

        per_person_output.append({
            "name":           person,
            "items":          item_names,
            "subtotal":       subtotal,
            "tax_share":      tax_share,
            "service_share":  svc_share,
            "discount_share": disc_share,
            "total":          total,
        })

    # ── Step 8: Build final response ──────────────────────────────────────────
    return {
        "per_person":    per_person_output,
        "grand_total":   _int(printed_grand),
        "reconciliation": {
            "sum_of_person_totals": _int(sum_of_totals),
            "matches_bill":         matches_bill,
        },
        "paid_by":       paid_by,
        "settle_up":     calc["settle_up"],
        "assumptions":   assumptions,
        "flags":         flags,
    }


# ── Static files + root ────────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def read_index():
    return FileResponse("static/index.html")
