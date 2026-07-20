# PRD: Fair Split

## What We Are Building
A deployed API + minimal frontend that splits a restaurant bill fairly.
- Input: Photo of a receipt (base64) + plain-English description of who had what
- Output: Per-person breakdown with tax, service, discount, and settle-up

## Target User
Fi Money engineering evaluators reviewing this assignment.

## Core Features
1. Vision-based receipt parsing (extract items, prices, subtotal, tax, service, discount, grand total)
2. Natural language description parsing (extract people, item ownership, payer)
3. Fairness calculation engine (5 strict rules)
4. Reconciliation checker (sum of person totals vs grand total)
5. Flag system (surface ambiguities instead of guessing)
6. Settle-up calculator (who owes whom)
7. Minimal frontend (upload image, paste description, see result table)

## Non-Goals (Do NOT Build These)
- No authentication
- No database or persistence
- No bill history
- No user accounts
- No payment integration

## Fairness Rules (Mandatory)
1. Each person pays for items they consumed
2. Shared items split equally among the specific sharers
3. Tax + service charge allocated proportional to pre-tax subtotal
4. Bill-level discount allocated proportional to subtotal
5. Round to the rupee; state who absorbs leftover paise in assumptions

## Success Criteria
- Exact JSON output shape match
- All 4 sample receipts (R1-R4) produce correct results
- Edge cases are flagged, not silently guessed
- Reconciliation catches arithmetic mismatches
- Deployed and accessible via URL
