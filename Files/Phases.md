# Phases: Fair Split

---

## ✅ Phase 0 — Setup & Planning Files
**Goal:** Create all planning documents and project folder structure before writing any code.

**Files Created:**
- `PRD.md` — What we're building, features, non-goals, success criteria
- `Architecture.md` — App flow, folder structure, tech stack, key decisions
- `Rules.md` — Coding rules, what to use/avoid, error handling, AI boundaries
- `Phases.md` — This file; roadmap of all phases
- `Memory.md` — Living status doc; updated after every phase
- `requirements.txt` — Python dependencies with version pins
- `.env` — API key placeholder

**Status:** ✅ COMPLETE

---

## ✅ Phase 1 — Raw Extraction Endpoint
**Goal:** Build the backend so it can receive a base64 receipt image + description, call Gemini, and return raw structured JSON.

**Files Created:**
- `image_utils.py` — Resize base64 image to ≤800px width before sending to Gemini (prevents token overflow)
- `prompt.py` — System prompt instructing Gemini to extract line_items, printed totals, ownership_clauses, etc. — **no arithmetic**
- `main.py` — FastAPI app with `POST /api/split`, CORS middleware, Gemini call, JSON cleanup fallback
- `static/index.html` — Placeholder HTML page (full UI built in Phase 4)

**Key Rule:** Gemini extracts data only. No math happens here.

**Status:** ✅ COMPLETE

---

## ✅ Phase 2 — Calculator Engine
**Goal:** Build the pure-Python arithmetic layer using `decimal.Decimal` — no floats anywhere.

**Files Created:**
- `calculator.py` — Six functions:
  1. `assign_items_to_people()` — Map ownership clauses → item prices; split shared items equally
  2. `calculate_subtotals()` — Sum each person's item prices
  3. `allocate_proportionally()` — Divide tax/service/discount proportional to subtotal
  4. `calculate_final_totals()` — Round each person's total to rupee; last person absorbs paise
  5. `build_settle_up()` — Who owes whom and how much
  6. `run_calculator()` — Orchestrator
- `tests/test_calculator.py` — 11 unit tests across R1–R4

**Test Results:** 11 / 11 passed ✅

**Key Finding:** R3 Ishaan subtotal: `880/3 = 293.333…` rounds to `293.33`, not `293.34`. Test assertion fixed; calculator was correct.

**Status:** ✅ COMPLETE

---

## ✅ Phase 3 — Integration + Reconciliation
**Goal:** Wire the calculator into the API; add reconciliation, flags, and assumptions; produce the exact required output JSON shape.

**Changes to:**
- `main.py` — After Gemini extraction → `run_calculator()` → build flags → build assumptions → construct final JSON

**Output JSON shape (verified with R1 mock):**
```json
{
  "per_person": [
    {"name": "Ravi", "items": ["Cappuccino (₹180)", "Grilled Chicken Sandwich (₹260)"],
     "subtotal": 440, "tax_share": 23, "service_share": 22, "discount_share": 0, "total": 485}
  ],
  "grand_total": 1147,
  "reconciliation": {"sum_of_person_totals": 1147, "matches_bill": true},
  "paid_by": "Sameer",
  "settle_up": [{"from": "Ravi", "to": "Sameer", "amount": 485}],
  "assumptions": ["Sameer absorbs the rounding difference of +₹1.00 to reconcile to ₹1147."],
  "flags": []
}
```

**Flags logic covers:**
- Unassigned items (on bill, not in description)
- Items in description not found on bill
- No payer stated → `paid_by: null`
- Ownership clause items not matchable to bill
- Reconciliation mismatch (`sum != grand_total`)
- Line-item sum vs printed subtotal mismatch

**Tests Created:** `tests/test_phase3_mock.py` — all assertions pass ✅

**Status:** ✅ COMPLETE

---

## ✅ Phase 4 — Frontend
**Goal:** Build a polished, premium single-page HTML interface.

**File:** `static/index.html`

**Design:** Dark glassmorphism · Purple gradient accents · Google Fonts Inter · Floating animated logo

**UI Sections built:**
- 📷 Receipt drag-and-drop upload zone with image preview
- 📝 Description textarea with real example placeholder
- ✨ Gradient submit button with spinner + loading state
- 🚩 Amber flags warning box (unassigned items, missing payer, etc.)
- 💡 Blue assumptions info box (rounding notes, interpretations)
- 📊 Summary bar: Grand Total · Paid By · People count · Reconciliation badge
- 📋 Per-person breakdown table: items as badges, subtotal, tax, service, discount, **total**
- 💸 Settle-up animated cards: "Ravi **owes →** Sameer ₹485"
- ✅ / ❌ Reconciliation status alert

**Browser Verified:** Loaded at `http://127.0.0.1:8000` — all UI elements render correctly.

**Status:** ✅ COMPLETE

---

## 🔄 Phase 5 — Edge Case Testing & Fixing
**Goal:** Stress-test the full pipeline against difficult/ambiguous inputs. Fix prompt or code for failures. Ensure every bad input is flagged, never silently wrong.

**Edge Cases to Test:**

| # | Edge Case | Expected Behaviour |
|---|---|---|
| EC-1 | Item on bill not mentioned in description | Flagged as unassigned |
| EC-2 | Item in description not on bill | Flagged as not found |
| EC-3 | No payer stated | `paid_by: null`, flagged |
| EC-4 | "Rest of us" phrasing | Expanded in assumptions |
| EC-5 | Odd price split (e.g. ₹55 ÷ 3) | Correct rounding, paise absorbed |
| EC-6 | Bill with no service charge | `service_share: 0` for everyone |
| EC-7 | Printed total doesn't match sum | `matches_bill: false`, flagged |
| EC-8 | Subset sharing (R2 Gulab Jamun) | Only those people split it |
| EC-9 | Multiple people paying | Flagged as unsupported |
| EC-10 | Empty description | 422 validation error |
| EC-11 | Blurry/unreadable receipt | Flagged: no line items extracted |
| EC-12 | Bill with discount (R4) | Discount allocated proportionally (negative) |

**Files Modified (as needed):**
- `prompt.py` — if Gemini extracts wrong structure
- `calculator.py` — if math is wrong
- `main.py` — if flags logic is incomplete

**Status:** 🔄 IN PROGRESS

---

## Phase 6 — Documentation
**Goal:** Write all 3 assignment deliverable documents.

**Files to Create:**
- `docs/prompt_log.md` — Prompt iteration history (≥5 versions) + explicit answer: "did AI do math or code?"
- `docs/edge_cases.md` — Every edge case: input, how handled, verified?
- `docs/where_ai_was_wrong.md` — 3 concrete examples where model was wrong, how caught, how fixed

**Status:** ⏳ PENDING

---

## Phase 7 — Deployment
**Goal:** Package and deploy the app so it's accessible via a public URL.

**Files to Create:**
- `Procfile` — `web: uvicorn main:app --host 0.0.0.0 --port $PORT`
- `render.yaml` — Render.com service config
- `.gitignore` — Exclude `__pycache__/`, `.env`, `venv/`

**Deployment Steps:**
1. Push to GitHub
2. Connect repo to Render or Railway
3. Set `GEMINI_API_KEY` env var in dashboard
4. Test deployed public URL with all 4 sample receipts

**Status:** ⏳ PENDING
