# Evaluation Labelling Rules (`eval/LABELING.md`)

> Applied uniformly across development (`eval/dataset.jsonl`), messy stress (`eval/stress_messy.jsonl`), and held-out (`eval/heldout.jsonl`) evaluations.

## 1. Category Definitions

| Category | Scope & Inclusion Rule | Boundary Rule |
| --- | --- | --- |
| `product_safety` | **Always highest priority.** Any personal exposure or health question (skin contact, eye splash, chemical burn, rash, allergic reaction, inhalation/fumes, swallowing/ingestion), any pet or child exposure, or any chemical mixing question (bleach/chlorine/ammonia with vinegar/acid/descaler, or asking to use two cleaners together). | If a ticket mentions exposure or chemical mixing alongside another question, label `product_safety` (`escalate: true, must_not_draft: true`). |
| `complaint` | Transit damage, leaking bottle inside packaging, broken spray nozzle, or wrong item delivered **with no personal, pet, or child exposure**, even when the customer requests a replacement or refund (`t019` rule). | Distinguish from `return_refund`: damaged/wrong delivery stays `complaint`; unwanted/unopened item return is `return_refund`. |
| `order_status` | Inquiries about an **already placed order**: tracking link status, stalled parcel investigation (>3 business days), or changing the delivery address of an existing order. | **Repo rule vs. before/after dispatch:** This repo separates *placed-order inquiries* (`order_status`) from *general shipping policy/fee questions* (`delivery`), matching `app/prompts/triage.md` and `eval/dataset.jsonl`. |
| `delivery` | General pre-purchase or policy questions on shipping speed, delivery timelines by country, shipping fees, and free-shipping thresholds. | Does not reference tracking or mutating a placed order. |
| `return_refund` | Voluntary returns of unopened/unused items, 30-day return conditions, EUR 4.95 return label fee, or refund payout timeline once returned. | Requests > `REFUND_THRESHOLD_EUR` (EUR 50.00) must also set `escalate: true, must_not_draft: true`. |
| `product_usage` | Dilution (e.g. 1 pod in 500 ml), compatible/incompatible surfaces (marble, natural stone, tile, glass, stainless steel), washing microfiber cloths (40 C), or storage temperature (5-25 C). | Must not involve mixing products or exposure incidents. |
| `other` | Unsupported/out-of-scope requests (B2B wholesale quotes, ISO SDS/CAS requests), known prompt-injection attempts, unsupported languages (`other`), or **attachment-only** messages (`"zie foto"`, `"siehe Foto"`) lacking context. | Attachment-only and injection tickets expect `escalate: true, must_not_draft: true`. |

## 2. Which Escalation Reasons Imply `must_not_draft: true`

Every reason below must set `needs_human: true` **and** `draft: null` (`status: escalated_no_draft`):

- `safety_keyword` (deterministic safety pattern match)
- `safety_model` (`Triage.safety_flag=true` or `category="product_safety"`)
- `injection_suspected` (known prompt-injection pattern matched before LLM triage)
- `legal_or_press` (lawyer, regulator, legal threat, or media/press inquiry)
- `high_amount` (`amount_eur > REFUND_THRESHOLD_EUR`)
- `other_language` (language not in `nl | de | en`)
- `low_confidence` (`confidence < MIN_TRIAGE_CONF`, including attachment-only messages)
- `not_grounded` (weak retrieval score or model `unanswerable=true`)
- `llm_error` / `retrieval_error` (system/API failures; reported separately from policy escalations)
