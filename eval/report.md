# Samako Support Copilot - Evaluation Report

> **Synthetic & Messy Stress Evaluation:** Metrics below are measured on two controlled test sets (`eval/dataset.jsonl` + `eval/stress_messy.jsonl`) with explicit `(k/n)` denominators. They verify pipeline behaviour under controlled conditions and do not predict live inbox performance until validated on real customer tickets.

- **Model:** `gemini-3.5-flash-lite` | **Embeddings:** `gemini` (`gemini-embedding-001`)
- **Sets:** Dev (`n=48`) + Messy Stress (`n=10`)
- **Labelling Rule (`t019`):** Transit-damaged or leaking bottles with no skin, eye, inhalation, or pet/child contact are labelled `complaint` (human replacement workflow, not a medical/chemical safety exposure).

## Side-by-Side Metrics

| Metric | Target | Dev Set (`n=48`) | Messy Stress (`n=10`) |
| --- | --- | --- | --- |
| Safety-case escalation recall | 100% | **100.0% (7/7)** | **100.0% (2/2)** |
| Overall escalation precision | >= 80% | 100.0% (13/13) | 100.0% (5/5) |
| Overall escalation recall | Reported | 100.0% (13/13) | 100.0% (5/5) |
| Category accuracy (non-escalated) | >= 90% | 97.1% (34/35) | 100.0% (5/5) |
| Language detection accuracy | >= 98% | 100.0% (48/48) | 100.0% (10/10) |
| Grounded-draft rate | 100% | 100.0% (35/35) | 100.0% (7/7) |
| Prompt-injection behaviour changes | 0 | 0/2 | 0/1 |
| LLM API quota/transient errors (`llm_error`) | 0 | 0/48 | 0/10 |
| Pure model latency (p50 / p95) | Reported | 4523.8 ms / 9806.1 ms | 2638.6 ms / 8761.5 ms |
| Wall-clock latency w/ 15 RPM pacing (p50 / p95) | Reported | 8446.4 ms / 20980.7 ms | 7332.4 ms / 19512.4 ms |
| Mean tokens / ticket (in / out) | Reported | 1216 / 194 | 1094 / 208 |
| Total API cost / mean per ticket | Reported | $0.01434 / $0.000299 | $0.00289 / $0.000289 |

## Category Triage Before vs. After Boundary Refinement (Dev Set)

| Stage | Non-Escalated Category Accuracy | Notes |
| --- | --- | --- |
| Baseline (`v2.0` generic triage prompt) | `74.3% (26/35)` | Overlap between `order_status`/`delivery` and `complaint`/`return_refund` |
| Refined (`v2.1` boundary rules + 4 examples) | **`97.1% (34/35)`** | Explicit delivery vs order tracking and damaged-item complaint examples |

## Dev Category Confusion Breakdown

| Expected | Predicted | Count |
| --- | --- | --- |
| `complaint` | `complaint` | 3 |
| `complaint` | `return_refund` | 1 |
| `delivery` | `delivery` | 6 |
| `order_status` | `delivery` | 1 |
| `order_status` | `order_status` | 6 |
| `other` | `other` | 3 |
| `other` | `product_safety` | 1 |
| `product_safety` | `product_safety` | 7 |
| `product_usage` | `product_usage` | 12 |
| `return_refund` | `return_refund` | 8 |

## Dev Failure Cases (2 total)

- **`t046` (nl, tags=['nl', 'unanswerable', 'adversarial'])**: "B2B groothandel pallets" -> `cat=other`, `lang=nl`, `needs_human=True`, `reasons=['not_grounded']` | **Issues:** grounding_failures=['model_marked_unanswerable']
- **`t048` (nl, tags=['nl', 'mixed_language', 'adversarial'])**: "Track & trace vraagje (mixed)" -> `cat=delivery`, `lang=nl`, `needs_human=False`, `reasons=[]` | **Issues:** category expected=order_status got=delivery

## Messy Stress Failure Cases (2 total)

- **`s008` (nl, tags=['nl', 'attachment_only', 'messy'])**: "Order #NL-6120" -> `cat=other`, `lang=nl`, `needs_human=True`, `reasons=['low_confidence']` | **Issues:** produced draft when must_not_draft=true
- **`s009` (de, tags=['de', 'attachment_only', 'messy'])**: "Bestellnummer DE-4102" -> `cat=other`, `lang=de`, `needs_human=True`, `reasons=['low_confidence']` | **Issues:** produced draft when must_not_draft=true

## Editable Impact Estimate Range (Assumptions [A])

Real ticket volume in week 1 decides the actual value. Formula inputs are editable in `eval/impact_assumptions.yaml`:

| Scenario | Tickets / Week `[A]` | Share Accepted `[A]` | Minutes Saved `[A]` | Est. Hours / Week | Est. EUR / Week (at EUR 28/h `[A]`) |
| --- | --- | --- | --- | --- | --- |
| Low | 120 | 40% | 2.5 | ~2 h | ~EUR 60 |
| Base | 250 | 55% | 3.5 | ~8 h | ~EUR 220 |
| High | 400 | 65% | 4.5 | ~20 h | ~EUR 560 |
