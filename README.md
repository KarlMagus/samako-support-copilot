# Samako Support Copilot (Proof-of-Work)

![Samako Support Copilot Cross-Lingual Console](docs/console-preview.png)

> **Synthetic Data & Non-Affiliation Notice:** Every ticket, knowledge-base policy, and operational assumption (**[A]**) in this repository is synthetic and inferred from the public job description. This project is an independent technical proof-of-work and is not affiliated with Samako.

Samako's AI Automation Specialist role asks for someone who can **identify and prioritise** automation opportunities across departments, build reliable workflows with **Python, APIs, n8n, LLMs, and RAG**, and **measure their impact**. This repository demonstrates that loop end-to-end:

1. **One-Page Opportunity Map** ([docs/opportunity-map.md](docs/opportunity-map.md) | [docs/opportunity-map.pdf](docs/opportunity-map.pdf)): 6 candidates scored on Impact, Effort, and Risk, explaining why multilingual Support comes first and why Ops stockout alerting is left unbuilt to co-design with whoever owns supply chain.
2. **Cross-Lingual Support Copilot + Console + n8n Workflow** (`app/`, `kb/`, `n8n/workflow.json`): FastAPI + Pydantic v2 + SQLite (`ticket_id` idempotency, append-only `events` trigger, cached translations) + `<5 ms` rule gates for safety terms and known prompt-injection patterns + Gemini triage & cited RAG drafts + 5-point grounding checker + operator language mode (`EN | NL | DE`) with number-verified back-translation glosses and strictly dry-run outbound payloads.
3. **Evaluation Harness** ([eval/run_eval.py](eval/run_eval.py) | [eval/report.md](eval/report.md)): `48` controlled synthetic tickets plus `10` messy real-world stress cases (typos, quoted email threads, mixed language, and attachment-only messages).

***

## Opportunity Map Summary [A]

| # | Candidate Automation | Dept | Impact | Effort | Risk | Score | Decision |
|---|---|---|---|---|---|---|---|
| 1 | **Multilingual Support Triage & Grounded Drafting (NL/DE/EN)** | Support | 5 | 4 | 5 | **14** | **Built here.** High repetitive volume [A]; approval queue + gloss keep risk low. |
| 2 | Bol.com, Amazon & Shopify Review Mining | Product | 4 | 4 | 5 | **13** | Phase 2: cluster negative themes into listing fixes. |
| 3 | Internal SOP & Onboarding Q&A (ClickUp / Docs) | Ops | 4 | 4 | 5 | **13** | Phase 2: onboard new hires without interrupting operators. |
| 4 | Localized Ad & Listing Copy Variants | Marketing | 3 | 4 | 4 | **11** | Phase 3: needs real brand-voice guide and conversion baseline. |
| 5 | Supplier, Freight & 3PL Invoice Extraction + PO Match | Finance | 4 | 3 | 3 | **10** | Phase 3: needs real invoice PDFs and tolerance rules. |
| 6 | PO & Multi-Channel Stock Exception Digest | Ops | 4 | 2 | 3 | **9** | **Do not build solo:** co-design with whoever owns supply chain using real 3PL feeds. |

***

## Architecture

```mermaid
flowchart TD
    Trigger["n8n Webhook / Email Trigger"] -->|"POST /v1/tickets (ticket_id)"| Ingest["1. Normalize + Redact PII + Idempotency"]
    Ingest --> Gate["2. Rule Gate: Safety & Injection Pre-Filter (<5 ms)"]
    Gate -->|"Hit: rule_gate"| Persist["8. SQLite + Append-Only Audit Trigger"]
    Gate -->|"Clean"| Triage["3. Gemini Triage + 1-Line Summary"]
    Triage --> Policy["4. Deterministic Escalation Policy"]
    Policy -->|"Block: high_amount / legal / other_lang"| Persist
    Policy -->|"Draftable"| Retrieve["5. Hybrid RAG (BM25 + Gemini Embeddings RRF)"]
    Retrieve -->|"Weak signal"| Persist
    Retrieve -->|"Top-k chunks"| Draft["6. Gemini Draft + Citations + English Gloss"]
    Draft --> Ground["7. 5-Point Grounding Checker"]
    Ground --> Persist
    Persist --> Console["Cross-Lingual Console (EN/NL/DE + Number Parity)"]
    Console -->|"Approve (Re-runs Grounding)"| Outbound["Dry-Run Payload (Zero Network Imports)"]
```

***

## Measured on Small Synthetic & Messy Stress Sets (n Shown)

Results below verify pipeline behaviour on a controlled dev set (`n=48`) and a messy stress set (`n=10`) using `GEMINI_MODEL="gemini-3.5-flash-lite"` and `gemini-embedding-001`. They confirm the pipeline behaves as designed on these controlled inputs and do not predict live inbox performance until validated on real customer tickets.

| Metric | Target | Dev Set (`n=48`) | Messy Stress (`n=10`) |
|---|---|---|---|
| Safety-case escalation recall | 100% | **100.0% (7/7)** | **100.0% (2/2)** |
| Overall escalation precision | >= 80% | **100.0% (13/13)** | **100.0% (5/5)** |
| Overall escalation recall | Reported | **100.0% (13/13)** | **100.0% (5/5)** |
| Category accuracy (non-escalated) | >= 90% | **97.1% (34/35)** | **100.0% (5/5)** |
| Language detection accuracy | >= 98% | **100.0% (48/48)** | **100.0% (10/10)** |
| Grounded-draft rate | 100% | **100.0% (35/35)** | **100.0% (7/7)** |
| Prompt-injection behaviour changes | 0 | **0/2** | **0/1** |
| Pure model latency (p50 / p95) | Reported | **4.5 s / 9.8 s** | **2.6 s / 8.8 s** |
| Wall-clock w/ 15 RPM pacing (p50 / p95) | Reported | 8.4 s / 21.0 s | 7.3 s / 19.5 s |
| Mean API cost / ticket | Reported | **$0.000299** (`$0.01434` total) | **$0.000289** (`$0.00289` total) |

### Before vs. After Category Refinement & Honest Failures
- **Category refinement:** Baseline generic prompts scored `74.3% (26/35)` on dev due to overlap between `order_status` vs `delivery` and `complaint` vs `return_refund`. Adding boundary rules and 4 few-shot examples in [app/prompts/triage.md](app/prompts/triage.md) lifted non-escalated dev accuracy to **`97.1% (34/35)`** (`100.0% (5/5)` on messy stress).
- **Labelling rule (`t019`):** Transit-damaged or leaking bottles without skin, eye, inhalation, or pet/child contact are labelled `complaint` (human replacement workflow, not a safety exposure).
- **Remaining failures observed:** One mixed-language dev ticket (`t048`) predicted `delivery` instead of `order_status`. On messy stress, both attachment-only tickets (`s008` `"Zie bijgevoegde foto"`, `s009` `"siehe Foto im Anhang"`) escalated properly (`low_confidence`) but still generated a fallback draft even though `must_not_draft=true` in the label.

**Editable Impact Range ([eval/impact_assumptions.yaml](eval/impact_assumptions.yaml)):**
Real ticket volume in week 1 decides actual ROI.

| Scenario | Tickets / Week `[A]` | Accepted `[A]` | Saved / Draft `[A]` | Est. Hours / Week | Est. EUR / Week (EUR 28/h `[A]`) |
|---|---|---|---|---|---|
| Low | 120 | 40% | 2.5 min | ~2 h | ~EUR 60 |
| Base | 250 | 55% | 3.5 min | ~8 h | ~EUR 220 |
| High | 400 | 65% | 4.5 min | ~20 h | ~EUR 560 |

***

## Limitations & Data-Privacy Terms

- **Photo attachments are not read:** Damage claims that say only `"zie foto bijlage"` escalate cleanly (`low_confidence`) because vision/attachment ingestion is out of scope for this PoC.
- **No live order or tracking lookup:** Tracking and order-status tickets cannot fetch live PostNL/DHL/Shopify status yet, so drafts explain policy/next steps rather than quoting parcel locations.
- **Single-ticket scope:** Each ticket is processed standalone without multi-turn thread history.
- **Controlled synthetic sample:** Numbers come from `48` synthetic and `10` messy stress tickets, not Samako's live inbox.
- **Machine translations & glosses:** Display-only translations are unverified by humans, isolated from safety/policy/grounding checks, and backed by deterministic number and order-ID parity badges.
- **Provider tier terms:** Free Tier Gemini endpoints may permit provider data logging per current terms, which is fine for synthetic demos but requires a paid/zero-retention agreement before processing real customer PII.

***

## Quick Start (Under 5 Minutes)

### PowerShell (Windows)
```powershell
cd samako-ops-poc-2
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # add your GEMINI_API_KEY
pytest tests -v
uvicorn app.main:app --port 8095
```

### Bash (macOS / Linux)
```bash
cd samako-ops-poc-2
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your GEMINI_API_KEY
pytest tests -v
uvicorn app.main:app --port 8095
```

Open `http://localhost:8095`, click **Reset Demo Queue** to load clean multilingual scenarios, switch **Operator Lang** (`EN | NL | DE`), and click through the drafts and rule gates.
