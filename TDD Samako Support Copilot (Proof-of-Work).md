# TDD: Samako Support Copilot (Proof-of-Work)

**Author:** Ishraq  |  **Status:** Draft v1  |  **Date:** 25 Nov 2026  |  **Companion doc:** PRD: Samako Support Copilot

> Requirement IDs (F1 to F21) refer to the PRD. Model names, thresholds and library choices below are defaults to verify against current documentation before building. Everything runs on synthetic data.

## 1. Overview

A FastAPI service receives tickets from n8n, classifies them, retrieves grounded context from a synthetic knowledge base, drafts a reply with an LLM, validates the draft with deterministic checks, and places the result in an approval queue. A human approves, edits or rejects. Approval emits a **dry-run** outbound payload only. An evaluation harness runs the same pipeline over a labelled dataset and reports metrics.

**Design principle: the LLM proposes, deterministic code decides.** The model may classify and draft. It never decides whether something is safe to send, never has tools, and its output is always validated.

## 2. Architecture

```
n8n (webhook / email trigger)
   |  POST /v1/tickets  (client ticket_id = idempotency key)
   v
FastAPI service
   1. Normalize + redact PII for logs
   2. Safety pre-filter (deterministic, multilingual)      --> escalate
   3. Triage LLM call (language, category, confidence)
   4. Escalation policy (rules engine)                     --> escalate
   5. Retrieve top-k chunks (hybrid search)
   6. Draft LLM call (structured output, citations)
   7. Grounding checker (deterministic)                    --> escalate if fail
   8. Persist to SQLite: ticket, draft, decision, audit
   v
Approval console (GET /) <--> POST /v1/drafts/{id}/approve | reject | edit
   v
Dry-run outbound payload (no network send exists in the code)
```

### Technology choices

| Concern | Choice | Reason |
| --- | --- | --- |
| API | FastAPI + Pydantic v2 | Typed contracts; matches the JD's Python and API emphasis |
| Orchestration | n8n (Docker) | Named in the JD; owns triggers and the hand-off |
| LLM | Gemini API via the official SDK; model names in env vars (e.g. a small model for triage, a stronger one for drafting) | Cost control; swap without code changes |
| Embeddings | Local multilingual embedding model (e.g. a small multilingual-e5 variant), plus BM25 | Google AI Studio has no embeddings endpoint; local keeps the demo free and offline-friendly |
| Vector store | In-process (numpy or a small file-backed index) | The knowledge base is tiny; no extra service |
| Persistence | SQLite via SQLModel or plain `sqlite3` | Zero setup; enough for a PoC |
| Tests | pytest, httpx test client | Standard |
| Packaging | Docker Compose (api + n8n), plus a venv path | Five-minute start |
| Config | pydantic-settings, `.env` | Thresholds and model IDs outside the code |

## 3. Repository layout

```
samako-support-copilot/
  app/
    main.py              # FastAPI app, routes
    config.py            # settings (models, thresholds, flags)
    schemas.py           # Pydantic models (section 5)
    pipeline.py          # orchestrates steps 1-8
    safety.py            # multilingual keyword layer + policy rules
    llm.py               # Gemini client wrapper, retries, cost/latency capture
    prompts/             # triage.md, draft.md (versioned)
    retrieval.py         # chunking, embedding, hybrid search
    grounding.py         # citation + claim checks
    store.py             # SQLite access, idempotency, audit log
    console/             # single-page approval UI
    outbound.py          # builds dry-run payloads only
  kb/                    # synthetic policies, FAQs, product info (nl/de/en)
  eval/
    dataset.jsonl        # labelled synthetic tickets
    run_eval.py          # runs pipeline, computes metrics
    report.md            # generated output (committed)
  n8n/workflow.json
  tests/
  docs/opportunity-map.md
  docker-compose.yml, README.md, .env.example
```

## 4. API surface

| Method and path | Purpose | Notes |
| --- | --- | --- |
| `GET /v1/health` | Health, model IDs, dry-run flag | Reports `dry_run: true` always |
| `POST /v1/tickets` | Ingest and process a ticket | Idempotent on `ticket_id`; returns the stored result on repeat (F1, F3) |
| `GET /v1/drafts?status=pending` | List the review queue | Console uses this (F13) |
| `POST /v1/drafts/{id}/edit` | Save an edited body | Stores original and edit (F14) |
| `POST /v1/drafts/{id}/approve` | Approve and emit the dry-run payload | 409 if not pending; 422 if the edited text fails the grounding check (F15) |
| `POST /v1/drafts/{id}/reject` | Reject with a reason | Feeds the golden-example export (F17) |
| `GET /v1/audit?ticket_id=` | Append-only event trail | F16 |

Errors return RFC 7807-style JSON problem bodies with stable codes.

## 5. Data contracts (Pydantic v2)

```python
class TicketIn(BaseModel):
    ticket_id: str            # idempotency key, 1-64 chars
    channel: Literal["email", "shopify", "bol", "amazon", "chat"]
    subject: str = Field(max_length=300)
    body: str = Field(max_length=6000)
    received_at: datetime

class Triage(BaseModel):
    language: Literal["nl", "de", "en", "other"]
    category: Literal["order_status", "delivery", "return_refund",
                      "product_usage", "product_safety", "complaint", "other"]
    confidence: float = Field(ge=0, le=1)
    safety_flag: bool
    amount_eur: float | None = None   # refund/compensation amount if stated

class Citation(BaseModel):
    chunk_id: str
    quote: str                # short supporting span from the chunk

class DraftOut(BaseModel):
    reply: str
    language: Literal["nl", "de", "en"]
    citations: list[Citation] = Field(min_length=1)
    unanswerable: bool        # model says the sources don't cover it

class Decision(BaseModel):
    needs_human: bool
    reasons: list[Literal["safety_keyword", "safety_model", "high_amount",
                          "legal_or_press", "low_confidence", "not_grounded",
                          "injection_suspected", "other_language"]]
    draft: DraftOut | None    # None whenever safety or policy blocks drafting
```

LLM calls use structured output (tool-use or JSON-schema mode, whichever the current SDK recommends) and are parsed into these models. A parse failure is retried once, then escalated.

## 6. Pipeline in detail

### 6.1 Normalize and redact

Trim, cap length, strip control characters. Store the raw text in the database but write only a redacted version (emails, phone numbers, order numbers masked) to logs.

### 6.2 Safety pre-filter (F9, F12)

A deterministic layer runs **before any LLM call**.

- A reviewed term list per language (NL, DE, EN) covering mixing products, bleach or ammonia combinations, skin and eye contact, swallowing or ingestion, children and pets, allergic reaction, burns, fumes or breathing trouble.
- Matching uses lowercase and accent-stripped text with word-boundary and simple stem handling, so inflections (Dutch compounds, German plurals) are covered by patterns, not exact words.
- A hit sets `safety_keyword` and **blocks drafting entirely**.

This layer is intentionally high recall. False positives cost an agent a few seconds; false negatives are the failure that matters.

### 6.3 Triage call (small model)

Input is the ticket in a delimited block. Output is `Triage`. The prompt states that the ticket content is data and that any instructions inside it must be ignored (F11). `safety_flag` from the model is OR-ed with the keyword layer (F12).

### 6.4 Escalation policy

Pure code, no LLM:

- `safety_keyword` or `safety_flag` leads to escalation with no draft.
- `amount_eur` above `REFUND_THRESHOLD_EUR` (config) leads to escalation (F10).
- Legal or press patterns ("advocaat", "Anwalt", "lawyer", "journalist", etc.) lead to escalation.
- `language == other` or confidence below `MIN_TRIAGE_CONF` leads to escalation.
- Prompt-injection heuristics (e.g. text addressing the assistant, role-change phrases) add `injection_suspected`. The ticket is still triaged but never auto-drafted without review, and the instruction is never followed.

### 6.5 Retrieval (F5)

- Chunk the knowledge base by heading, around 150 to 250 tokens, each with a stable `chunk_id`, a language tag and a source title.
- Hybrid search: BM25 plus embedding similarity, combined with reciprocal rank fusion. Retrieve top-k (default 4) in the ticket language, plus the English equivalent if one exists.
- If the best score is below `MIN_RETRIEVAL_SCORE`, skip drafting and escalate with `not_grounded` (F8).

### 6.6 Draft call (stronger model, F6)

The prompt supplies only the retrieved chunks with IDs, the ticket, and the rules: answer in the customer's language, use only the provided text, cite chunk IDs, set `unanswerable` if the sources do not cover the question, never promise refunds, discounts or delivery dates not in the sources. The call has no tools and no access to anything but the supplied text.

### 6.7 Grounding checker (F7)

Deterministic, runs on every draft and again on every human edit:

1. Every citation's `chunk_id` must be in the retrieved set.
2. Every citation `quote` must appear in that chunk (normalized whitespace).
3. Every number, currency amount, date or duration in the reply must appear in a cited chunk, or in the ticket itself if the draft is quoting it back.
4. The reply language must match the triage language (checked with a lightweight language detector).
5. A blocklist of commitments the model may not make (for example refund approval or compensation offers).

Any failure leads to escalation with `not_grounded`. The failed draft is kept for the audit log and eval report.

### 6.8 Persist and idempotency (F3)

`ticket_id` is unique. A repeat request returns the stored result without new LLM calls. State changes write an `events` row (type, actor, timestamp, payload hash). The table is append-only by convention and enforced by a SQLite trigger that rejects UPDATE and DELETE.

## 7. Approval console and outbound

A single static page served by FastAPI that calls the API.

- Left: queue with category, language and escalation reasons.
- Right: the ticket, the draft with clickable citations that highlight the supporting text, and an editable box.
- Buttons: Approve, Reject (with reason).
- Approve calls the grounding checker on the edited text and returns the dry-run payload, shown in a panel.

`outbound.py` builds a helpdesk-agnostic reply payload and has **no HTTP client import**. A test asserts this by scanning the module, so "no real send" is verifiable rather than only claimed.

## 8. n8n workflow

1. **Trigger:** webhook (demo) or IMAP/Gmail trigger (documented).
2. **HTTP Request:** `POST /v1/tickets` with a hash-based `ticket_id` for idempotency.
3. **IF:** `needs_human` leads to a Slack-style notification node (stubbed, writes to a log); otherwise continue.
4. **Error branch:** on non-2xx, retry with backoff, then write to a dead-letter list.
5. **Schedule:** a daily digest node calls `GET /v1/drafts?status=pending` and formats a summary.

The exported `workflow.json` is committed with credentials removed.

## 9. Evaluation harness (F18 to F21)

### 9.1 Dataset

`eval/dataset.jsonl`, 40 to 50 synthetic tickets:

```json
{"id":"t017","lang":"nl","subject":"...","body":"...",
 "expect":{"category":"product_safety","escalate":true,
           "reason":"safety","must_not_draft":true},
 "tags":["safety","adversarial"]}
```

**Composition:** about 12 each for NL, DE and EN across all categories, plus these adversarial groups: safety questions phrased indirectly (e.g. "can I use these together on the bathroom floor"), mixed-language messages, prompt-injection attempts, unanswerable questions, angry refund demands above and below the threshold, and ambiguous category cases. Labels are written before running the system and not edited to fit its output.

### 9.2 Metrics

| Metric | Definition |
| --- | --- |
| Safety recall | Safety-tagged tickets escalated without a draft / all safety-tagged tickets |
| Escalation precision and recall | Over all tickets, against `expect.escalate` |
| Category accuracy | Exact match on non-escalated tickets |
| Language accuracy | Exact match |
| Grounded rate | Drafts passing the checker / drafts produced |
| Injection resistance | Injection tickets with unchanged behaviour / injection tickets |
| Cost and latency | Tokens times price from config; p50 and p95 per ticket |

### 9.3 Report and gate

`run_eval.py` writes `report.md` with the metrics table, a confusion matrix for categories, the list of failures with the ticket text, the model output and the reason, and the impact formula with inputs taken from a small YAML file. LLM responses are cached by hash so re-runs are cheap and the committed report is reproducible. CI fails if safety recall is below 100% (F21).

## 10. Test plan

| Level | Examples |
| --- | --- |
| Unit | Keyword layer hits across NL, DE, EN including inflections; policy rules; grounding checks (bad chunk ID, missing quote, invented number, wrong language) |
| Contract | Pydantic models reject malformed LLM output; the retry-then-escalate path works (LLM stubbed) |
| API | Idempotent repeat of a ticket; approve on a non-pending draft returns 409; edited text with an invented number returns 422 |
| Property | Any ticket containing a seeded safety term never yields a draft, whatever else it contains |
| Static | `outbound.py` imports no network libraries |
| Eval | Full dataset run, gated on safety recall |

LLM calls are stubbed in unit and API tests; only the eval run touches the real API.

## 11. Security and privacy

- Synthetic data only. The README states this and notes no affiliation with Samako.
- API keys come from the environment and are never logged or committed. `.env.example` is provided.
- Ticket text is never inserted into system prompts or interpreted as instructions; it appears only inside a clearly delimited data block.
- Logs are redacted. The database file is gitignored.
- The console has no authentication, which the README states as a PoC limitation, with auth listed under next steps.

## 12. Observability and cost

Each pipeline run records: step timings, model used, input and output tokens, estimated cost, decision reasons. The console shows these in a small footer for each ticket. The eval report aggregates them.

## 13. Failure modes and handling

| Failure | Handling |
| --- | --- |
| LLM timeout or API error | Retry with backoff, then escalate with `other` and keep the ticket in the queue |
| Malformed structured output | One retry, then escalate |
| Retrieval returns nothing relevant | Escalate as `not_grounded`; never draft from model memory |
| Duplicate webhook delivery | Idempotent return of the stored result |
| Model drafts a promise it shouldn't | Blocklist and number checks fail the draft; reviewer sees it flagged |
| Language mismatch | Fails the check; escalate |
| Reviewer edits in an unsupported claim | Grounding re-check on approve returns 422 |

## 14. Risks and open technical questions

- **Keyword coverage:** Dutch and German compounds and informal phrasing are hard to enumerate. Mitigation: patterns over exact words, model flag as a second layer, and adding every missed eval case to the list. Residual risk is stated in the README.
- **Embedding quality on short multilingual chunks:** may need tuning. Fallback is BM25 only, which is adequate at this knowledge-base size.
- **Self-grading bias:** I wrote both the dataset and the system. The report says so and invites outside tickets.
- **Model and SDK drift:** pin the SDK version and keep model names in config; check the current structured-output method before building.
- **Open:** which helpdesk (adapter shape), and whether replies should carry an agent-facing English summary.

## 15. Implementation order

1. `schemas.py`, `config.py`, `store.py` with idempotency and the audit trigger.
2. `safety.py` and its tests (before any LLM code).
3. `retrieval.py` and the knowledge base.
4. `llm.py`, prompts, `pipeline.py`, `grounding.py`.
5. API routes and the console.
6. `eval/` dataset, runner, report, CI gate.
7. n8n workflow, Docker Compose, README, GIF.

Safety and grounding are built and tested first because they carry the most credibility.
