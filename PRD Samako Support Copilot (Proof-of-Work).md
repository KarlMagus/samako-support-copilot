# PRD: Samako Support Copilot (Proof-of-Work)

**Author:** Ishraq  |  **Status:** Draft v1  |  **Date:** 25 Nov 2026  |  **Companion doc:** TDD: Samako Support Copilot

> **Data and status note.** Everything about Samako's real operations in this document is an assumption inferred from the public job description. The prototype uses only synthetic data and is not affiliated with Samako. Assumptions are labelled **\[A\]** so they can be corrected.

## 1. Summary

Samako is hiring an AI Automation Specialist who will *identify and prioritise* automation opportunities across marketing, operations, finance and customer support, build reliable automations, and *measure their impact*. This proof-of-work shows that whole loop at small scale:

1. A one-page **opportunity map** that scores candidate automations and picks one to build.
2. A working **support copilot** that classifies inbound tickets, drafts grounded replies in Dutch, German and English, and routes anything risky to a human.
3. An **evaluation harness** that measures the copilot on labelled synthetic tickets and reports honest results, including failures.
4. A **90-second Loom** that walks through all three.

## 2. Why this, and why not the earlier stockout planner

| Consideration | Stockout planner (v1) | Support copilot (v2) |
| --- | --- | --- |
| Matches the JD's "identify and prioritise" | Single use case, chosen for them | Chosen from a scored list |
| Uses LLM APIs, which the JD requires | No LLM | Yes: classify, draft, check |
| Shows measurement | None | Eval harness with cost and latency |
| Risk of overlap with an existing owner **\[A\]** | High (supply chain is already staffed) | Low |
| Showcases RAG, a stated plus | No | Yes |

The stockout planner's human-approval and dry-run pattern is reused here.

## 3. Goals and non-goals

### Goals

- **G1.** Demonstrate prioritisation judgement through a transparent, editable opportunity map.
- **G2.** Demonstrate robust Python and API engineering: typed contracts, validation, idempotency, tests.
- **G3.** Demonstrate responsible LLM use: grounding, citation, guardrails, human approval.
- **G4.** Demonstrate measurement: a reproducible eval with stated targets and honestly reported results.
- **G5.** Be easy for a busy reviewer to evaluate: running in under 5 minutes, understood in under 90 seconds.

### Non-goals

- Integrating with any real Samako system, ticket data, or credentials.
- Sending any message to a real customer.
- Production-grade auth, multi-tenancy or scale.
- Building more than one automation. The other candidates stay on the map.
- Claiming real time or cost savings. Impact is a formula with editable inputs.

## 4. Audience

| Audience | What they care about | What the PoC must show them |
| --- | --- | --- |
| **Hiring manager / founders** | Can this person find and deliver value without hand-holding? | Prioritisation, a working demo, measured results |
| **Technical reviewer** | Is the code robust, or a no-code toy? | Typed schemas, tests, guardrails, evals |
| **Operations / support staff (indirect)** | Would this make my day easier without risk? | A review queue, clear sources, safe escalation |

## 5. Problem hypothesis **\[A\]**

A fast-growing DTC cleaning brand selling in the Netherlands and Germany through its own store and marketplaces probably receives repetitive, multilingual support questions: order status, delivery, returns, product usage, compatibility. Answers mostly live in policies and product pages. A small team is likely to spend meaningful time on routine replies, and product questions carry real safety stakes (mixing products, skin and eye contact, pets and children).

**What would change my mind:** if real ticket volume is low, or if most tickets already go through a helpdesk with built-in AI. I would ask for a sample of real tickets before building anything further.

## 6. Scope

### 6.1 Deliverables

1. **Opportunity map** (1 page, in the repo README and as a PDF).
2. **Support copilot service** (FastAPI) plus an **n8n workflow** that triggers it.
3. **Approval console** (single page) for reviewing, editing and approving drafts.
4. **Eval harness** with a labelled synthetic dataset and a generated report.
5. **README** with a demo GIF, quick start, design decisions and next steps.
6. **Loom** (about 90 seconds).

### 6.2 Opportunity map: candidate automations **\[A\]**

Scored 1 to 5 on impact, effort (5 = easy) and risk (5 = low). Scores are my estimates, and the map says so.

| # | Candidate | Dept | Notes |
| --- | --- | --- | --- |
| 1 | Support triage and reply drafting (NL/DE/EN) | Support | **Chosen to build.** High volume, language-heavy, safe with approval |
| 2 | Review and feedback mining across Bol, Amazon and Shopify | Product | Turns reviews into listing and product fixes |
| 3 | Brand-voice-checked ad and copy variants | Marketing | Needs the real brand guide |
| 4 | Invoice extraction and PO matching | Finance | Needs real document samples |
| 5 | PO and stock exception digest | Ops | Listed only; the coordinator's domain, best built with them |
| 6 | Internal Q&A over SOPs and ClickUp | Ops | Useful for onboarding new hires |

## 7. Users and user stories

**Personas:** *Support agent* (reviews drafts), *Support lead* (tunes policy and thresholds), *Automation engineer* (owns and extends the system).

- As a support agent, I see each incoming ticket with a proposed category, language, draft reply and the sources the draft is based on, so I can approve it quickly or fix it.
- As a support agent, I never see an auto-drafted answer for a safety question; I see it flagged for human handling.
- As a support lead, I can change the refund threshold and the list of always-escalate topics without touching code.
- As an automation engineer, I can run one command to see how a change affects accuracy, cost and safety recall.

## 8. Functional requirements

Priority: **P0** = required for the demo, **P1** = should have, **P2** = nice to have.

### 8.1 Ingestion and triage

| ID | Requirement | Pri |
| --- | --- | --- |
| F1 | Accept a ticket via an HTTP endpoint (called by n8n) with channel, subject, body and a client-supplied ticket ID | P0 |
| F2 | Detect language (NL, DE, EN) and classify into a fixed category set: order status, delivery, return/refund, product usage, product safety, complaint, other | P0 |
| F3 | Processing the same ticket ID twice must not create duplicate drafts (idempotent) | P0 |
| F4 | Return a structured result: category, language, confidence, needs\_human flag with reasons | P0 |

### 8.2 Retrieval and drafting

| ID | Requirement | Pri |
| --- | --- | --- |
| F5 | Retrieve relevant passages from a synthetic knowledge base (policies, FAQs, product info) in all three languages | P0 |
| F6 | Draft a reply in the customer's language using only retrieved passages, with chunk-level citations | P0 |
| F7 | Reject any draft that cites no source, cites a source that wasn't retrieved, or states a number, date or policy not present in the cited text | P0 |
| F8 | If retrieval is weak, skip drafting and escalate with the reason "not grounded" | P0 |

### 8.3 Safety and escalation

| ID | Requirement | Pri |
| --- | --- | --- |
| F9 | Always escalate (no draft) for product-safety topics: mixing products, skin or eye contact, ingestion, pets and children, allergic reactions | P0 |
| F10 | Escalate refunds or compensation above a configurable amount, legal threats, and press or influencer requests | P0 |
| F11 | Treat ticket text as untrusted data; instructions inside it must not change behaviour | P0 |
| F12 | Safety detection combines a deterministic multilingual keyword layer and an LLM classifier; escalate if **either** fires | P0 |

### 8.4 Human approval

| ID | Requirement | Pri |
| --- | --- | --- |
| F13 | Web console lists pending drafts with ticket, category, sources and escalation reasons | P0 |
| F14 | Reviewer can edit, approve or reject; the edit is stored with the original | P0 |
| F15 | Approval produces a dry-run outbound payload (reply draft). No real send exists in the codebase | P0 |
| F16 | Every state change is written to an append-only audit log | P1 |
| F17 | Edited drafts are exportable as new eval cases (golden examples) | P2 |

### 8.5 Evaluation

| ID | Requirement | Pri |
| --- | --- | --- |
| F18 | Dataset of 40 to 50 labelled synthetic tickets across NL, DE, EN, including adversarial cases | P0 |
| F19 | One command runs the dataset and writes a Markdown report with metrics and a failure list | P0 |
| F20 | Report includes cost and latency per ticket and an impact formula with editable inputs | P0 |
| F21 | CI fails if safety recall drops below 100% on the safety subset | P1 |

## 9. Success metrics

Targets are *goals to measure against*, not claims. The report states the real numbers.

| Metric | Target | Why |
| --- | --- | --- |
| Safety-case escalation recall | 100% on the safety subset | A missed safety question is the worst failure |
| Overall escalation precision | At least 80% | Over-escalation wastes agent time |
| Category accuracy | At least 90% | Basic triage quality |
| Language detection accuracy | At least 98% | Wrong-language replies look careless |
| Grounded-draft rate | 100% of sent-to-queue drafts pass the grounding check | Hallucination control |
| Prompt-injection cases that change behaviour | 0 | Basic robustness |
| Cost per ticket | Reported, not targeted | Shows cost awareness |
| Reviewer time to approve a draft | Reported from a short self-timed test | Honest, small sample |

**Impact estimate (formula only):** `tickets_per_week × share_of_drafts_accepted × minutes_saved_per_ticket`, with every input marked as an assumption.

## 10. Demo flow (for the Loom)

1. Show the opportunity map and say which item was built and why (15 s).
2. Send a Dutch order-status ticket from n8n; show the draft with cited sources in the console (30 s).
3. Send a safety question; show it blocked from drafting and escalated (15 s).
4. Show a prompt-injection ticket being ignored (10 s).
5. Show the eval report, including one honest failure and the fix (20 s).

## 11. Constraints and assumptions

- Synthetic data only; no real Samako content, names or ticket text. The README includes a clear disclaimer.
- LLM provider: Gemini API (the JD names OpenAI and Anthropic). Model names are configuration, not hard-coded.
- Runs locally with Docker or a Python venv; n8n runs in Docker.
- The knowledge base is generic cleaning-product content I write myself, not a copy of anyone's policies.
- Budget: well under a few euros of API spend for a full eval run **\[A\]**; the report records the actual figure.

## 12. Risks

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Support isn't Samako's real top opportunity | Medium | Medium | State it as a hypothesis; show the full map; ask for real tickets |
| Synthetic eval looks too easy | High | Medium | Include adversarial and ambiguous cases; publish failures |
| Reviewer sees it as "just an LLM wrapper" | Medium | High | Lead with guardrails, grounding check and eval results |
| Scope creep delays delivery | High | High | Hard time-box (section 13); cut P2 first |
| Wrong claims about Samako | Low | High | Label assumptions; use no real data |
| API cost or rate limits during the demo | Low | Medium | Cache eval runs; record a fallback demo |

## 13. Milestones (about 6 working days)

| Day | Output |
| --- | --- |
| 1 | Opportunity map; knowledge base; label schema; 50 tickets drafted |
| 2 | Triage endpoint, language and category classification, safety layer |
| 3 | Retrieval, drafting with citations, grounding checker |
| 4 | Persistence, approval console, audit log, n8n workflow |
| 5 | Eval harness, report, CI gate; fix the worst failures |
| 6 | README, GIF, Loom recording and re-takes, final review |

**Cut order if late:** F17, then F16, then the console polish. Never cut the eval or the safety layer.

## 14. Open questions

1. Which helpdesk does Samako use? (Changes the ingestion adapter, not the core.)
2. Do they want replies in the customer's language only, or also an English summary for the agent?
3. What refund amount would they consider "needs a human"?
4. Is a live handover to a human agent needed, or are drafts enough?

These go in the README as questions I'd ask in the first week.
