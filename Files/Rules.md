# Rules: Fair Split

## What To Use
- Python's `decimal.Decimal` for ALL monetary calculations. Never use float.
- `ROUND_HALF_UP` rounding mode for rupee rounding.
- FastAPI's `BaseModel` (Pydantic) for request/response validation.
- Pillow to resize images to max 800px width before base64 encoding.
- `google-generativeai` SDK with `response_mime_type="application/json"` for structured output.
- Environment variables (`.env`) for API keys. Never hardcode.

## What To Avoid
- Do NOT let the AI model do any arithmetic. Not even simple addition.
- Do NOT use float for money anywhere. Ever.
- Do NOT guess when data is ambiguous. Flag it.
- Do NOT assume a payer if none is stated.
- Do NOT assign unmentioned items to anyone. Flag them as unassigned.
- Do NOT wrap the API JSON response in markdown backticks.
- Do NOT build a React/Vue/Next.js frontend. Single HTML file only.
- Do NOT add authentication, database, or persistence.
- Do NOT send raw 5MB+ photos to Gemini. Resize first.

## Error Handling
- If Gemini returns invalid JSON: catch `json.JSONDecodeError`, strip markdown backticks, retry once. If still fails, return error response with flags.
- If image fails to decode: return `{"error": "Invalid image data"}`.
- If no items are extracted: return `{"error": "Could not parse receipt", "flags": ["No line items extracted from image"]}`.
- If reconciliation fails (`sum != grand_total`): do NOT silently fix it. Set `matches_bill: false` and add a flag.

## AI Boundaries
### AI CAN:
- Read the receipt image and extract text
- Identify item names, quantities, prices
- Identify subtotal, tax, service charge, discount, grand total
- Parse the description to find people's names
- Parse ownership ("Ravi had the pasta", "shared by Priya and Karan")
- Identify who paid the bill
- Expand "rest of us" to specific names
- Identify items on the bill not mentioned in description

### AI CANNOT:
- Calculate tax shares
- Calculate proportional splits
- Round numbers
- Decide who absorbs paise
- Reconcile totals

All of the above MUST be done in Python code.

## Fairness Rule Implementation
1. Shared item price split: `item_price / number_of_sharers` per person
2. Tax share: `(person_subtotal / total_subtotal) * total_tax`
3. Service share: `(person_subtotal / total_subtotal) * total_service`
4. Discount share: `(person_subtotal / total_subtotal) * discount_amount` (negative number)
5. Rounding: Round each person's final total to nearest rupee. Last person absorbs the difference: `last_person_total = grand_total - sum(all_other_totals)`
   This rounding absorption must be stated in the assumptions array.

## Input Validation
- `receipt_base64` must be a non-empty string
- `description` must be a non-empty string
- Reject missing fields with 422 (Pydantic handles this)
