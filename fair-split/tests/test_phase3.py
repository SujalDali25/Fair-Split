"""
Phase 3 integration test: calls the live /api/split endpoint with a synthetic
receipt image (a simple white JPEG with R1 text baked in) and the R1 description.

Run from fair-split/ folder:
    python tests/test_phase3.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import base64, io, json, urllib.request, urllib.error
from PIL import Image, ImageDraw, ImageFont

# ── Build a synthetic R1 receipt image ────────────────────────────────────────
def make_r1_receipt_b64() -> str:
    img = Image.new("RGB", (600, 500), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    lines = [
        "Brew & Bite Cafe, Koramangala, Bengaluru",
        "12 Mar 2026  Bill #0142",
        "",
        "Item                  Qty  Amount",
        "Cappuccino             1    180",
        "Grilled Chicken Sandwich 1  260",
        "Penne Arrabiata        1    320",
        "Fresh Lime Soda        1    120",
        "Brownie                1    160",
        "",
        "Subtotal                    1040",
        "Service 5%                    52",
        "GST                        54.60",
        "Round-off                   0.40",
        "Grand Total              Rs.1147",
    ]
    y = 20
    for line in lines:
        draw.text((20, y), line, fill=(0, 0, 0))
        y += 28

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


R1_DESCRIPTION = (
    "Three of us — Ravi, Neha, Sameer. "
    "Ravi had the cappuccino and the sandwich. "
    "Neha had the pasta and the lime soda. "
    "Sameer had the brownie. Sameer paid."
)

# ── POST to local server ───────────────────────────────────────────────────────
url = "http://127.0.0.1:8000/api/split"
payload = json.dumps({
    "receipt_base64": make_r1_receipt_b64(),
    "description": R1_DESCRIPTION,
}).encode("utf-8")

req = urllib.request.Request(
    url,
    data=payload,
    headers={"Content-Type": "application/json"},
    method="POST",
)

print(f"POST {url}")
print(f"Description: {R1_DESCRIPTION}\n")

try:
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read())
except urllib.error.HTTPError as e:
    body = json.loads(e.read())
    print(f"HTTP {e.code} error:")
    print(json.dumps(body, indent=2))
    sys.exit(1)

print("── API Response ─────────────────────────────────────────────────────")
print(json.dumps(body, indent=2, ensure_ascii=False))

# ── Basic assertions ───────────────────────────────────────────────────────────
print("\n── Assertions ───────────────────────────────────────────────────────")
errors = []

if "error" in body:
    errors.append(f"API returned error: {body['error']}")
else:
    # Output shape check
    for key in ["per_person", "grand_total", "reconciliation", "paid_by", "settle_up", "assumptions", "flags"]:
        if key not in body:
            errors.append(f"Missing key in response: {key}")

    # Reconciliation
    if body.get("reconciliation", {}).get("matches_bill") is False:
        errors.append("reconciliation.matches_bill is False — totals don't add up!")

    # Grand total
    if body.get("grand_total") != 1147:
        errors.append(f"grand_total expected 1147, got {body.get('grand_total')}")

    # Paid by
    if body.get("paid_by", "").lower() != "sameer":
        errors.append(f"paid_by expected 'Sameer', got '{body.get('paid_by')}'")

    # Settle-up: Ravi and Neha owe Sameer
    su_froms = {s["from"] for s in body.get("settle_up", [])}
    if "Ravi" not in su_froms:
        errors.append("settle_up missing Ravi")
    if "Neha" not in su_froms:
        errors.append("settle_up missing Neha")

if errors:
    print("FAILURES:")
    for e in errors:
        print(f"  ✗ {e}")
    sys.exit(1)
else:
    print("  ✓ All assertions passed — Phase 3 integration test PASSED!")
