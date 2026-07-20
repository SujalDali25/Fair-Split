from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

# ─────────────────────────────────────────────────────────────────────────────
# HELPER
# ─────────────────────────────────────────────────────────────────────────────

def _to_decimal(value) -> Decimal:
    """Safely convert int/float/str to Decimal, stripping comma thousands separators."""
    return Decimal(str(value).replace(",", ""))


def _round_rupee(value: Decimal) -> Decimal:
    """Round a Decimal to the nearest whole rupee (0 decimal places)."""
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _normalize_name(name: str) -> str:
    """Lowercase + strip for fuzzy matching."""
    return name.lower().strip()


# ─────────────────────────────────────────────────────────────────────────────
# STEP 1 — Assign items to people
# ─────────────────────────────────────────────────────────────────────────────

def assign_items_to_people(
    line_items: list[dict],
    ownership_clauses: list[dict],
    all_people: list[str]
) -> tuple[dict, list[str]]:
    """
    Returns:
        person_items: {
            "Ravi": [{"name": "Cappuccino", "price": Decimal("180")}, ...],
            ...
        }
        unmatched_items: item names from ownership_clauses that could not be
                         matched to any line_item (flagged by caller).

    Logic:
        - For each ownership clause, fuzzy-match item names against line_items.
        - If shared_with is None  → full price to person alone.
        - If shared_with is [...]  → split price equally among ALL people in
          shared_with (the "person" field is already included in shared_with
          by the Gemini prompt, so we don't double-count).
        - Items that appear in no clause go to nobody (caller flags them).
    """
    # Build a lookup: normalised item name → line_item dict
    item_lookup: dict[str, dict] = {}
    for item in line_items:
        key = _normalize_name(item["name"])
        item_lookup[key] = item

    # Initialise empty lists for every person
    person_items: dict[str, list[dict]] = {p: [] for p in all_people}

    assigned_item_keys: set[str] = set()
    unmatched_items: list[str] = []

    for clause in ownership_clauses:
        sharers = clause.get("shared_with")  # None → sole consumption
        clause_person = clause["person"]

        for item_name in clause["items"]:
            norm_name = _normalize_name(item_name)

            # Fuzzy match: exact first, then substring
            matched_key = None
            if norm_name in item_lookup:
                matched_key = norm_name
            else:
                for key in item_lookup:
                    if norm_name in key or key in norm_name:
                        matched_key = key
                        break

            if matched_key is None:
                unmatched_items.append(item_name)
                continue

            matched_item = item_lookup[matched_key]
            item_price = _to_decimal(matched_item["total_price"])
            assigned_item_keys.add(matched_key)

            if sharers is None:
                # Sole consumption
                if clause_person in person_items:
                    person_items[clause_person].append(
                        {"name": matched_item["name"], "price": item_price}
                    )
            else:
                # Shared equally among all people listed in shared_with
                # Normalise sharer names to match all_people list
                actual_sharers = [
                    p for p in all_people
                    if any(_normalize_name(p) == _normalize_name(s) for s in sharers)
                ]
                if not actual_sharers:
                    # Fall back: use the sharers list as-is
                    actual_sharers = sharers

                share_price = item_price / Decimal(str(len(actual_sharers)))
                share_price = share_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                for sharer in actual_sharers:
                    if sharer in person_items:
                        person_items[sharer].append(
                            {
                                "name": f"{matched_item['name']} (÷{len(actual_sharers)})",
                                "price": share_price,
                            }
                        )

    return person_items, unmatched_items


# ─────────────────────────────────────────────────────────────────────────────
# STEP 2 — Calculate subtotals
# ─────────────────────────────────────────────────────────────────────────────

def calculate_subtotals(person_items: dict) -> dict:
    """
    Returns: {"Ravi": Decimal("440"), "Neha": Decimal("440"), ...}
    Sums each person's assigned item prices.
    """
    return {
        person: sum((item["price"] for item in items), Decimal("0"))
        for person, items in person_items.items()
    }


# ─────────────────────────────────────────────────────────────────────────────
# STEP 3 — Proportional allocation (tax / service / discount)
# ─────────────────────────────────────────────────────────────────────────────

def allocate_proportionally(
    person_subtotals: dict,
    total_amount: Decimal,
    total_subtotal: Decimal
) -> dict:
    """
    For each person: (person_subtotal / total_subtotal) * total_amount
    Rounded to 2 decimal places (intermediate precision; final rounding happens later).

    Returns: {"Ravi": Decimal("22.00"), ...}
    """
    if total_subtotal == Decimal("0"):
        return {p: Decimal("0") for p in person_subtotals}

    return {
        person: (
            (subtotal / total_subtotal * total_amount)
            .quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        )
        for person, subtotal in person_subtotals.items()
    }


# ─────────────────────────────────────────────────────────────────────────────
# STEP 4 — Final totals + rupee rounding + paise absorption
# ─────────────────────────────────────────────────────────────────────────────

def calculate_final_totals(
    person_subtotals: dict,
    tax_shares: dict,
    service_shares: dict,
    discount_shares: dict,
    grand_total: Decimal,
    absorbing_person: Optional[str] = None,
) -> tuple[dict, list[str]]:
    """
    Returns:
        (per_person_totals, assumptions_list)

    For each person:
        raw_total = subtotal + tax_share + service_share + discount_share
        rounded_total = round(raw_total) to nearest rupee

    Absorption:
        The designated absorbing person (last in list, or explicitly named)
        gets: grand_total - sum(all_other_rounded_totals)
        This corrects paise drift from proportional rounding.
    """
    people = list(person_subtotals.keys())
    absorber = absorbing_person if absorbing_person in people else people[-1]
    non_absorbers = [p for p in people if p != absorber]

    assumptions: list[str] = []
    rounded_totals: dict = {}

    for person in non_absorbers:
        raw = (
            person_subtotals.get(person, Decimal("0"))
            + tax_shares.get(person, Decimal("0"))
            + service_shares.get(person, Decimal("0"))
            + discount_shares.get(person, Decimal("0"))
        )
        rounded_totals[person] = _round_rupee(raw)

    # Absorber takes whatever is left
    sum_others = sum(rounded_totals.values(), Decimal("0"))
    absorber_total = grand_total - sum_others
    rounded_totals[absorber] = absorber_total

    # Check if any paise were absorbed
    absorber_raw = (
        person_subtotals.get(absorber, Decimal("0"))
        + tax_shares.get(absorber, Decimal("0"))
        + service_shares.get(absorber, Decimal("0"))
        + discount_shares.get(absorber, Decimal("0"))
    )
    diff = (absorber_total - _round_rupee(absorber_raw)).quantize(Decimal("0.01"))
    if diff != Decimal("0"):
        sign = "+" if diff > 0 else ""
        assumptions.append(
            f"{absorber} absorbs the rounding difference of {sign}₹{diff} to make totals reconcile to ₹{grand_total}."
        )

    return rounded_totals, assumptions


# ─────────────────────────────────────────────────────────────────────────────
# STEP 5 — Settle-up
# ─────────────────────────────────────────────────────────────────────────────

def build_settle_up(person_totals: dict, paid_by: Optional[str]) -> list[dict]:
    """
    Returns: [{"from": "Ravi", "to": "Sameer", "amount": 490}, ...]

    Every person who is not the payer owes the payer their total.
    Amounts are integers (whole rupees).
    If paid_by is None, returns an empty list (caller adds a flag).
    """
    if not paid_by:
        return []

    settle_up = []
    for person, total in person_totals.items():
        if person == paid_by:
            continue
        amount = int(total)
        if amount > 0:
            settle_up.append({"from": person, "to": paid_by, "amount": amount})

    return settle_up


# ─────────────────────────────────────────────────────────────────────────────
# ORCHESTRATOR
# ─────────────────────────────────────────────────────────────────────────────

def run_calculator(extracted_data: dict) -> dict:
    """
    Main orchestrator.  Takes the raw Gemini JSON and returns:
    {
        "person_items":  {...},      # for building per_person output in main.py
        "subtotals":     {...},
        "tax_shares":    {...},
        "service_shares":{...},
        "discount_shares":{...},
        "per_person_totals": {...},
        "settle_up":     [...],
        "assumptions":   [...],
        "grand_total":   Decimal,
    }
    """
    # ── Pull raw values from Gemini output ─────────────────────────────────
    line_items        = extracted_data.get("line_items", [])
    ownership_clauses = extracted_data.get("ownership_clauses", [])
    all_people        = extracted_data.get("mentioned_people", [])
    paid_by           = extracted_data.get("paid_by")

    printed_subtotal  = _to_decimal(extracted_data.get("printed_subtotal", 0))
    printed_service   = _to_decimal(extracted_data.get("printed_service_charge", 0))
    printed_gst       = _to_decimal(extracted_data.get("printed_gst", 0))
    printed_discount  = _to_decimal(extracted_data.get("printed_discount", 0))
    printed_grand     = _to_decimal(extracted_data.get("printed_grand_total", 0))

    # Discount is stored as a positive number on the bill but reduces the total
    # Ensure it is negative for allocation arithmetic
    if printed_discount > 0:
        printed_discount = -printed_discount

    assumptions: list[str] = list(extracted_data.get("assumptions", []))

    # ── Step 1: Assign items ───────────────────────────────────────────────
    person_items, unmatched = assign_items_to_people(
        line_items, ownership_clauses, all_people
    )

    # ── Step 2: Subtotals ──────────────────────────────────────────────────
    subtotals = calculate_subtotals(person_items)
    total_subtotal = sum(subtotals.values(), Decimal("0"))

    # Guard: if no subtotal at all, use printed_subtotal to avoid div/0
    if total_subtotal == Decimal("0"):
        total_subtotal = printed_subtotal if printed_subtotal else Decimal("1")

    # ── Step 3: Proportional allocations ──────────────────────────────────
    tax_shares      = allocate_proportionally(subtotals, printed_gst,      total_subtotal)
    service_shares  = allocate_proportionally(subtotals, printed_service,  total_subtotal)
    discount_shares = allocate_proportionally(subtotals, printed_discount, total_subtotal)

    # ── Step 4: Final totals with paise absorption ─────────────────────────
    per_person_totals, rounding_assumptions = calculate_final_totals(
        subtotals, tax_shares, service_shares, discount_shares,
        grand_total=printed_grand,
    )
    assumptions.extend(rounding_assumptions)

    # ── Step 5: Settle-up ──────────────────────────────────────────────────
    settle_up = build_settle_up(per_person_totals, paid_by)

    return {
        "person_items":      person_items,
        "subtotals":         subtotals,
        "tax_shares":        tax_shares,
        "service_shares":    service_shares,
        "discount_shares":   discount_shares,
        "per_person_totals": per_person_totals,
        "settle_up":         settle_up,
        "assumptions":       assumptions,
        "grand_total":       printed_grand,
        "unmatched_items":   unmatched,
    }
