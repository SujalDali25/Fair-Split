"""
Unit tests for calculator.py

These tests use hardcoded Gemini-like JSON payloads (as if Gemini returned them)
and verify the arithmetic against the known correct answers for R1–R4.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from decimal import Decimal
from calculator import (
    assign_items_to_people,
    calculate_subtotals,
    allocate_proportionally,
    calculate_final_totals,
    build_settle_up,
    run_calculator,
)

# ─────────────────────────────────────────────────────────────────────────────
# R1 — Brew & Bite Café
# Ravi: Cappuccino(180) + Sandwich(260) = 440
# Neha: Pasta(320) + Lime Soda(120)     = 440
# Sameer: Brownie(160)                  = 160
# Subtotal 1040 · Service 52 · GST 54.60 · Round +0.40 · Grand 1147
# Sameer paid
# ─────────────────────────────────────────────────────────────────────────────

R1_EXTRACTED = {
    "line_items": [
        {"name": "Cappuccino",                 "qty": 1, "total_price": 180},
        {"name": "Grilled Chicken Sandwich",   "qty": 1, "total_price": 260},
        {"name": "Penne Arrabiata",            "qty": 1, "total_price": 320},
        {"name": "Fresh Lime Soda",            "qty": 1, "total_price": 120},
        {"name": "Brownie",                    "qty": 1, "total_price": 160},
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


def test_r1_subtotals():
    result = run_calculator(R1_EXTRACTED)
    assert result["subtotals"]["Ravi"]   == Decimal("440"), f"Got {result['subtotals']['Ravi']}"
    assert result["subtotals"]["Neha"]   == Decimal("440"), f"Got {result['subtotals']['Neha']}"
    assert result["subtotals"]["Sameer"] == Decimal("160"), f"Got {result['subtotals']['Sameer']}"


def test_r1_grand_total():
    result = run_calculator(R1_EXTRACTED)
    total = sum(result["per_person_totals"].values())
    assert total == Decimal("1147"), f"Sum of totals {total} != 1147"


def test_r1_settle_up():
    result = run_calculator(R1_EXTRACTED)
    su = result["settle_up"]
    # Both Ravi and Neha owe Sameer
    froms = {s["from"] for s in su}
    tos   = {s["to"]   for s in su}
    assert "Ravi"  in froms
    assert "Neha"  in froms
    assert "Sameer" in tos
    assert "Sameer" not in froms


# ─────────────────────────────────────────────────────────────────────────────
# R2 — Tamarind Kitchen
# Gulab Jamun (120) shared Priya & Karan → 60 each
# Rest (1100) common to 4 → 275 each
# Aman:275  Priya:335  Karan:335  Sara:275
# Subtotal 1220 · Service 61 · GST 64.05 · Round -0.05 · Grand 1345
# Priya paid
# ─────────────────────────────────────────────────────────────────────────────

R2_EXTRACTED = {
    "line_items": [
        {"name": "Paneer Butter Masala", "qty": 1, "total_price": 320},
        {"name": "Dal Makhani",          "qty": 1, "total_price": 260},
        {"name": "Butter Naan",          "qty": 4, "total_price": 240},
        {"name": "Jeera Rice",           "qty": 1, "total_price": 180},
        {"name": "Gulab Jamun",          "qty": 2, "total_price": 120},
        {"name": "Masala Papad",         "qty": 2, "total_price": 100},
    ],
    "printed_subtotal":       1220,
    "printed_service_charge":   61,
    "printed_gst":             64.05,
    "printed_discount":          0,
    "printed_round_off":        -0.05,
    "printed_grand_total":    1345,
    "mentioned_people": ["Aman", "Priya", "Karan", "Sara"],
    "paid_by": "Priya",
    "ownership_clauses": [
        # Gulab Jamun shared only by Priya & Karan
        {
            "person": "Priya",
            "items": ["Gulab Jamun"],
            "shared_with": ["Priya", "Karan"],
        },
        # All common items shared by all four
        {
            "person": "Aman",
            "items": ["Paneer Butter Masala", "Dal Makhani", "Butter Naan", "Jeera Rice", "Masala Papad"],
            "shared_with": ["Aman", "Priya", "Karan", "Sara"],
        },
    ],
    "unassigned_items": [],
    "mentioned_but_not_on_bill": [],
    "assumptions": ["Everything except Gulab Jamun is common to all four"],
}


def test_r2_subtotals():
    result = run_calculator(R2_EXTRACTED)
    # Common items: 320+260+240+180+100 = 1100 / 4 = 275 each
    # Gulab Jamun: 120 / 2 = 60 each (Priya & Karan)
    assert result["subtotals"]["Aman"]  == Decimal("275"), f"Got {result['subtotals']['Aman']}"
    assert result["subtotals"]["Sara"]  == Decimal("275"), f"Got {result['subtotals']['Sara']}"
    assert result["subtotals"]["Priya"] == Decimal("335"), f"Got {result['subtotals']['Priya']}"
    assert result["subtotals"]["Karan"] == Decimal("335"), f"Got {result['subtotals']['Karan']}"


def test_r2_grand_total():
    result = run_calculator(R2_EXTRACTED)
    total = sum(result["per_person_totals"].values())
    assert total == Decimal("1345"), f"Sum {total} != 1345"


def test_r2_settle_up():
    result = run_calculator(R2_EXTRACTED)
    # Priya paid — Aman, Karan, Sara owe Priya
    froms = {s["from"] for s in result["settle_up"]}
    assert "Aman"  in froms
    assert "Karan" in froms
    assert "Sara"  in froms
    assert "Priya" not in froms


# ─────────────────────────────────────────────────────────────────────────────
# R3 — The Daily Grind
# Pizza+Pasta+Garlic Bread (880) shared 3 → 293.33 each
# Beer (500) shared Ishaan & Rohit → 250 each
# Mojito (180) Meera only
# Subtotal 1560 · Service 78 · GST 81.90 · Round +0.10 · Grand 1720
# Rohit paid
# ─────────────────────────────────────────────────────────────────────────────

R3_EXTRACTED = {
    "line_items": [
        {"name": "Margherita Pizza", "qty": 1, "total_price": 380},
        {"name": "Arrabiata Pasta",  "qty": 1, "total_price": 340},
        {"name": "Garlic Bread",     "qty": 1, "total_price": 160},
        {"name": "Craft Beer",       "qty": 2, "total_price": 500},
        {"name": "Virgin Mojito",    "qty": 1, "total_price": 180},
    ],
    "printed_subtotal":       1560,
    "printed_service_charge":   78,
    "printed_gst":             81.90,
    "printed_discount":          0,
    "printed_round_off":         0.10,
    "printed_grand_total":    1720,
    "mentioned_people": ["Ishaan", "Meera", "Rohit"],
    "paid_by": "Rohit",
    "ownership_clauses": [
        {
            "person": "Ishaan",
            "items": ["Margherita Pizza", "Arrabiata Pasta", "Garlic Bread"],
            "shared_with": ["Ishaan", "Meera", "Rohit"],
        },
        {
            "person": "Ishaan",
            "items": ["Craft Beer"],
            "shared_with": ["Ishaan", "Rohit"],
        },
        {
            "person": "Meera",
            "items": ["Virgin Mojito"],
            "shared_with": None,
        },
    ],
    "unassigned_items": [],
    "mentioned_but_not_on_bill": [],
    "assumptions": [],
}


def test_r3_subtotals():
    result = run_calculator(R3_EXTRACTED)
    # Food share: 880/3 ≈ 293.33; Beer: 500/2 = 250
    # Ishaan: 293.33 + 250 = 543.33
    # Meera:  293.33 + 180 = 473.33
    # Rohit:  293.33 + 250 = 543.33
    # 880/3 = 293.333… → rounds to 293.33 per sharer (ROUND_HALF_UP)
    # Ishaan: 293.33 (food share) + 250.00 (beer share) = 543.33
    # Meera:  293.33 (food share) + 180.00 (mojito)     = 473.33
    # Rohit:  293.33 (food share) + 250.00 (beer share) = 543.33
    assert result["subtotals"]["Ishaan"] == Decimal("543.33"), \
        f"Got {result['subtotals']['Ishaan']}"
    assert result["subtotals"]["Meera"]  == Decimal("473.33"), \
        f"Got {result['subtotals']['Meera']}"
    assert result["subtotals"]["Rohit"]  == Decimal("543.33"), \
        f"Got {result['subtotals']['Rohit']}"


def test_r3_grand_total():
    result = run_calculator(R3_EXTRACTED)
    total = sum(result["per_person_totals"].values())
    assert total == Decimal("1720"), f"Sum {total} != 1720"


# ─────────────────────────────────────────────────────────────────────────────
# R4 — Spice Route (with 15% discount)
# Dev:  Chicken Biryani(280) + common(75)
# Nikhil: Chicken Biryani(280) + common(75)
# Anjali: Veg Biryani(240) + common(75)
# Farah:  Mutton Rogan Josh(420) + common(75)
# Common items: Raita(120) + Soft Drinks(180) = 300 / 4 = 75 each
# Subtotal 1520 · Discount -228 · Service 76 · GST 68.40 · Round -0.40 · Grand 1436
# Anjali paid
# ─────────────────────────────────────────────────────────────────────────────

R4_EXTRACTED = {
    "line_items": [
        {"name": "Chicken Biryani",     "qty": 2, "total_price": 560},
        {"name": "Veg Biryani",         "qty": 1, "total_price": 240},
        {"name": "Mutton Rogan Josh",   "qty": 1, "total_price": 420},
        {"name": "Raita",               "qty": 2, "total_price": 120},
        {"name": "Soft Drinks",         "qty": 3, "total_price": 180},
    ],
    "printed_subtotal":       1520,
    "printed_service_charge":   76,
    "printed_gst":             68.40,
    "printed_discount":        228,      # positive as printed; calculator negates it
    "printed_round_off":        -0.40,
    "printed_grand_total":    1436,
    "mentioned_people": ["Dev", "Nikhil", "Anjali", "Farah"],
    "paid_by": "Anjali",
    "ownership_clauses": [
        {"person": "Dev",    "items": ["Chicken Biryani"], "shared_with": ["Dev", "Nikhil"]},
        {"person": "Anjali", "items": ["Veg Biryani"],     "shared_with": None},
        {"person": "Farah",  "items": ["Mutton Rogan Josh"], "shared_with": None},
        {
            "person": "Dev",
            "items": ["Raita", "Soft Drinks"],
            "shared_with": ["Dev", "Nikhil", "Anjali", "Farah"],
        },
    ],
    "unassigned_items": [],
    "mentioned_but_not_on_bill": [],
    "assumptions": ["15% WELCOME15 discount applied to the bill"],
}


def test_r4_subtotals():
    result = run_calculator(R4_EXTRACTED)
    # Chicken Biryani: 560/2 = 280 each (Dev & Nikhil)
    # Common: 300/4 = 75 each
    assert result["subtotals"]["Dev"]    == Decimal("355"), f"Got {result['subtotals']['Dev']}"
    assert result["subtotals"]["Nikhil"] == Decimal("355"), f"Got {result['subtotals']['Nikhil']}"
    assert result["subtotals"]["Anjali"] == Decimal("315"), f"Got {result['subtotals']['Anjali']}"
    assert result["subtotals"]["Farah"]  == Decimal("495"), f"Got {result['subtotals']['Farah']}"


def test_r4_grand_total():
    result = run_calculator(R4_EXTRACTED)
    total = sum(result["per_person_totals"].values())
    assert total == Decimal("1436"), f"Sum {total} != 1436"


def test_r4_settle_up():
    result = run_calculator(R4_EXTRACTED)
    # Anjali paid — Dev, Nikhil, Farah owe Anjali
    froms = {s["from"] for s in result["settle_up"]}
    assert "Dev"    in froms
    assert "Nikhil" in froms
    assert "Farah"  in froms
    assert "Anjali" not in froms


# ─────────────────────────────────────────────────────────────────────────────
# Run all tests
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        test_r1_subtotals,
        test_r1_grand_total,
        test_r1_settle_up,
        test_r2_subtotals,
        test_r2_grand_total,
        test_r2_settle_up,
        test_r3_subtotals,
        test_r3_grand_total,
        test_r4_subtotals,
        test_r4_grand_total,
        test_r4_settle_up,
    ]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {t.__name__}: {e}")
            failed += 1
    print(f"\n{passed} passed, {failed} failed out of {len(tests)} tests.")
