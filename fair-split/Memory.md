# Memory: Fair Split

## Project Status
PHASE 6 COMPLETE

## Completed
- Phase 0: Created planning files, project directory structure, requirements.txt, and .env
- Phase 1: Built `image_utils.py`, `prompt.py`, `main.py`, and placeholder `static/index.html`
- Phase 2: Built `calculator.py` (6 Decimal-based functions). 11/11 unit tests pass.
- Phase 3: Integrated calculator into `main.py`. Reconciliation, flags, assumptions. Shape verified.
- Phase 4: Premium frontend (`static/index.html`). Dark glassmorphism, drag-drop, settle-up cards. Browser verified.
- Phase 5: 12 edge case tests — all pass. Paise absorption always reconciles; subtotal mismatch is the real signal.
- Phase 6: Wrote all 3 docs: `docs/prompt_log.md` (8 prompt iterations), `docs/edge_cases.md` (20 edge cases), `docs/where_ai_was_wrong.md` (3 concrete AI failures). Applied 3 code fixes: `_to_decimal` comma strip, prompt qty-column fix, prompt common-item fix. All 23 tests still pass.

## Currently Working On
Phase 7: Deployment

## Key Decisions Made
- AI extracts, code computes (no LLM arithmetic)
- Gemini 2.0 Flash for runtime (free tier)
- FastAPI for backend
- Single HTML file for frontend
- Decimal module for all money math

## Important Learnings / Bugs Found
- Handled Gemini backtick cleanup for JSON parsing resiliency.
- Image utility automatically handles max_width resizing (800px) and PNG/RGBA to JPEG conversion.

## Sample Receipt Verification Answers
- **R1**:
  Ravi: Cappuccino (180) + Sandwich (260) = 440 subtotal
  Neha: Pasta (320) + Lime Soda (120) = 440 subtotal
  Sameer: Brownie (160) = 160 subtotal
  Total subtotal: 1040, Service: 52, GST: 54.60, Grand: 1147
  Sameer paid → Ravi and Neha owe Sameer
- **R2**:
  Gulab Jamun (120) shared Priya & Karan → 60 each
  Rest (1100) common to 4 → 275 each
  Aman: 275, Priya: 335, Karan: 335, Sara: 275
  Priya paid
- **R3**:
  Pizza+Pasta+Garlic Bread (880) shared 3 → 293.33 each
  Beer (500) shared Ishaan & Rohit → 250 each
  Mojito (180) Meera only
  Ishaan: 543.33, Meera: 473.33, Rohit: 543.33
  Rohit paid
- **R4**:
  Dev: Chicken Biryani 280 + common 75 = 355
  Nikhil: Chicken Biryani 280 + common 75 = 355
  Anjali: Veg Biryani 240 + common 75 = 315
  Farah: Rogan Josh 420 + common 75 = 495
  Subtotal: 1520, Discount 228, Service 64.60, GST 67.83, Grand: 1436
  Anjali paid
