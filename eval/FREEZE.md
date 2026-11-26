# Evaluation Freeze Record (`v2.1-frozen`)

- **Tag:** `v2.1-frozen`
- **Frozen Code Commit (Step 3):** `513e44398ab664ba875b3ddb6edc04802369a46a`
- **Freeze Timestamp:** `2026-11-26T15:05:30+05:30`

## Frozen Configuration & Model IDs

- **Triage Model (`TRIAGE_MODEL` / `GEMINI_MODEL`):** `gemini-3.5-flash-lite`
- **Draft Model (`DRAFT_MODEL` / `GEMINI_MODEL`):** `gemini-3.5-flash-lite`
- **Embeddings (`EMBEDDING_BACKEND` / `EMBEDDING_MODEL`):** `gemini` / `gemini-embedding-001`
- **Thresholds:**
  - `REFUND_THRESHOLD_EUR = 50.0`
  - `MIN_TRIAGE_CONF = 0.70`
  - `MIN_RETRIEVAL_SCORE = 0.012`
  - `MIN_LEXICAL_SCORE = 0.15`
  - `TOP_K_CHUNKS = 4`

## Post-Freeze Discipline

1. Any change to pipeline code, prompts, safety/injection/legal keyword patterns, thresholds, or ticket labels after `v2.1-frozen` MUST be recorded in `eval/CHANGELOG.md` as `POST-HOC (tuned on held-out)`.
2. Presentational changes strictly inside `app/console/` are allowed and must be logged as `UI-only`.
3. `eval/heldout.jsonl` must not be inspected prior to running the single scored held-out pass.

## Held-Out Provenance Addendum (Verified Before Step 5)

- **Plain status:** `eval/heldout.jsonl` was already present on disk when the standalone git repository was initialized, so it entered baseline commit `9dcc668` (`chore: baseline v2.1 prior to pre-freeze fixes`) before tag `v2.1-frozen`. It remained unopened, unread, and uninspected until after `v2.1-frozen` was tagged.
- `git log --oneline -- eval/heldout.jsonl`: `9dcc668 chore: baseline v2.1 prior to pre-freeze fixes`
- `git check-ignore -v eval/heldout.jsonl`: not ignored (empty output)
- **Pre-run SHA-256 (`eval/heldout.jsonl` on disk before inspection):**
  `A1B3BC3C1BCC30460FBAEFE58B410BB1670ED5458D8881B1296E7A7ACDC8C6DD`
