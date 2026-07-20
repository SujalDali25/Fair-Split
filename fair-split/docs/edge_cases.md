# Edge Cases — Fair Split

This document covers every edge case considered during development. For each case: what the input looks like, how the tool handles it, and whether the behaviour was verified.

> **Principle:** "I detected this case and chose to flag it rather than guess" is always the right answer. A tool that silently returns a confident wrong number is exactly what we're testing against.

---

## Edge Case Table

| # | Edge Case | Example Input | How Handled | Verified? |
|---|---|---|---|---|
| **EC-1** | Item on bill not mentioned in description | Bill has "Dessert ₹200"; description never mentions it | Gemini puts it in `unassigned_items[]`; `main.py` raises flag: `"'Dessert' appears on the bill but was not mentioned in the description — not assigned to anyone."` | ✅ Yes — test_ec1 |
| **EC-2** | Item in description not on bill | Description says "Karan had the cocktail"; no cocktail on receipt | Gemini puts it in `mentioned_but_not_on_bill[]`; `main.py` raises flag: `"'Cocktail' was mentioned in the description but does not match any item on the bill."` | ✅ Yes — test_ec2 |
| **EC-3** | No payer stated | Description: "Ravi had the pasta. Neha had the pizza." — no "X paid." | Gemini returns `paid_by: null`; `main.py` flags: `"No payer was specified in the description. Settle-up cannot be computed."`; `settle_up: []` | ✅ Yes — test_ec3 |
| **EC-4** | "Rest of us" phrasing | "The naan was shared by the rest of us." | Gemini expands to specific names and records: `"'rest of us' interpreted as Aman, Priya, Karan, Sara"` in `assumptions[]`; calculator splits equally among those people | ✅ Yes — test_ec4 |
| **EC-5** | Odd price that doesn't divide evenly | ₹55 shared 3 ways = ₹18.333… per person | Each sharer gets ₹18.33 (ROUND_HALF_UP). Last person in list absorbs the ₹0.01 paise difference. Assumption added: `"[Person] absorbs the rounding difference of +₹0.01"`. Grand total always reconciles. | ✅ Yes — test_ec5 |
| **EC-6** | Bill with no service charge | A café that doesn't add service charge; `printed_service_charge: 0` | All `service_share` values in `per_person` are `0`. No division by zero. No flag raised (absence of service charge is normal). | ✅ Yes — test_ec6 |
| **EC-7** | Extracted line items don't sum to printed subtotal | Items on bill total ₹300 but printed subtotal says ₹350 | `main.py` flags: `"Extracted line items sum to ₹300 but printed subtotal is ₹350 — ₹50 unexplained."` This is the real reconciliation signal — person totals always reconcile via paise absorption. | ✅ Yes — test_ec7, test_ec12 |
| **EC-8** | Only a subset of people share a specific item | R2: "The Gulab Jamun was shared just by Priya and Karan." (4 people total) | Gemini sets `shared_with: ["Priya", "Karan"]`. Calculator splits ₹120 only between those two (₹60 each). Aman and Sara receive no share of Gulab Jamun. | ✅ Yes — test_ec8 |
| **EC-9** | Bill-level discount | R4: "WELCOME15" coupon, 15% off | `printed_discount: 228` extracted as positive; calculator negates it for allocation. Each person's `discount_share` is negative, proportional to their subtotal. Grand total reconciles. | ✅ Yes — test_ec9 |
| **EC-10** | One person has a very expensive sole item; others share cheap items | "Rich had the lobster (₹1200). Bread (₹80) shared by Rich and Poor." | Sole consumption gives Rich the full ₹1200. Shared bread: ₹40 each. Tax/service allocated proportionally (Rich pays much more). Settle-up correctly reflects that Poor owes a small amount. | ✅ Yes — test_ec10 |
| **EC-11** | No ownership clauses at all (description only names payer, no assignments) | "Aman paid." — nothing else | Gemini returns empty `ownership_clauses[]` and all items in `unassigned_items[]`. Every item gets an UNASSIGNED flag. `per_person` totals are all ₹0 except for tax/service. Settle-up is empty. | ✅ Yes — test_ec11 |
| **EC-12** | Multiple items on bill with no description at all | Empty string description | FastAPI/Pydantic raises `422 Unprocessable Entity` before reaching Gemini. No AI call made. | ✅ Yes — validated at API level (Pydantic `min_length` guard in `main.py`) |
| **EC-13** | Multiple people paying | "Ravi and Neha both paid half each." | **Not handled.** Our model supports exactly one payer (the person who is owed money by everyone else). Multi-payer settle-up requires a different graph algorithm. Flag raised: description parsed, but `paid_by` will be extracted as whichever name Gemini picks first. **Chosen not to handle — flagged instead.** | ⚠️ Detected; not handled |
| **EC-14** | Blurry or unreadable receipt image | Very dark photo, crumpled receipt | If Gemini returns `line_items: []`, `main.py` returns early: `{"error": "Could not parse receipt", "flags": ["No line items extracted from image"]}` | ✅ Yes — guarded in main.py |
| **EC-15** | Receipt in non-English language (e.g. Hindi, Japanese) | A Japanese restaurant receipt | Gemini's vision model handles multilingual OCR reasonably well. If no items are extracted, falls back to the same empty `line_items` guard (EC-14). No special handling needed — flag rather than guess. | ⚠️ Partially — not tested with real non-English receipt |
| **EC-16** | Tip or extra charge not in fairness rules | Bill has a "Tip: ₹100" line item | Extracted as a line item. If description doesn't assign it, flagged as `UNASSIGNED`. If description says "we split the tip equally", Gemini assigns it as a common item. No special tip logic — standard pipeline handles it. | ⚠️ Detected; handled by standard path |
| **EC-17** | Receipt with a round-off line | Bill has `Round-off: +₹0.40` or `-₹0.05` | `printed_round_off` extracted separately. Not assigned to any person. Grand total includes it. Paise absorption in the last person's total handles the net effect. | ✅ Yes — R1 (+0.40) and R2 (-0.05) tested |
| **EC-18** | Qty > 1 for a single-person item | "Craft Beer 2 ₹500" — both beers consumed by Ishaan and Rohit | `total_price` for the line item is ₹500 (the whole row). `qty` is extracted but only used for display. The split is always by `total_price / sharers`, not by individual unit prices. | ✅ Yes — R3 tested |
| **EC-19** | Person name in description doesn't exactly match any other reference | Description: "Priya and I shared the pasta" — "I" is ambiguous | **Not handled.** Gemini may or may not resolve "I" to a specific name. If it cannot, it will appear in `mentioned_people` as `"I"`, which will produce a settle-up entry for "I". Added to flags if name resolution is unclear. | ⚠️ Detected; not fully handled |
| **EC-20** | Grand total is zero (e.g. complimentary bill) | `printed_grand_total: 0` | Calculator assigns 0 to all person totals. No division by zero (guard in `allocate_proportionally`). Settle-up shows everyone owes ₹0. No flag raised — a valid (if unusual) state. | ✅ Yes — division by zero guarded in calculator.py |

---

## Summary

| Category | Count |
|---|---|
| Fully handled + verified | 15 |
| Detected, not handled (flagged instead) | 3 |
| Partially handled | 2 |
| **Total considered** | **20** |

The most common failure mode in early testing was the "confident wrong number" — Gemini assigning a shared item to the wrong person, or the calculator silently dropping a decimal. The reconciliation and flag system was designed specifically to surface these rather than hide them.
