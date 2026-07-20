# Prompt Log — Fair Split

## The Core Question: Did the AI do the arithmetic, or did code?

> **Answer: Code computes all totals. The AI only extracts structured data.**
>
> LLMs tokenize numbers as sequences of characters, not numeric values. They cannot reliably perform proportional allocation (e.g. `(440/1040) * 54.60`) or rupee rounding. A model may confidently return `₹23` where the correct answer is `₹23.10`. There is no way to verify LLM arithmetic without re-doing the arithmetic yourself — at which point, why use the LLM for it at all?
>
> Python's `decimal.Decimal` with `ROUND_HALF_UP` guarantees exact monetary arithmetic. The AI's only job is to read the image and output a structured JSON of items, prices, people, and ownership. All proportional splits, rounding, and reconciliation happen in code.

---

## Prompt Iteration History

| Version | What Changed | Why |
|---|---|---|
| **v1** | `"Read this receipt and tell me who owes what."` | Starting point. Got a paragraph of natural language — no structure, numbers unverifiable. |
| **v2** | Added: `"Return a JSON object with keys: items, total, tax, people."` | Got partial JSON but inconsistent shapes. Gemini sometimes returned `"items"` as strings, sometimes as arrays. Quantities were hallucinated (e.g. qty=2 for a single cappuccino). |
| **v3** | Added explicit JSON schema with typed fields: `line_items: [{name, qty, total_price}]`, `printed_subtotal`, `printed_gst`, etc. Added: `"If qty is not printed, assume 1."` | Fixed quantity hallucinations. Line items now consistently structured. But Gemini was still doing arithmetic — returning a computed `tax_share` per person instead of the raw printed GST amount. |
| **v4** | Added: `"CRITICAL: Do NOT perform any arithmetic. Do NOT calculate totals. Do NOT allocate tax. Extract numbers exactly as printed."` | Stopped AI from computing. Raw printed values now extracted correctly. But ownership parsing was weak — `"Ravi had the pasta"` was sometimes returned as a flat list of names per item, not the structured `ownership_clauses` array. |
| **v5** | Added `ownership_clauses` schema with `person`, `items[]`, `shared_with` (null for sole, array for shared). Added example: `"If 'shared by X and Y', shared_with should list all sharers. If 'had the X', shared_with is null."` | Ownership parsing became reliable. Correctly handles `null` vs array. But common items like "everything else was for all of us" were not expanding to individual clauses — they were returned as a single clause with no person name. |
| **v6** | Added: `"For items common to all, create a single ownership clause with shared_with listing ALL people. For 'rest of us', expand to the specific names you identified."` Added `unassigned_items` and `mentioned_but_not_on_bill` fields. | Correctly handles common items, "rest of us", and items that are on the bill but not in the description (flagging instead of silently guessing). |
| **v7** | Added `assumptions[]` field to the output schema. Added: `"If you make any interpretation (e.g. expanding 'rest of us' to specific names, or matching an abbreviated item name), record it in assumptions."` | Surfaced all implicit interpretations into the assumptions array — directly feeds the frontend's blue info box and the final output JSON. |
| **v8** | Added `paid_by` as `string or null`. Added: `"If no payer is mentioned in the description, set paid_by to null."` Added: `"Return ONLY the raw JSON object. Do not wrap in markdown backticks."` | Prevented the common `paid_by: "unknown"` hallucination. Stopped markdown fence wrapping (which broke `json.loads()` in ~30% of cases before adding the cleanup fallback). |

---

## Key Prompt Decisions

### Why not use Gemini's function calling / tool use?
Tool use forces a fixed schema at the API level, but the receipt structure varies too much (some bills have discount, some don't; qty can be implicit). A natural-language prompt with a detailed schema example gave more flexibility while still producing reliable JSON.

### Why include example clauses in the prompt?
LLMs are few-shot learners. Showing a concrete example of `shared_with: ["Priya", "Karan"]` vs `shared_with: null` dramatically reduced parsing errors compared to describing the rule in prose only.

### Why keep the prompt as a single string constant in `prompt.py`?
Single source of truth. Every API call uses the same extraction prompt. Easier to version-control and diff between iterations.
