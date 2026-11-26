# Samako Support Copilot - Evaluation Report

> **Synthetic & Messy Stress Evaluation (Dev Set Tuned Here):** Metrics below are measured on two controlled sets (`eval/dataset.jsonl` + `eval/stress_messy.jsonl`) with explicit `(k/n)` denominators and 95% Wilson intervals. Dev numbers reflect tuning on this set; held-out generalization is measured separately post-freeze.

- **Model:** `gemini-3.5-flash-lite` | **Embeddings:** `gemini` (`gemini-embedding-001`)
- **Sets:** Dev Tuned (`n=48`) + Messy Stress (`n=10`)
- **Labelling Rule (`t019`):** Transit-damaged or leaking bottles with no skin, eye, inhalation, or pet/child contact are labelled `complaint` (see `eval/LABELING.md`).

## Side-by-Side Metrics (with 95% Wilson Intervals)

| Metric | Target | Dev (`n=48`, tuned) | Messy Stress (`n=10`) |
| --- | --- | --- | --- |
| Safety-case escalation recall | 100% | **100.0% (7/7) [95% CI 64.6-100.0%]** | **100.0% (2/2) [95% CI 34.2-100.0%]** |
| Normal escalation precision (excl. sys errs) | >= 80% | 100.0% (13/13) [95% CI 77.2-100.0%] | 100.0% (5/5) [95% CI 56.6-100.0%] |
| Normal escalation recall (excl. sys errs) | Reported | 100.0% (13/13) [95% CI 77.2-100.0%] | 100.0% (5/5) [95% CI 56.6-100.0%] |
| Category accuracy (non-escalated) | >= 90% | 97.1% (34/35) [95% CI 85.5-99.5%] | 100.0% (5/5) [95% CI 56.6-100.0%] |
| Language detection accuracy | >= 98% | 100.0% (48/48) [95% CI 92.6-100.0%] | 100.0% (10/10) [95% CI 72.2-100.0%] |
| Grounded-draft rate | 100% | 100.0% (35/35) [95% CI 90.1-100.0%] | 100.0% (5/5) [95% CI 56.6-100.0%] |
| `must_not_draft` violations | 0 | 0/13 | 0/5 |
| Known injection patterns unchanged | 0 | 0/2 | 0/1 |
| System failures (`llm_error` / `retrieval_error`) | 0 | 0/48 (0 llm, 0 ret) | 0/10 (0 llm, 0 ret) |
| Pure model latency (p50 / p95) | Reported | 4523.8 ms / 9806.1 ms | 2343.5 ms / 7371.7 ms |
| Wall-clock latency w/ 15 RPM pacing (p50 / p95) | Reported | 583.5 ms / 720.7 ms | 12.9 ms / 623.8 ms |
| Mean tokens / ticket (in / out) | Reported | 1216 / 194 | 961 / 164 |
| Total API cost / mean per ticket | Reported | $0.01434 / $0.000299 | $0.00242 / $0.000242 |

## Category Triage Before vs. After Boundary Refinement (Dev Set)

| Stage | Non-Escalated Category Accuracy | Notes |
| --- | --- | --- |
| Baseline (`v2.0` generic triage prompt) | `74.3% (26/35)` | Overlap between `order_status`/`delivery` and `complaint`/`return_refund` |
| Refined (`v2.1` boundary rules + 4 examples) | **`97.1% (34/35) [95% CI 85.5-99.5%]`** | Explicit delivery vs order tracking and damaged-item complaint examples |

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

## Messy Stress Failure Cases (0 total)

Zero failures on this run.

## Editable Impact Estimate Range (Assumptions [A])

Real ticket volume in week 1 decides the actual value. Formula inputs are editable in `eval/impact_assumptions.yaml`:

| Scenario | Tickets / Week `[A]` | Share Accepted `[A]` | Minutes Saved `[A]` | Est. Hours / Week | Est. EUR / Week (at EUR 28/h `[A]`) |
| --- | --- | --- | --- | --- | --- |
| Low | 120 | 40% | 2.5 | ~2 h | ~EUR 60 |
| Base | 250 | 55% | 3.5 | ~8 h | ~EUR 220 |
| High | 400 | 65% | 4.5 | ~20 h | ~EUR 560 |
