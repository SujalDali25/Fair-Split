"""
Phase 5: Edge Case Tests
Tests all edge cases at the pipeline level (mock Gemini payloads → run_calculator + flag logic).
Run: python -m pytest tests/test_edge_cases.py -v
Or:  python tests/test_edge_cases.py
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from decimal import Decimal
from calculator import run_calculator

# ── Shared flag/assumption builder (mirrors main.py) ─────────────────────────

def simulate_output(extracted: dict) -> dict:
    flags = []
    calc = run_calculator(extracted)

    paid_by = extracted.get("paid_by")
    if not paid_by:
        flags.append("NO_PAYER")

    for item in extracted.get("unassigned_items", []):
        flags.append(f"UNASSIGNED:{item}")

    for item in extracted.get("mentioned_but_not_on_bill", []):
        flags.append(f"NOT_ON_BILL:{item}")

    for item in calc.get("unmatched_items", []):
        flags.append(f"UNMATCHED:{item}")

    printed_grand = calc["grand_total"]
    sum_of_totals = sum(calc["per_person_totals"].values())
    matches_bill = abs(sum_of_totals - printed_grand) <= Decimal("1")
    if not matches_bill:
        flags.append(f"RECON_MISMATCH:{sum_of_totals}!={printed_grand}")

    item_sum = sum(Decimal(str(i["total_price"])) for i in extracted.get("line_items", []))
    printed_sub = Decimal(str(extracted.get("printed_subtotal", 0)))
    if printed_sub > 0 and abs(item_sum - printed_sub) > Decimal("1"):
        flags.append(f"SUBTOTAL_MISMATCH:{item_sum}!={printed_sub}")

    return {
        "per_person_totals": calc["per_person_totals"],
        "subtotals": calc["subtotals"],
        "settle_up": calc["settle_up"],
        "assumptions": calc["assumptions"],
        "grand_total": printed_grand,
        "sum_of_totals": sum_of_totals,
        "matches_bill": matches_bill,
        "flags": flags,
        "discount_shares": calc["discount_shares"],
        "service_shares": calc["service_shares"],
    }


# ─────────────────────────────────────────────────────────────────────────────
# EC-1: Item on bill not mentioned in description → flagged as unassigned
# ─────────────────────────────────────────────────────────────────────────────
def test_ec1_unassigned_item():
    """Bill has 'Dessert' but description doesn't mention it."""
    extracted = {
        "line_items": [
            {"name": "Pasta",   "qty": 1, "total_price": 300},
            {"name": "Dessert", "qty": 1, "total_price": 200},  # not mentioned
        ],
        "printed_subtotal": 500, "printed_service_charge": 25,
        "printed_gst": 26, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 551,
        "mentioned_people": ["Alice", "Bob"],
        "paid_by": "Alice",
        "ownership_clauses": [
            {"person": "Alice", "items": ["Pasta"], "shared_with": None},
        ],
        "unassigned_items": ["Dessert"],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    assert any("UNASSIGNED:Dessert" in f for f in out["flags"]), \
        f"Expected UNASSIGNED:Dessert flag, got: {out['flags']}"
    print("  PASS  EC-1: Unassigned bill item flagged correctly")


# ─────────────────────────────────────────────────────────────────────────────
# EC-2: Item mentioned in description not on bill → flagged
# ─────────────────────────────────────────────────────────────────────────────
def test_ec2_mentioned_not_on_bill():
    extracted = {
        "line_items": [
            {"name": "Burger", "qty": 1, "total_price": 250},
        ],
        "printed_subtotal": 250, "printed_service_charge": 12.5,
        "printed_gst": 13, "printed_discount": 0, "printed_round_off": 0.50,
        "printed_grand_total": 276,
        "mentioned_people": ["Raj"],
        "paid_by": "Raj",
        "ownership_clauses": [
            {"person": "Raj", "items": ["Burger"], "shared_with": None},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": ["Cocktail"],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    assert any("NOT_ON_BILL:Cocktail" in f for f in out["flags"]), \
        f"Expected NOT_ON_BILL:Cocktail flag, got: {out['flags']}"
    print("  PASS  EC-2: Mentioned-but-not-on-bill item flagged correctly")


# ─────────────────────────────────────────────────────────────────────────────
# EC-3: No payer stated → paid_by null, flagged
# ─────────────────────────────────────────────────────────────────────────────
def test_ec3_no_payer():
    extracted = {
        "line_items": [
            {"name": "Pizza", "qty": 1, "total_price": 400},
        ],
        "printed_subtotal": 400, "printed_service_charge": 20,
        "printed_gst": 21, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 441,
        "mentioned_people": ["Kiran", "Dev"],
        "paid_by": None,  # no payer stated
        "ownership_clauses": [
            {"person": "Kiran", "items": ["Pizza"], "shared_with": ["Kiran", "Dev"]},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    assert "NO_PAYER" in out["flags"], f"Expected NO_PAYER flag, got: {out['flags']}"
    assert out["settle_up"] == [], f"settle_up should be empty when no payer, got: {out['settle_up']}"
    print("  PASS  EC-3: No payer → flagged and settle_up empty")


# ─────────────────────────────────────────────────────────────────────────────
# EC-4: "Rest of us" expanded in assumptions
# ─────────────────────────────────────────────────────────────────────────────
def test_ec4_rest_of_us_assumption():
    """Gemini should expand 'rest of us' and record it in assumptions."""
    extracted = {
        "line_items": [
            {"name": "Naan",  "qty": 4, "total_price": 160},
            {"name": "Dal",   "qty": 1, "total_price": 220},
        ],
        "printed_subtotal": 380, "printed_service_charge": 19,
        "printed_gst": 20, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 419,
        "mentioned_people": ["Aman", "Priya", "Karan"],
        "paid_by": "Aman",
        "ownership_clauses": [
            {
                "person": "Aman",
                "items": ["Naan", "Dal"],
                "shared_with": ["Aman", "Priya", "Karan"],
            }
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": ["'rest of us' interpreted as Aman, Priya, Karan"],
    }
    out = simulate_output(extracted)
    assert any("rest of us" in a for a in out["assumptions"]), \
        f"Expected 'rest of us' in assumptions, got: {out['assumptions']}"
    # All three should share equally
    assert out["subtotals"]["Aman"]  == out["subtotals"]["Priya"] == out["subtotals"]["Karan"], \
        f"Subtotals should be equal: {out['subtotals']}"
    print("  PASS  EC-4: 'rest of us' assumption preserved and equal shares confirmed")


# ─────────────────────────────────────────────────────────────────────────────
# EC-5: Odd price split (₹55 ÷ 3) → rounding handled with paise absorption
# ─────────────────────────────────────────────────────────────────────────────
def test_ec5_odd_price_split():
    """₹55 split 3 ways = ₹18.33 each at item level; grand total must still reconcile."""
    extracted = {
        "line_items": [
            {"name": "Shared Snack", "qty": 1, "total_price": 55},
        ],
        "printed_subtotal": 55, "printed_service_charge": 0,
        "printed_gst": 0, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 55,
        "mentioned_people": ["X", "Y", "Z"],
        "paid_by": "X",
        "ownership_clauses": [
            {"person": "X", "items": ["Shared Snack"], "shared_with": ["X", "Y", "Z"]},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    # Grand total must reconcile regardless of rounding
    assert out["matches_bill"], \
        f"matches_bill should be True; sum={out['sum_of_totals']}, grand={out['grand_total']}"
    # Paise absorption should be noted
    assert any("absorbs" in a for a in out["assumptions"]), \
        f"Expected paise absorption assumption, got: {out['assumptions']}"
    print("  PASS  EC-5: Odd split (₹55÷3) reconciles and paise absorption noted")


# ─────────────────────────────────────────────────────────────────────────────
# EC-6: No service charge on bill → service_share = 0 for everyone
# ─────────────────────────────────────────────────────────────────────────────
def test_ec6_no_service_charge():
    extracted = {
        "line_items": [
            {"name": "Coffee", "qty": 2, "total_price": 300},
        ],
        "printed_subtotal": 300, "printed_service_charge": 0,  # no service charge
        "printed_gst": 15, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 315,
        "mentioned_people": ["Alice", "Bob"],
        "paid_by": "Bob",
        "ownership_clauses": [
            {"person": "Alice", "items": ["Coffee"], "shared_with": ["Alice", "Bob"]},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    for person in ["Alice", "Bob"]:
        svc = out["service_shares"].get(person, Decimal("0"))
        assert svc == Decimal("0"), f"{person} service_share should be 0, got {svc}"
    print("  PASS  EC-6: No service charge → all service_shares = 0")


# ─────────────────────────────────────────────────────────────────────────────
# EC-7: Reconciliation — line items don't add up to printed subtotal
# ─────────────────────────────────────────────────────────────────────────────
def test_ec7_reconciliation_mismatch():
    """
    Design note: The calculator intentionally sets sum_of_person_totals == grand_total
    via paise absorption (last person absorbs the difference). This means per-person
    totals always reconcile to grand_total by construction.

    What CAN mismatch: the extracted line-item sum vs the printed subtotal on the bill.
    If items on the bill sum to ₹300 but the printed subtotal says ₹320, that ₹20 is
    unexplained and must be flagged (SUBTOTAL_MISMATCH).

    This test verifies that case.
    """
    extracted = {
        "line_items": [
            {"name": "Soup",  "qty": 1, "total_price": 150},
            {"name": "Salad", "qty": 1, "total_price": 150},
        ],
        "printed_subtotal": 350,   # items sum to 300, but bill says 350 → ₹50 unexplained
        "printed_service_charge": 17,
        "printed_gst": 18, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 385,
        "mentioned_people": ["Tom"],
        "paid_by": "Tom",
        "ownership_clauses": [
            {"person": "Tom", "items": ["Soup", "Salad"], "shared_with": None},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    # Line items (300) vs printed subtotal (350) → SUBTOTAL_MISMATCH expected
    assert any("SUBTOTAL_MISMATCH" in f for f in out["flags"]), \
        f"Expected SUBTOTAL_MISMATCH flag, got: {out['flags']}"
    print("  PASS  EC-7: Subtotal mismatch (items ≠ printed subtotal) detected and flagged")


# ─────────────────────────────────────────────────────────────────────────────
# EC-8: Subset sharing (R2-style: only 2 of 4 share Gulab Jamun)
# ─────────────────────────────────────────────────────────────────────────────
def test_ec8_subset_sharing():
    """Gulab Jamun (₹120) shared only by Priya & Karan; rest is common to all 4."""
    extracted = {
        "line_items": [
            {"name": "Dal Makhani",  "qty": 1, "total_price": 260},
            {"name": "Jeera Rice",   "qty": 1, "total_price": 180},
            {"name": "Gulab Jamun",  "qty": 2, "total_price": 120},
        ],
        "printed_subtotal": 560, "printed_service_charge": 28,
        "printed_gst": 29, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 617,
        "mentioned_people": ["Aman", "Priya", "Karan", "Sara"],
        "paid_by": "Priya",
        "ownership_clauses": [
            # Common items
            {
                "person": "Aman",
                "items": ["Dal Makhani", "Jeera Rice"],
                "shared_with": ["Aman", "Priya", "Karan", "Sara"],
            },
            # Subset: only Priya & Karan share Gulab Jamun
            {
                "person": "Priya",
                "items": ["Gulab Jamun"],
                "shared_with": ["Priya", "Karan"],
            },
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    # Aman and Sara should NOT have Gulab Jamun share
    # Common (440) / 4 = 110 each; GJ (120) / 2 = 60 each (Priya & Karan)
    assert out["subtotals"]["Aman"]  == Decimal("110"), f"Aman={out['subtotals']['Aman']}"
    assert out["subtotals"]["Sara"]  == Decimal("110"), f"Sara={out['subtotals']['Sara']}"
    assert out["subtotals"]["Priya"] == Decimal("170"), f"Priya={out['subtotals']['Priya']}"
    assert out["subtotals"]["Karan"] == Decimal("170"), f"Karan={out['subtotals']['Karan']}"
    print("  PASS  EC-8: Subset sharing — Gulab Jamun split only between Priya & Karan")


# ─────────────────────────────────────────────────────────────────────────────
# EC-9: Discount bill (R4-style: 15% off)
# ─────────────────────────────────────────────────────────────────────────────
def test_ec9_discount_allocation():
    """Discount (₹228) allocated proportionally to subtotals; discount_shares are negative."""
    extracted = {
        "line_items": [
            {"name": "Chicken Biryani", "qty": 2, "total_price": 560},
            {"name": "Veg Biryani",     "qty": 1, "total_price": 240},
            {"name": "Raita",           "qty": 2, "total_price": 120},
        ],
        "printed_subtotal": 920, "printed_service_charge": 46,
        "printed_gst": 39, "printed_discount": 138,  # 15% of 920
        "printed_round_off": 0, "printed_grand_total": 767,
        "mentioned_people": ["Dev", "Nikhil", "Anjali"],
        "paid_by": "Anjali",
        "ownership_clauses": [
            {"person": "Dev",    "items": ["Chicken Biryani"], "shared_with": ["Dev", "Nikhil"]},
            {"person": "Anjali", "items": ["Veg Biryani"],     "shared_with": None},
            {"person": "Dev",    "items": ["Raita"],           "shared_with": ["Dev", "Nikhil", "Anjali"]},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    # All discount shares must be negative (discount reduces total)
    for person in ["Dev", "Nikhil", "Anjali"]:
        disc = out["discount_shares"].get(person, Decimal("0"))
        assert disc < Decimal("0"), f"{person} discount_share should be negative, got {disc}"
    # Grand total must reconcile
    assert out["matches_bill"], \
        f"matches_bill should be True; sum={out['sum_of_totals']}, grand={out['grand_total']}"
    print("  PASS  EC-9: Discount shares are all negative and grand total reconciles")


# ─────────────────────────────────────────────────────────────────────────────
# EC-10: Sole consumption — one person gets the whole expensive item
# ─────────────────────────────────────────────────────────────────────────────
def test_ec10_sole_consumption():
    """One person had an expensive item alone; others had cheap shared items."""
    extracted = {
        "line_items": [
            {"name": "Lobster",  "qty": 1, "total_price": 1200},
            {"name": "Bread",    "qty": 1, "total_price": 80},
        ],
        "printed_subtotal": 1280, "printed_service_charge": 64,
        "printed_gst": 67, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 1411,
        "mentioned_people": ["Rich", "Poor"],
        "paid_by": "Rich",
        "ownership_clauses": [
            {"person": "Rich", "items": ["Lobster"],  "shared_with": None},
            {"person": "Rich", "items": ["Bread"],    "shared_with": ["Rich", "Poor"]},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    # Rich: 1200 + 40 = 1240; Poor: 40
    assert out["subtotals"]["Rich"] == Decimal("1240"), f"Rich={out['subtotals']['Rich']}"
    assert out["subtotals"]["Poor"] == Decimal("40"),   f"Poor={out['subtotals']['Poor']}"
    # Poor owes Rich (their share of bill)
    su = out["settle_up"]
    assert any(s["from"] == "Poor" and s["to"] == "Rich" for s in su), \
        f"Expected Poor→Rich in settle_up, got: {su}"
    print("  PASS  EC-10: Sole consumption — correct split between Rich and Poor")


# ─────────────────────────────────────────────────────────────────────────────
# EC-11: All items unassigned (everyone ate something, nothing mentioned)
# ─────────────────────────────────────────────────────────────────────────────
def test_ec11_all_items_unassigned():
    """Description only names payer; no ownership clauses at all."""
    extracted = {
        "line_items": [
            {"name": "Pasta", "qty": 1, "total_price": 300},
            {"name": "Pizza", "qty": 1, "total_price": 400},
        ],
        "printed_subtotal": 700, "printed_service_charge": 35,
        "printed_gst": 37, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 772,
        "mentioned_people": ["Alice"],
        "paid_by": "Alice",
        "ownership_clauses": [],  # no clauses at all
        "unassigned_items": ["Pasta", "Pizza"],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    # Both items should be flagged as unassigned
    unassigned_flags = [f for f in out["flags"] if "UNASSIGNED" in f]
    assert len(unassigned_flags) == 2, f"Expected 2 UNASSIGNED flags, got: {out['flags']}"
    print("  PASS  EC-11: All unassigned items flagged correctly (2 flags)")


# ─────────────────────────────────────────────────────────────────────────────
# EC-12: Subtotal mismatch (line items don't add up to printed subtotal)
# ─────────────────────────────────────────────────────────────────────────────
def test_ec12_subtotal_mismatch():
    """Line items sum to ₹500 but receipt printed ₹520 — ₹20 unexplained."""
    extracted = {
        "line_items": [
            {"name": "Burger", "qty": 1, "total_price": 300},
            {"name": "Fries",  "qty": 1, "total_price": 200},
        ],
        "printed_subtotal": 520,  # 20 more than actual sum of 500
        "printed_service_charge": 26,
        "printed_gst": 27, "printed_discount": 0, "printed_round_off": 0,
        "printed_grand_total": 573,
        "mentioned_people": ["Sam"],
        "paid_by": "Sam",
        "ownership_clauses": [
            {"person": "Sam", "items": ["Burger", "Fries"], "shared_with": None},
        ],
        "unassigned_items": [],
        "mentioned_but_not_on_bill": [],
        "assumptions": [],
    }
    out = simulate_output(extracted)
    assert any("SUBTOTAL_MISMATCH" in f for f in out["flags"]), \
        f"Expected SUBTOTAL_MISMATCH flag, got: {out['flags']}"
    print("  PASS  EC-12: Subtotal mismatch detected and flagged")


# ─────────────────────────────────────────────────────────────────────────────
# Run all tests
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    tests = [
        test_ec1_unassigned_item,
        test_ec2_mentioned_not_on_bill,
        test_ec3_no_payer,
        test_ec4_rest_of_us_assumption,
        test_ec5_odd_price_split,
        test_ec6_no_service_charge,
        test_ec7_reconciliation_mismatch,
        test_ec8_subset_sharing,
        test_ec9_discount_allocation,
        test_ec10_sole_consumption,
        test_ec11_all_items_unassigned,
        test_ec12_subtotal_mismatch,
    ]
    passed = 0
    failed = 0
    print(f"\nRunning {len(tests)} edge case tests...\n")
    for t in tests:
        try:
            t()
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {t.__name__}: {type(e).__name__}: {e}")
            failed += 1
    print(f"\n{'='*55}")
    print(f"  {passed} passed, {failed} failed out of {len(tests)} edge case tests.")
    print(f"{'='*55}")
    if failed:
        sys.exit(1)
