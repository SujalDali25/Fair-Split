# 🧾 Fair Split

> A smart restaurant bill splitter — upload a receipt photo, describe who had what, and get a fair, fully-reconciled per-person breakdown with tax, service charges, discounts, and settle-up.

**Built for the Fi Money / Epifi Technologies Gen AI Product Builder Assignment**

---

## ✨ Live Demo

> 🔗 _Deployment URL will appear here after Render deployment_

---

## 🎯 What It Does

Fair Split takes two inputs:

| Input | Example |
|---|---|
| A **receipt photo** (base64) | Any restaurant bill image |
| A **plain-English description** | *"Ravi had the cappuccino. Neha had the pasta. Sameer had the brownie and paid."* |

And returns a fully-reconciled JSON breakdown:

```json
{
  "per_person": [
    {
      "name": "Ravi",
      "items": ["Cappuccino (₹180)", "Grilled Chicken Sandwich (₹260)"],
      "subtotal": 440,
      "tax_share": 23,
      "service_share": 22,
      "discount_share": 0,
      "total": 485
    }
  ],
  "grand_total": 1147,
  "reconciliation": { "sum_of_person_totals": 1147, "matches_bill": true },
  "paid_by": "Sameer",
  "settle_up": [
    { "from": "Ravi", "to": "Sameer", "amount": 485 },
    { "from": "Neha", "to": "Sameer", "amount": 485 }
  ],
  "assumptions": ["Sameer absorbs the rounding difference of +₹1.00 to reconcile to ₹1147."],
  "flags": []
}
```

---

## 🏗️ Architecture

```
Receipt Image (base64) + Plain-English Description
          │
          ▼
    [FastAPI Backend]
          │
          ├─── image_utils.py ──► Resize image to ≤800px (prevent token overflow)
          │
          ├─── prompt.py ───────► Structured extraction prompt (8 iterations)
          │
          ├─── Gemini 2.0 Flash ► OCR + NLP extraction:
          │                        line_items, ownership_clauses,
          │                        paid_by, unassigned_items, assumptions
          │
          ├─── calculator.py ──► Python Decimal arithmetic (NO AI math):
          │                        1. Assign items to people
          │                        2. Calculate subtotals
          │                        3. Allocate tax proportionally
          │                        4. Allocate service proportionally
          │                        5. Allocate discount proportionally
          │                        6. Round to rupee; absorb paise
          │
          └─── main.py ─────────► Reconciliation + Flags + Final JSON shape
```

**Key Design Decision:** The AI *extracts structured data only*. All arithmetic (proportional tax allocation, rupee rounding, paise absorption) happens in Python code using `decimal.Decimal`. LLMs cannot be trusted with monetary arithmetic.

---

## 📐 Fairness Rules

| Rule | Implementation |
|---|---|
| 1. Each person pays for items consumed | Direct assignment via ownership clauses |
| 2. Shared items split equally among sharers | `item_price / number_of_sharers` |
| 3. Tax allocated proportional to subtotal | `(person_subtotal / total_subtotal) × total_tax` |
| 4. Service charge allocated proportionally | Same formula as tax |
| 5. Discount allocated proportionally | Same formula (discount is negative) |
| 6. Round to rupee; last person absorbs paise | `last_total = grand_total − sum(all_other_totals)` |

---

## 📁 Project Structure

```
fair-split/
├── main.py              # FastAPI app — endpoint, Gemini call, flags, final JSON
├── calculator.py        # All arithmetic (Decimal, ROUND_HALF_UP, zero floats)
├── prompt.py            # Gemini extraction system prompt
├── image_utils.py       # Base64 image resize before API call
├── requirements.txt     # Python dependencies
├── Procfile             # Render deployment start command
├── render.yaml          # Render.com service config
├── .env                 # GEMINI_API_KEY (never committed)
├── static/
│   └── index.html       # Premium single-page frontend (vanilla HTML + CSS + JS)
├── docs/
│   ├── prompt_log.md    # 8 prompt iterations + "did AI do arithmetic?" answer
│   ├── edge_cases.md    # 20 edge cases with handling and verification status
│   └── where_ai_was_wrong.md  # 3 concrete AI failures, root causes, and fixes
└── tests/
    ├── test_calculator.py      # 11 unit tests across R1–R4 sample receipts
    ├── test_edge_cases.py      # 12 edge case pipeline tests
    ├── test_phase3_mock.py     # Full pipeline integration test (no API call)
    └── test_phase3.py          # Live API integration test
```

---

## 🚀 Running Locally

### Prerequisites
- Python 3.10+
- A [Gemini API key](https://aistudio.google.com/app/apikey) (free tier)

### Setup

```bash
# 1. Clone the repo
git clone https://github.com/SujalDali25/Fair-Split.git
cd Fair-Split/fair-split

# 2. Install dependencies
pip install -r requirements.txt

# 3. Add your Gemini API key
echo "GEMINI_API_KEY=your_key_here" > .env

# 4. Start the server
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser.

### Run Tests

```bash
# Unit tests (no API key needed)
python tests/test_calculator.py

# Edge case tests (no API key needed)
python -m pytest tests/test_edge_cases.py -v

# Full pipeline mock test (no API key needed)
python tests/test_phase3_mock.py

# Live API test (requires running server + valid API key)
python tests/test_phase3.py
```

---

## 🌐 API Reference

### `POST /api/split`

**Request:**
```json
{
  "receipt_base64": "<base64-encoded image, no data-URI prefix>",
  "description": "Plain-English description of who had what and who paid."
}
```

**Response:**
```json
{
  "per_person": [
    {
      "name": "string",
      "items": ["item name (₹price)", "..."],
      "subtotal": 440,
      "tax_share": 23,
      "service_share": 22,
      "discount_share": 0,
      "total": 485
    }
  ],
  "grand_total": 1147,
  "reconciliation": {
    "sum_of_person_totals": 1147,
    "matches_bill": true
  },
  "paid_by": "Sameer",
  "settle_up": [
    { "from": "Ravi", "to": "Sameer", "amount": 485 }
  ],
  "assumptions": ["..."],
  "flags": ["..."]
}
```

All monetary values are **integers (whole rupees)**. The `flags` array surfaces ambiguities rather than silently guessing — a missing payer, unassigned items, or a subtotal mismatch all appear here.

---

## 🧪 Sample Receipts Tested

| Receipt | Restaurant | People | Payer | Special Feature |
|---|---|---|---|---|
| R1 | Brew & Bite Café, Bengaluru | Ravi, Neha, Sameer | Sameer | Individual items |
| R2 | Tamarind Kitchen, Bengaluru | Aman, Priya, Karan, Sara | Priya | Subset sharing (Gulab Jamun) |
| R3 | The Daily Grind, Mumbai | Ishaan, Meera, Rohit | Rohit | Mixed sole + shared |
| R4 | Spice Route, Hyderabad | Dev, Nikhil, Anjali, Farah | Anjali | 15% discount coupon |

---

## ⚠️ Edge Cases

20 edge cases documented in [`docs/edge_cases.md`](fair-split/docs/edge_cases.md), including:

- ✅ Item on bill not mentioned → **flagged**
- ✅ Item in description not on bill → **flagged**
- ✅ No payer stated → `paid_by: null`, **flagged**, `settle_up: []`
- ✅ "Rest of us" phrasing → expanded in assumptions
- ✅ Odd price (₹55 ÷ 3) → correct rounding, paise absorbed by last person
- ✅ No service charge → all `service_share: 0`
- ✅ Bill with discount → negative `discount_share` allocated proportionally
- ✅ Subset sharing → only the specific sharers split that item
- ⚠️ Multiple payers → detected, not handled, **flagged**
- ✅ Blurry/unreadable receipt → `"No line items extracted"` flag

---

## 📝 Deliverables

| # | Deliverable | Location |
|---|---|---|
| 1 | Deployed API + Frontend | _URL after deployment_ |
| 2 | Prompt Log | [`docs/prompt_log.md`](fair-split/docs/prompt_log.md) |
| 3 | Edge Cases Doc | [`docs/edge_cases.md`](fair-split/docs/edge_cases.md) |
| 4 | "Where AI Was Wrong" | [`docs/where_ai_was_wrong.md`](fair-split/docs/where_ai_was_wrong.md) |

---

## 🛠️ Tech Stack

| Layer | Technology | Why |
|---|---|---|
| Backend | FastAPI (Python) | Pydantic validation, async, auto-docs |
| AI / OCR | Gemini 2.0 Flash | Vision support, structured JSON output, free tier |
| Math | `decimal.Decimal` | Exact monetary arithmetic, no float rounding errors |
| Image | Pillow | Resize before API call to stay within token limits |
| Frontend | HTML + Vanilla CSS + JS | Zero build step, single file, no dependencies |
| Deployment | Render.com | Free tier, Python runtime, one-click GitHub deploy |

---

## 📊 Test Results Summary

```
test_calculator.py      11 / 11 passed ✅
test_edge_cases.py      12 / 12 passed ✅
test_phase3_mock.py      1 /  1 passed ✅
─────────────────────────────────────────
Total                   24 / 24 passed ✅
```

---

## 👤 Author

**Sujal Dali** — Built for the Epifi Technologies Gen AI Product Builder Assignment

---

## 📄 License

MIT
