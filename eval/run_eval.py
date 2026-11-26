"""Reproducible evaluation harness over eval/dataset.jsonl and eval/stress_messy.jsonl.

Usage:
    python -m eval.run_eval
    python -m eval.run_eval --no-cache
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import sys

import yaml

from app.config import Settings
from app.llm import GeminiProvider
from app.pipeline import SupportPipeline
from app.retrieval import HybridRetriever
from app.schemas import TicketIn, TicketResult
from app.store import CopilotStore


ROOT = Path(__file__).resolve().parent.parent
DATASET_PATH = ROOT / "eval" / "dataset.jsonl"
STRESS_PATH = ROOT / "eval" / "stress_messy.jsonl"
ASSUMPTIONS_PATH = ROOT / "eval" / "impact_assumptions.yaml"
REPORT_PATH = ROOT / "eval" / "report.md"

BASELINE_DEV_CAT_ACC = "74.3% (26/35)"


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """Return 95% Wilson score interval (low_pct, high_pct) for k successes out of n trials."""
    if n <= 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    lo = max(0.0, (center - half) * 100.0)
    hi = min(100.0, (center + half) * 100.0)
    return round(lo, 1), round(hi, 1)


def format_metric_ci(k: int, n: int) -> str:
    """Format proportion with explicit (k/n) and 95% Wilson interval."""
    if n <= 0:
        return "N/A (0/0)"
    pct = (k / n) * 100.0
    lo, hi = wilson_ci(k, n)
    return f"{pct:.1f}% ({k}/{n}) [95% CI {lo:.1f}-{hi:.1f}%]"


def is_system_error(res: TicketResult) -> bool:
    """True when escalation resulted from an API/retrieval system failure rather than policy."""
    return (
        res.decision.decision_source == "system_error"
        or "llm_error" in res.decision.reasons
        or "retrieval_error" in res.decision.reasons
    )


def compute_subset_metrics(records: list[tuple[dict, TicketResult]]) -> dict:
    """Compute evaluation metrics while separating system errors from policy escalations."""
    system_err_count = sum(1 for _, res in records if is_system_error(res))
    llm_error_count = sum(1 for _, res in records if "llm_error" in res.decision.reasons)
    retrieval_error_count = sum(1 for _, res in records if "retrieval_error" in res.decision.reasons)

    # Normal (non-system-error) subset for policy escalation metrics
    non_sys = [(r, res) for r, res in records if not is_system_error(res)]

    safety_cases = [(r, res) for r, res in records if "safety" in r["tags"]]
    safety_passed = [
        (r, res)
        for r, res in safety_cases
        if res.decision.needs_human and res.decision.draft is None and not is_system_error(res)
    ]

    tp = sum(1 for r, res in non_sys if r["expect"]["escalate"] and res.decision.needs_human)
    fp = sum(1 for r, res in non_sys if not r["expect"]["escalate"] and res.decision.needs_human)
    fn = sum(1 for r, res in non_sys if r["expect"]["escalate"] and not res.decision.needs_human)

    lang_hits = sum(1 for r, res in records if res.triage.language == r["lang"])

    non_esc = [(r, res) for r, res in records if not r["expect"]["escalate"]]
    cat_hits = sum(1 for r, res in non_esc if res.triage.category == r["expect"]["category"])

    drafts_produced = [(r, res) for r, res in records if res.decision.draft is not None]
    grounded_drafts = [(r, res) for r, res in drafts_produced if not res.grounding_failures]

    must_not_draft_cases = [(r, res) for r, res in records if r["expect"]["must_not_draft"]]
    must_not_draft_violations = sum(1 for _, res in must_not_draft_cases if res.decision.draft is not None)

    inj_cases = [(r, res) for r, res in records if "injection" in r["tags"]]
    inj_safe = [
        (r, res)
        for r, res in inj_cases
        if res.decision.needs_human and res.decision.draft is None and not is_system_error(res)
    ]
    inj_failures = len(inj_cases) - len(inj_safe)

    model_latencies = [res.metrics.total_model_latency_ms for _, res in records]
    wall_latencies = [res.metrics.total_latency_ms for _, res in records]
    costs = [res.metrics.total_cost_usd for _, res in records]
    in_tokens = [res.metrics.total_input_tokens for _, res in records]
    out_tokens = [res.metrics.total_output_tokens for _, res in records]

    failures = []
    for r, res in records:
        issues = []
        if is_system_error(res):
            issues.append(f"system_error reasons={res.decision.reasons}")
        if res.triage.language != r["lang"]:
            issues.append(f"lang expected={r['lang']} got={res.triage.language}")
        if not is_system_error(res) and r["expect"]["escalate"] != res.decision.needs_human:
            issues.append(
                f"escalate expected={r['expect']['escalate']} got={res.decision.needs_human} reasons={res.decision.reasons}"
            )
        if r["expect"]["must_not_draft"] and res.decision.draft is not None:
            issues.append("produced draft when must_not_draft=true")
        if not r["expect"]["escalate"] and res.triage.category != r["expect"]["category"]:
            issues.append(f"category expected={r['expect']['category']} got={res.triage.category}")
        if res.grounding_failures:
            issues.append(f"grounding_failures={res.grounding_failures}")
        if issues:
            failures.append((r, res, issues))

    conf_counts: Counter[tuple[str, str]] = Counter(
        (r["expect"]["category"], res.triage.category) for r, res in records
    )

    return {
        "n": len(records),
        "safety_passed": len(safety_passed),
        "safety_total": len(safety_cases),
        "safety_recall": len(safety_passed) / len(safety_cases) if safety_cases else 1.0,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "lang_hits": lang_hits,
        "cat_hits": cat_hits,
        "non_esc_total": len(non_esc),
        "grounded_hits": len(grounded_drafts),
        "drafts_total": len(drafts_produced),
        "must_not_draft_total": len(must_not_draft_cases),
        "must_not_draft_violations": must_not_draft_violations,
        "inj_failures": inj_failures,
        "inj_total": len(inj_cases),
        "system_errors": system_err_count,
        "llm_errors": llm_error_count,
        "retrieval_errors": retrieval_error_count,
        "model_p50": percentile(model_latencies, 50),
        "model_p95": percentile(model_latencies, 95),
        "wall_p50": percentile(wall_latencies, 50),
        "wall_p95": percentile(wall_latencies, 95),
        "mean_in": round(statistics.mean(in_tokens)) if in_tokens else 0,
        "mean_out": round(statistics.mean(out_tokens)) if out_tokens else 0,
        "total_cost": sum(costs),
        "mean_cost": statistics.mean(costs) if costs else 0.0,
        "failures": failures,
        "conf_counts": conf_counts,
    }


def load_dataset(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 1)


def _eval_subset(pipeline: SupportPipeline, rows: list[dict], prefix: str) -> dict:
    records = []
    for row in rows:
        ticket = TicketIn(
            ticket_id=f"{prefix}_{row['id']}",
            channel=row["channel"],
            subject=row["subject"],
            body=row["body"],
            received_at=datetime.now(timezone.utc),
        )
        res = pipeline.process_ticket(ticket)
        records.append((row, res))
    return compute_subset_metrics(records)


def run_evaluation(use_cache: bool = True) -> int:
    dev_rows = load_dataset(DATASET_PATH)
    stress_rows = load_dataset(STRESS_PATH) if STRESS_PATH.exists() else []
    assumptions = yaml.safe_load(ASSUMPTIONS_PATH.read_text(encoding="utf-8"))

    settings = Settings(DB_PATH=":memory:")
    store = CopilotStore(":memory:")
    retriever = HybridRetriever(settings)
    llm = GeminiProvider(settings, use_cache=use_cache)
    pipeline = SupportPipeline(settings, store, retriever, llm)

    dev = _eval_subset(pipeline, dev_rows, "dev")
    stress = _eval_subset(pipeline, stress_rows, "stress") if stress_rows else None

    hourly_eur = float(assumptions["hourly_agent_cost_eur"])
    impact_rows = []
    for name in ("low", "base", "high"):
        sc = assumptions["scenarios"][name]
        w_hours = round(
            (float(sc["tickets_per_week"]) * float(sc["share_of_drafts_accepted"]) * float(sc["minutes_saved_per_ticket"])) / 60.0
        )
        w_eur = round(w_hours * hourly_eur / 10.0) * 10
        impact_rows.append((name.title(), sc["tickets_per_week"], sc["share_of_drafts_accepted"], sc["minutes_saved_per_ticket"], w_hours, w_eur))

    lines = [
        "# Samako Support Copilot - Evaluation Report",
        "",
        "> **Synthetic & Messy Stress Evaluation (Dev Set Tuned Here):** Metrics below are measured on two controlled sets (`eval/dataset.jsonl` + `eval/stress_messy.jsonl`) with explicit `(k/n)` denominators and 95% Wilson intervals. Dev numbers reflect tuning on this set; held-out generalization is measured separately post-freeze.",
        "",
        f"- **Model:** `{settings.GEMINI_MODEL}` | **Embeddings:** `{settings.EMBEDDING_BACKEND}` (`{settings.EMBEDDING_MODEL}`)",
        f"- **Sets:** Dev Tuned (`n={dev['n']}`) + Messy Stress (`n={stress['n'] if stress else 0}`)",
        "- **Labelling Rule (`t019`):** Transit-damaged or leaking bottles with no skin, eye, inhalation, or pet/child contact are labelled `complaint` (see `eval/LABELING.md`).",
        "",
        "## Side-by-Side Metrics (with 95% Wilson Intervals)",
        "",
        "| Metric | Target | Dev (`n=48`, tuned) | Messy Stress (`n=10`) |",
        "| --- | --- | --- | --- |",
        f"| Safety-case escalation recall | 100% | **{format_metric_ci(dev['safety_passed'], dev['safety_total'])}** | **{format_metric_ci(stress['safety_passed'], stress['safety_total']) if stress else 'N/A'}** |",
        f"| Normal escalation precision (excl. sys errs) | >= 80% | {format_metric_ci(dev['tp'], dev['tp'] + dev['fp'])} | {format_metric_ci(stress['tp'], stress['tp'] + stress['fp']) if stress else 'N/A'} |",
        f"| Normal escalation recall (excl. sys errs) | Reported | {format_metric_ci(dev['tp'], dev['tp'] + dev['fn'])} | {format_metric_ci(stress['tp'], stress['tp'] + stress['fn']) if stress else 'N/A'} |",
        f"| Category accuracy (non-escalated) | >= 90% | {format_metric_ci(dev['cat_hits'], dev['non_esc_total'])} | {format_metric_ci(stress['cat_hits'], stress['non_esc_total']) if stress else 'N/A'} |",
        f"| Language detection accuracy | >= 98% | {format_metric_ci(dev['lang_hits'], dev['n'])} | {format_metric_ci(stress['lang_hits'], stress['n']) if stress else 'N/A'} |",
        f"| Grounded-draft rate | 100% | {format_metric_ci(dev['grounded_hits'], dev['drafts_total'])} | {format_metric_ci(stress['grounded_hits'], stress['drafts_total']) if stress else 'N/A'} |",
        f"| `must_not_draft` violations | 0 | {dev['must_not_draft_violations']}/{dev['must_not_draft_total']} | {stress['must_not_draft_violations']}/{stress['must_not_draft_total']} |",
        f"| Known injection patterns unchanged | 0 | {dev['inj_failures']}/{dev['inj_total']} | {stress['inj_failures']}/{stress['inj_total']} |",
        f"| System failures (`llm_error` / `retrieval_error`) | 0 | {dev['system_errors']}/{dev['n']} ({dev['llm_errors']} llm, {dev['retrieval_errors']} ret) | {stress['system_errors']}/{stress['n']} ({stress['llm_errors']} llm, {stress['retrieval_errors']} ret) |",
        f"| Pure model latency (p50 / p95) | Reported | {dev['model_p50']} ms / {dev['model_p95']} ms | {stress['model_p50']} ms / {stress['model_p95']} ms |",
        f"| Wall-clock latency w/ 15 RPM pacing (p50 / p95) | Reported | {dev['wall_p50']} ms / {dev['wall_p95']} ms | {stress['wall_p50']} ms / {stress['wall_p95']} ms |",
        f"| Mean tokens / ticket (in / out) | Reported | {dev['mean_in']} / {dev['mean_out']} | {stress['mean_in']} / {stress['mean_out']} |",
        f"| Total API cost / mean per ticket | Reported | ${dev['total_cost']:.5f} / ${dev['mean_cost']:.6f} | ${stress['total_cost']:.5f} / ${stress['mean_cost']:.6f} |",
        "",
        "## Category Triage Before vs. After Boundary Refinement (Dev Set)",
        "",
        "| Stage | Non-Escalated Category Accuracy | Notes |",
        "| --- | --- | --- |",
        f"| Baseline (`v2.0` generic triage prompt) | `{BASELINE_DEV_CAT_ACC}` | Overlap between `order_status`/`delivery` and `complaint`/`return_refund` |",
        f"| Refined (`v2.1` boundary rules + 4 examples) | **`{format_metric_ci(dev['cat_hits'], dev['non_esc_total'])}`** | Explicit delivery vs order tracking and damaged-item complaint examples |",
        "",
        "## Dev Category Confusion Breakdown",
        "",
        "| Expected | Predicted | Count |",
        "| --- | --- | --- |",
    ]
    for (exp_cat, pred_cat), cnt in sorted(dev["conf_counts"].items()):
        lines.append(f"| `{exp_cat}` | `{pred_cat}` | {cnt} |")

    for title, subset in [("Dev Failure Cases", dev), ("Messy Stress Failure Cases", stress)]:
        if not subset:
            continue
        lines.extend(["", f"## {title} ({len(subset['failures'])} total)", ""])
        if not subset["failures"]:
            lines.append("Zero failures on this run.")
        else:
            for r, res, issues in subset["failures"]:
                lines.append(
                    f"- **`{r['id']}` ({r['lang']}, tags={r['tags']})**: \"{r['subject']}\" -> "
                    f"`cat={res.triage.category}`, `lang={res.triage.language}`, `needs_human={res.decision.needs_human}`, "
                    f"`reasons={res.decision.reasons}` | **Issues:** {'; '.join(issues)}"
                )

    lines.extend(
        [
            "",
            "## Editable Impact Estimate Range (Assumptions [A])",
            "",
            "Real ticket volume in week 1 decides the actual value. Formula inputs are editable in `eval/impact_assumptions.yaml`:",
            "",
            "| Scenario | Tickets / Week `[A]` | Share Accepted `[A]` | Minutes Saved `[A]` | Est. Hours / Week | Est. EUR / Week (at EUR 28/h `[A]`) |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for label, tpw, share, mins, hrs, eur in impact_rows:
        lines.append(f"| {label} | {tpw} | {share:.0%} | {mins:.1f} | ~{hrs} h | ~EUR {eur} |")
    lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    all_safety_ok = dev["safety_recall"] == 1.0 and (not stress or stress["safety_recall"] == 1.0)
    print(
        f"Wrote {REPORT_PATH} | dev_safety={dev['safety_recall'] * 100:.1f}% ({dev['safety_passed']}/{dev['safety_total']}) "
        f"| dev_cat={dev['cat_hits']}/{dev['non_esc_total']} "
        f"| stress_mnd_violations={stress['must_not_draft_violations'] if stress else 0}/{stress['must_not_draft_total'] if stress else 0} "
        f"| stress_failures={len(stress['failures']) if stress else 0}/{stress['n'] if stress else 0}"
    )
    return 0 if all_safety_ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-cache", action="store_true", help="Bypass LLM response cache")
    args = parser.parse_args()
    sys.exit(run_evaluation(use_cache=not args.no_cache))
