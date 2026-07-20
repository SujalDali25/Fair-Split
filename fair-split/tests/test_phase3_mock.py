"""
Phase 3 mock integration test: bypasses Gemini by injecting a hardcoded
R1 extraction payload directly into run_calculator() and the flag/output logic.
This verifies the full pipeline without needing an API call.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from decimal import Decimal
from calculator import run_calculator

R1_EXTRACTED = {
    "line_items": [
        {"name": "Cappuccino",               "qty": 1, "total_price": 180},
        {"name": "Grilled Chicken Sandwich", "qty": 1, "total_price": 260},
        {"name": "Penne Arrabiata",          "qty": 1, "total_price": 320},
        {"name": "Fresh Lime Soda",          "qty": 1, "total_price": 120},
        {"name": "Brownie",                  "qty": 1, "total_price": 160},
    ],
    "printed_subtotal":       1040,
    "printed_service_charge":   52,
    "printed_gst":             54.60,
    "printed_discount":          0,
    "printed_round_off":         0.40,
    "printed_grand_total":    1147,
    "mentioned_people": ["Ravi", "Neha", "Sameer"],
    "paid_by": "Sameer",
    "ownership_clauses": [
        {"person": "Ravi",   "items": ["Cappuccino", "Grilled Chicken Sandwich"], "shared_with": None},
        {"person": "Neha",   "items": ["Penne Arrabiata", "Fresh Lime Soda"],     "shared_with": None},
        {"person": "Sameer", "items": ["Brownie"],                                "shared_with": None},
    ],
    "unassigned_items": [],
    "mentioned_but_not_on_bill": [],
    "assumptions": [],
}


def simulate_main_output(extracted: dict) -> dict:
    """Mirrors the logic inside main.py's split_bill() endpoint."""
    flags = []
    calc = run_calculator(extracted)

    paid_by = extracted.get("paid_by")
    if not paid_by:
        flags.append("No payer was specified in the description.")

    for item in extracted.get("unassigned_items", []):
        flags.append(f"'{item}' appears on the bill but was not assigned to anyone.")

    for item in extracted.get("mentioned_but_not_on_bill", []):
        flags.append(f"'{item}' mentioned in description but not found on bill.")

    for item in calc.get("unmatched_items", []):
        flags.append(f"'{item}' could not be matched to a bill line item.")

    printed_grand = calc["grand_total"]
    sum_of_totals = sum(calc["per_person_totals"].values())
    matches_bill = abs(sum_of_totals - printed_grand) <= Decimal("1")
    if not matches_bill:
        diff = sum_of_totals - printed_grand
        flags.append(f"Sum of per-person totals (₹{sum_of_totals}) != printed grand total (₹{printed_grand}).")

    item_sum = sum(Decimal(str(i["total_price"])) for i in extracted.get("line_items", []))
    printed_subtotal = Decimal(str(extracted.get("printed_subtotal", 0)))
    if printed_subtotal > 0 and abs(item_sum - printed_subtotal) > Decimal("1"):
        flags.append(f"Line items sum ₹{item_sum} != printed subtotal ₹{printed_subtotal}.")

    per_person_output = []
    for person in extracted.get("mentioned_people", []):
        items_list = [
            f"{it['name']} (₹{int(it['price'])})"
            for it in calc["person_items"].get(person, [])
        ]
        per_person_output.append({
            "name":           person,
            "items":          items_list,
            "subtotal":       int(calc["subtotals"].get(person, Decimal("0"))),
            "tax_share":      int(calc["tax_shares"].get(person, Decimal("0"))),
            "service_share":  int(calc["service_shares"].get(person, Decimal("0"))),
            "discount_share": int(calc["discount_shares"].get(person, Decimal("0"))),
            "total":          int(calc["per_person_totals"].get(person, Decimal("0"))),
        })

    return {
        "per_person":    per_person_output,
        "grand_total":   int(printed_grand),
        "reconciliation": {
            "sum_of_person_totals": int(sum_of_totals),
            "matches_bill":         matches_bill,
        },
        "paid_by":    paid_by,
        "settle_up":  calc["settle_up"],
        "assumptions": calc["assumptions"],
        "flags":      flags,
    }


import json
output = simulate_main_output(R1_EXTRACTED)
print("── Full Output JSON ─────────────────────────────────────────────────")
print(json.dumps(output, indent=2, ensure_ascii=False))

# ── Assertions ────────────────────────────────────────────────────────────────
print("\n── Assertions ───────────────────────────────────────────────────────")
errors = []

# Shape
for k in ["per_person", "grand_total", "reconciliation", "paid_by", "settle_up", "assumptions", "flags"]:
    if k not in output:
        errors.append(f"Missing key: {k}")

# Reconciliation
if not output["reconciliation"]["matches_bill"]:
    errors.append("matches_bill is False!")

if output["grand_total"] != 1147:
    errors.append(f"grand_total expected 1147, got {output['grand_total']}")

if output["paid_by"] != "Sameer":
    errors.append(f"paid_by expected 'Sameer', got '{output['paid_by']}'")

if output["flags"]:
    errors.append(f"Unexpected flags: {output['flags']}")

# Subtotals
sub_map = {p["name"]: p["subtotal"] for p in output["per_person"]}
if sub_map.get("Ravi") != 440:
    errors.append(f"Ravi subtotal expected 440, got {sub_map.get('Ravi')}")
if sub_map.get("Neha") != 440:
    errors.append(f"Neha subtotal expected 440, got {sub_map.get('Neha')}")
if sub_map.get("Sameer") != 160:
    errors.append(f"Sameer subtotal expected 160, got {sub_map.get('Sameer')}")

# Grand total integrity
total_check = sum(p["total"] for p in output["per_person"])
if total_check != 1147:
    errors.append(f"Sum of totals {total_check} != 1147")

# Settle-up
su_froms = {s["from"] for s in output["settle_up"]}
for expected in ["Ravi", "Neha"]:
    if expected not in su_froms:
        errors.append(f"settle_up missing {expected}")
if "Sameer" in su_froms:
    errors.append("Sameer (payer) should not appear in settle_up froms")

if errors:
    print("FAILURES:")
    for e in errors:
        print(f"  ✗ {e}")
    sys.exit(1)
else:
    print("  ✓ Output shape correct")
    print("  ✓ Grand total = 1147")
    print("  ✓ paid_by = Sameer")
    print("  ✓ Ravi subtotal = 440, Neha = 440, Sameer = 160")
    print("  ✓ Sum of per-person totals = 1147")
    print("  ✓ Settle-up: Ravi → Sameer, Neha → Sameer")
    print("  ✓ reconciliation.matches_bill = True")
    print("  ✓ No unexpected flags")
    print("\n  Phase 3 mock integration test PASSED!")
