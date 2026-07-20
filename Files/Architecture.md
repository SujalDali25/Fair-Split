# Architecture: Fair Split

## App Flow
1. User uploads receipt image + types description on frontend
2. Frontend converts image to base64 (strips data-URI prefix)
3. Frontend POSTs JSON to /api/split
4. Backend receives request
5. Backend resizes image to 800px width (prevent token overflow)
6. Backend sends image + description to Gemini 2.0 Flash with structured JSON prompt
7. Gemini returns: line_items, printed totals, people, ownership_clauses, unassigned_items
8. Backend Python code (NOT the AI) performs all arithmetic:
   a. Assign items to people based on ownership clauses
   b. Calculate each person's pre-tax subtotal
   c. Allocate tax proportionally
   d. Allocate service charge proportionally
   e. Allocate discount proportionally (negative)
   f. Round each person's total to nearest rupee
   g. Absorb leftover paise into first person's total
9. Backend runs reconciliation: sum_of_person_totals vs printed_grand_total
10. Backend builds flags array for any anomalies
11. Backend builds assumptions array for any interpretations
12. Backend builds settle_up array
13. Backend returns exact JSON shape to frontend
14. Frontend displays result as a table

## Folder & File Structure
```
fair-split/
├── main.py              # FastAPI app, endpoint, Gemini call
├── calculator.py        # All arithmetic logic (Decimal-based)
├── prompt.py            # The system prompt sent to Gemini
├── image_utils.py       # Image resizing before base64
├── requirements.txt     # fastapi, uvicorn, google-generativeai, Pillow, python-dotenv
├── .env                 # GEMINI_API_KEY=...
├── Procfile             # web: uvicorn main:app --host 0.0.0.0 --port $PORT
├── static/
│   └── index.html       # Minimal frontend (HTML + vanilla JS)
├── docs/
│   ├── prompt_log.md    # Deliverable 2
│   ├── edge_cases.md    # Deliverable 3
│   └── where_ai_was_wrong.md # Deliverable 4
└── tests/
    └── test_calculator.py # Unit tests for math logic
```

## Tech Stack
| Layer | Technology | Why |
| --- | --- | --- |
| Backend | FastAPI (Python) | Strict JSON validation, async, auto-docs |
| Runtime AI | Gemini 2.0 Flash | Free API key, vision support, fast, structured JSON output |
| Math | Python decimal.Decimal | Exact monetary arithmetic, no float errors |
| Image Processing | Pillow | Resize images before sending to API |
| Frontend | HTML + Vanilla JS | Minimal, no build step needed |
| Deployment | Render or Railway | Free tier, Python support, one-click deploy |
| Environment | python-dotenv | Secure API key management |

## Key Architectural Decision
**AI extracts structured data. Code computes totals.**
LLMs cannot be trusted with arithmetic. The AI's ONLY job is to read the receipt image and the description, then output a structured JSON of items, prices, and ownership. All percentage calculations, proportional allocations, and rounding happen in Python code.
