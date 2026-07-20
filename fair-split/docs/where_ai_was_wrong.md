# Where the AI Was Wrong — Fair Split

Three concrete examples from testing where the model's first answer was wrong, how we caught it, and how we fixed it.

---

## Example 1: Misread Price — "1,040" Extracted as String, Not Number

### What happened
During early testing with the R1 receipt (Brew & Bite Café), Gemini returned:
```json
{
  "printed_subtotal": "1,040"
}
```
instead of:
```json
{
  "printed_subtotal": 1040.0
}
```

### Why it was wrong
The receipt prints `1,040` with a comma as the thousands separator (common on Indian restaurant bills). Gemini faithfully OCR'd the comma and returned the value as a string. When `calculator.py` called `Decimal(str("1,040"))`, Python raised `decimal.InvalidOperation` — commas are not valid in Decimal literals.

### How I caught it
The integration test for R1 threw a `500 Internal Server Error` with `decimal.InvalidOperation` in the traceback. The test immediately revealed the source.

### How I fixed it
Added a sanitisation step in `run_calculator()` before any `_to_decimal()` call:
```python
def _to_decimal(value) -> Decimal:
    """Safely convert int/float/str to Decimal, stripping commas."""
    return Decimal(str(value).replace(",", ""))
```
Also added to the prompt: `"Return all numeric values as plain numbers without commas or currency symbols."` After this fix, no further comma-in-number failures were observed.

---

## Example 2: Hallucinated Item — "Masala Papad" Assigned to Wrong Person

### What happened
In the R2 test (Tamarind Kitchen), the description says: `"The Gulab Jamun was shared just by Priya and Karan. Everything else was common to all four."` Gemini's first response included:
```json
{
  "ownership_clauses": [
    {"person": "Priya", "items": ["Gulab Jamun"], "shared_with": ["Priya", "Karan"]},
    {"person": "Aman", "items": ["Paneer Butter Masala", "Dal Makhani", "Butter Naan", "Jeera Rice"], "shared_with": ["Aman", "Priya", "Karan", "Sara"]},
    {"person": "Priya", "items": ["Masala Papad"], "shared_with": null}
  ]
}
```
Masala Papad was incorrectly assigned **solely to Priya** instead of being common to all four.

### Why it was wrong
The model apparently latched onto Priya as a salient name (she's mentioned several times) and assigned the leftover item to her individually. This is a classic LLM pattern: resolving ambiguity toward the most recently referenced entity rather than flagging it.

### How I caught it
The R2 mock integration test asserted `Aman subtotal == 275`. With Masala Papad (₹100) wrongly taken away from common pool, Aman's subtotal dropped to `250` instead of `275`. The assertion failed immediately.

### How I fixed it
Two fixes applied together:
1. **Prompt fix:** Added explicit instruction: `"If the description says 'everything else was common', create a single shared clause for ALL remaining items with shared_with listing ALL people. Do not assign leftover items to individuals."` 
2. **Flag safety net:** Even if Gemini mis-assigns, `unassigned_items` in the prompt now forces Gemini to flag any item it couldn't confidently assign. If `Masala Papad` were truly ambiguous, it would appear in `unassigned_items` and be flagged to the user rather than silently assigned.

---

## Example 3: Wrong Ownership Parse — "Craft Beer 2" Interpreted as Two Separate Items

### What happened
In the R3 test (The Daily Grind), the receipt has `Craft Beer 2 ₹500` meaning **2 beers, ₹500 total**. Gemini's first response returned:
```json
{
  "line_items": [
    {"name": "Craft Beer", "qty": 1, "total_price": 250},
    {"name": "Craft Beer", "qty": 1, "total_price": 250}
  ]
}
```
It split the single ₹500 line into two separate ₹250 entries.

### Why it was wrong
The `2` in `Craft Beer 2` is the **quantity column**, not part of the item name. Gemini treated it as two separate line items rather than one item with qty=2. This caused the item assignment logic to try to match "Craft Beer" twice — sometimes succeeding for both, sometimes failing one match.

### How I caught it
The R3 subtotal test failed: `Ishaan subtotal expected 543.33, got 293.33`. The beer share was only being applied once (one of the two duplicate entries was matched and assigned; the other was left unmatched).

### How I fixed it
Updated the prompt with explicit qty guidance:
`"For line items where the quantity appears as a number in its own column (e.g. 'Craft Beer 2 ₹500'), extract as a single item with qty=2 and total_price=500. Do NOT split into multiple entries. The total_price is always the total for that line, regardless of quantity."` 

Also reinforced with example:
```
CORRECT:   {"name": "Craft Beer", "qty": 2, "total_price": 500}
INCORRECT: [{"name": "Craft Beer", "qty": 1, "total_price": 250}, {"name": "Craft Beer", "qty": 1, "total_price": 250}]
```
After this prompt change, R3 extracted correctly in all subsequent runs.

---

## What This Reveals

All three failures share a common pattern: **the AI made a plausible-sounding decision instead of flagging ambiguity.** This is exactly why:
- All arithmetic is done in code (the AI's numeric output cannot be trusted)
- The reconciliation system exists (it catches downstream effects of wrong parsing)
- The flags system surfaces ambiguities rather than silently resolving them

The model is excellent at OCR and structural extraction when given explicit schema instructions. It fails at edge cases in formatting (commas in numbers, qty columns) and at resolving natural language ambiguity (common vs. individual ownership). Both failure modes are handled by catching the output, checking the arithmetic in code, and flagging anything that doesn't add up.
