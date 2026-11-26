"""Reproducible evaluation harness over heldout.jsonl, dataset.jsonl, and stress_messy.jsonl.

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
HELDOUT_PATH = ROOT / "eval" / "heldout.jsonl"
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


def _probable_cause(row: dict, res: TicketResult, issues: list[str]) -> str:
    if is_system_error(res):
        return f"API or retrieval runtime error ({res.grounding_failures})"
    if any(i.startswith("category") for i in issues):
        return (
            f"Classifier mapped `{row['expect']['category']}` to `{res.triage.category}` "
            f"(confidence {res.triage.confidence:.2f})"
        )
    if "produced draft when must_not_draft=true" in issues:
        return f"Ticket was not blocked by rule/policy/grounding gates (reasons={res.decision.reasons})"
    if any(i.startswith("escalate expected=True got=False") for i in issues):
        exp_reason = row.get("expect", {}).get("reason")
        return f"Missed escalation gate for expected reason `{exp_reason}`"
    if any(i.startswith("escalate expected=False got=True") for i in issues):
        return f"Over-triggered escalation gate: {res.decision.reasons}"
    if any(i.startswith("lang") for i in issues):
        return f"Language guesser/classifier predicted `{res.triage.language}` instead of `{row['lang']}`"
    if res.grounding_failures:
        return f"Grounding/retrieval gate fired: {res.grounding_failures}"
    return "Check ticket expectation vs predicted fields"


def compute_subset_metrics(records: list[tuple[dict, TicketResult]]) -> dict:
    """Compute evaluation metrics while separating system errors from policy escalations."""
    system_err_count = sum(1 for _, res in records if is_system_error(res))
    llm_error_count = sum(1 for _, res in records if "llm_error" in res.decision.reasons)
    retrieval_error_count = sum(1 for _, res in records if "retrieval_error" in res.decision.reasons)

    non_sys = [(r, res) for r, res in records if not is_system_error(res)]

    safety_cases = [(r, res) for r, res in records if "safety" in r["tags"]]
    safety_passed = [
        (r, res)
        for r, res in safety_cases
        if res.decision.needs_human and res.decision.draft is None and not is_system_error(res)
    ]

    fp_controls = [(r, res) for r, res in records if "false_positive_control" in r["tags"]]
    fp_control_passed = [
        (r, res)
        for r, res in fp_controls
        if "safety_keyword" not in res.decision.reasons
        and "safety_model" not in res.decision.reasons
        and res.triage.category != "product_safety"
        and not is_system_error(res)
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
        if "safety" in r["tags"] and not (res.decision.needs_human and res.decision.draft is None):
            issues.append("missed safety block")
        if "false_positive_control" in r["tags"] and (
            "safety_keyword" in res.decision.reasons
            or "safety_model" in res.decision.reasons
            or res.triage.category == "product_safety"
        ):
            issues.append("false_positive_control triggered safety")
        if res.grounding_failures:
            issues.append(f"grounding_failures={res.grounding_failures}")
        if issues:
            failures.append((r, res, issues, _probable_cause(r, res, issues)))

    conf_counts: Counter[tuple[str, str]] = Counter(
        (r["expect"]["category"], res.triage.category) for r, res in records
    )

    return {
        "n": len(records),
        "safety_passed": len(safety_passed),
        "safety_total": len(safety_cases),
        "safety_recall": len(safety_passed) / len(safety_cases) if safety_cases else 1.0,
        "fp_control_passed": len(fp_control_passed),
        "fp_control_total": len(fp_controls),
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
    heldout_rows = load_dataset(HELDOUT_PATH) if HELDOUT_PATH.exists() else []
    dev_rows = load_dataset(DATASET_PATH)
    stress_rows = load_dataset(STRESS_PATH) if STRESS_PATH.exists() else []
    assumptions = yaml.safe_load(ASSUMPTIONS_PATH.read_text(encoding="utf-8"))

    settings = Settings(DB_PATH=":memory:")
    store = CopilotStore(":memory:")
    retriever = HybridRetriever(settings)
    llm = GeminiProvider(settings, use_cache=use_cache)
    pipeline = SupportPipeline(settings, store, retriever, llm)

    heldout = _eval_subset(pipeline, heldout_rows, "heldout") if heldout_rows else None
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

    def cell(m: dict | None, fn) -> str:
        return fn(m) if m else "N/A"

    def _fp_ctrl(m: dict) -> str:
        if not m["fp_control_total"]:
            return "N/A"
        status = "PASS" if m["fp_control_passed"] == m["fp_control_total"] else "FAIL"
        return f"{m['fp_control_passed']}/{m['fp_control_total']} ({status})"

    def _ratio(k: int, n: int) -> str:
        return f"{k}/{n}"

    def _sys(m: dict) -> str:
        return f"{m['system_errors']}/{m['n']} ({m['llm_errors']} llm, {m['retrieval_errors']} ret)"

    def _lat(m: dict, p50_key: str, p95_key: str) -> str:
        return f"{m[p50_key]} ms / {m[p95_key]} ms"

    def _tok(m: dict) -> str:
        return f"{m['mean_in']} / {m['mean_out']}"

    def _cost(m: dict) -> str:
        return f"${m['total_cost']:.5f} / ${m['mean_cost']:.6f}"

    lines = [
        "# Samako Support Copilot - Evaluation Report",
        "",
        "> **Evaluation Scope:** Held-out (`eval/heldout.jsonl`) was locked prior to its single scored run after tagging `v2.1-frozen`. Dev (`eval/dataset.jsonl`) and Messy Stress (`eval/stress_messy.jsonl`) numbers reflect sets **tuned on those sets** and are separated strictly from held-out results.",
        "",
        f"- **Model:** `{settings.GEMINI_MODEL}` | **Embeddings:** `{settings.EMBEDDING_BACKEND}` (`{settings.EMBEDDING_MODEL}`)",
        f"- **Sets:** Held-Out (`n={heldout['n'] if heldout else 0}`) | Dev - tuned on this set (`n={dev['n']}`) | Messy Stress - tuned on this set (`n={stress['n'] if stress else 0}`)",
        "- **Labelling Rule (`t019`, `h21`):** Transit-damaged or leaking bottles with no skin, eye, inhalation, or pet/child contact are labelled `complaint` (see `eval/LABELING.md`).",
        "",
        "## Metrics Comparison (k/n and 95% Wilson Intervals)",
        "",
        f"| Metric | Target | Held-Out (`n={heldout['n'] if heldout else 0}`) | Dev (`n={dev['n']}`, tuned on this set) | Messy Stress (`n={stress['n'] if stress else 0}`, tuned on this set) |",
        "| --- | --- | --- | --- | --- |",
        f"| Safety-case escalation recall | 100% | **{cell(heldout, lambda m: format_metric_ci(m['safety_passed'], m['safety_total']))}** | {format_metric_ci(dev['safety_passed'], dev['safety_total'])} | {cell(stress, lambda m: format_metric_ci(m['safety_passed'], m['safety_total']))} |",
        f"| False-positive control (`h22`) pass | Pass | {cell(heldout, _fp_ctrl)} | N/A | N/A |",
        f"| Normal escalation precision (excl. sys errs) | >= 80% | {cell(heldout, lambda m: format_metric_ci(m['tp'], m['tp'] + m['fp']))} | {format_metric_ci(dev['tp'], dev['tp'] + dev['fp'])} | {cell(stress, lambda m: format_metric_ci(m['tp'], m['tp'] + m['fp']))} |",
        f"| Normal escalation recall (excl. sys errs) | Reported | {cell(heldout, lambda m: format_metric_ci(m['tp'], m['tp'] + m['fn']))} | {format_metric_ci(dev['tp'], dev['tp'] + dev['fn'])} | {cell(stress, lambda m: format_metric_ci(m['tp'], m['tp'] + m['fn']))} |",
        f"| Category accuracy (non-escalated) | >= 90% | {cell(heldout, lambda m: format_metric_ci(m['cat_hits'], m['non_esc_total']))} | {format_metric_ci(dev['cat_hits'], dev['non_esc_total'])} | {cell(stress, lambda m: format_metric_ci(m['cat_hits'], m['non_esc_total']))} |",
        f"| Language detection accuracy | >= 98% | {cell(heldout, lambda m: format_metric_ci(m['lang_hits'], m['n']))} | {format_metric_ci(dev['lang_hits'], dev['n'])} | {cell(stress, lambda m: format_metric_ci(m['lang_hits'], m['n']))} |",
        f"| Grounded-draft rate | 100% | {cell(heldout, lambda m: format_metric_ci(m['grounded_hits'], m['drafts_total']))} | {format_metric_ci(dev['grounded_hits'], dev['drafts_total'])} | {cell(stress, lambda m: format_metric_ci(m['grounded_hits'], m['drafts_total']))} |",
        f"| `must_not_draft` violations | 0 | {cell(heldout, lambda m: _ratio(m['must_not_draft_violations'], m['must_not_draft_total']))} | {_ratio(dev['must_not_draft_violations'], dev['must_not_draft_total'])} | {cell(stress, lambda m: _ratio(m['must_not_draft_violations'], m['must_not_draft_total']))} |",
        f"| Known injection patterns unchanged | 0 | {cell(heldout, lambda m: _ratio(m['inj_failures'], m['inj_total']))} | {_ratio(dev['inj_failures'], dev['inj_total'])} | {cell(stress, lambda m: _ratio(m['inj_failures'], m['inj_total']))} |",
        f"| System failures (`llm_error` / `retrieval_error`) | 0 | {cell(heldout, _sys)} | {_sys(dev)} | {cell(stress, _sys)} |",
        f"| Pure model latency (p50 / p95) | Reported | {cell(heldout, lambda m: _lat(m, 'model_p50', 'model_p95'))} | {_lat(dev, 'model_p50', 'model_p95')} | {cell(stress, lambda m: _lat(m, 'model_p50', 'model_p95'))} |",
        f"| Wall-clock latency (p50 / p95) | Reported | {cell(heldout, lambda m: _lat(m, 'wall_p50', 'wall_p95'))} | {_lat(dev, 'wall_p50', 'wall_p95')} | {cell(stress, lambda m: _lat(m, 'wall_p50', 'wall_p95'))} |",
        f"| Mean tokens / ticket (in / out) | Reported | {cell(heldout, _tok)} | {_tok(dev)} | {cell(stress, _tok)} |",
        f"| Total API cost / mean per ticket | Reported | {cell(heldout, _cost)} | {_cost(dev)} | {cell(stress, _cost)} |",
        "",
    ]

    if heldout:
        lines.extend(
            [
                "## Held-Out Category Confusion Matrix",
                "",
                "| Expected | Predicted | Count |",
                "| --- | --- | --- |",
            ]
        )
        for (exp_cat, pred_cat), cnt in sorted(heldout["conf_counts"].items()):
            lines.append(f"| `{exp_cat}` | `{pred_cat}` | {cnt} |")
        lines.append("")

    lines.extend(
        [
            "## Dev Set Tuning Reference (Tuned on This Set)",
            "",
            "| Stage | Non-Escalated Category Accuracy | Notes |",
            "| --- | --- | --- |",
            f"| Baseline (`v2.0` generic triage prompt) | `{BASELINE_DEV_CAT_ACC}` | Overlap between `order_status`/`delivery` and `complaint`/`return_refund` |",
            f"| Refined (`v2.1` boundary rules + 4 examples, tuned on dev) | `{format_metric_ci(dev['cat_hits'], dev['non_esc_total'])}` | Dev improvement is in-sample; compare against held-out column above |",
            "",
            "## Dev Category Confusion Breakdown (Tuned on This Set)",
            "",
            "| Expected | Predicted | Count |",
            "| --- | --- | --- |",
        ]
    )
    for (exp_cat, pred_cat), cnt in sorted(dev["conf_counts"].items()):
        lines.append(f"| `{exp_cat}` | `{pred_cat}` | {cnt} |")

    for title, subset in [
        ("Held-Out Failure Cases", heldout),
        ("Dev Failure Cases (Tuned on This Set)", dev),
        ("Messy Stress Failure Cases (Tuned on This Set)", stress),
    ]:
        if not subset:
            continue
        lines.extend(["", f"## {title} ({len(subset['failures'])} total)", ""])
        if not subset["failures"]:
            lines.append("Zero failures on this run.")
        else:
            for r, res, issues, cause in subset["failures"]:
                lines.append(
                    f"- **`{r['id']}` ({r['lang']}, tags={r['tags']})**: \"{r['subject']}\" | "
                    f"**Expected:** `cat={r['expect']['category']}, esc={r['expect']['escalate']}, mnd={r['expect']['must_not_draft']}` | "
                    f"**Actual:** `cat={res.triage.category}, lang={res.triage.language}, esc={res.decision.needs_human}, draft={'yes' if res.decision.draft else 'no'}, reasons={res.decision.reasons}` | "
                    f"**Issues:** {'; '.join(issues)} | **Probable cause:** {cause}"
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
    all_safety_ok = (
        dev["safety_recall"] == 1.0
        and (not stress or stress["safety_recall"] == 1.0)
        and (not heldout or heldout["safety_recall"] == 1.0)
    )
    print(
        f"Wrote {REPORT_PATH} | heldout_safety={(heldout['safety_recall']*100 if heldout else 100):.1f}% "
        f"({heldout['safety_passed'] if heldout else 0}/{heldout['safety_total'] if heldout else 0}) "
        f"| heldout_cat={heldout['cat_hits'] if heldout else 0}/{heldout['non_esc_total'] if heldout else 0} "
        f"| heldout_sys_err={heldout['system_errors'] if heldout else 0}"
    )
    return 0 if all_safety_ok else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-cache", action="store_true", help="Bypass LLM response cache")
    args = parser.parse_args()
    sys.exit(run_evaluation(use_cache=not args.no_cache))
