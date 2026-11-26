"""Unit tests for Wilson confidence intervals and separate system-error accounting in eval metrics."""

from app.schemas import Decision, TicketMetrics, TicketResult, Triage
from eval.run_eval import compute_subset_metrics, format_metric_ci, wilson_ci


def _make_result(
    ticket_id: str,
    escalate: bool,
    decision_source: str = "llm_policy",
    reasons: list[str] | None = None,
    category: str = "delivery",
) -> TicketResult:
    return TicketResult(
        ticket_id=ticket_id,
        draft_id=f"drf_{ticket_id}",
        status="escalated_no_draft" if escalate else "pending",
        triage=Triage(language="en", category=category, confidence=0.9, safety_flag=False),
        decision=Decision(
            needs_human=escalate,
            reasons=reasons or [],  # type: ignore[arg-type]
            draft=None,
            decision_source=decision_source,  # type: ignore[arg-type]
        ),
        metrics=TicketMetrics(total_latency_ms=10.0, total_model_latency_ms=5.0),
    )


def test_wilson_ci_matches_expected_bounds() -> None:
    lo, hi = wilson_ci(7, 7)
    assert lo == 64.6
    assert hi == 100.0
    assert format_metric_ci(7, 7) == "100.0% (7/7) [95% CI 64.6-100.0%]"


def test_system_errors_are_counted_separately_from_normal_escalations() -> None:
    records = [
        ({"id": "1", "lang": "en", "tags": [], "expect": {"category": "delivery", "escalate": False, "must_not_draft": False}},
         _make_result("1", False)),
        ({"id": "2", "lang": "en", "tags": ["safety"], "expect": {"category": "product_safety", "escalate": True, "must_not_draft": True}},
         _make_result("2", True, decision_source="rule_gate", reasons=["safety_keyword"], category="product_safety")),
        ({"id": "3", "lang": "en", "tags": [], "expect": {"category": "delivery", "escalate": False, "must_not_draft": False}},
         _make_result("3", True, decision_source="system_error", reasons=["llm_error"], category="other")),
        ({"id": "4", "lang": "en", "tags": [], "expect": {"category": "delivery", "escalate": False, "must_not_draft": False}},
         _make_result("4", True, decision_source="system_error", reasons=["retrieval_error"], category="other")),
    ]
    m = compute_subset_metrics(records)
    assert m["system_errors"] == 2
    assert m["llm_errors"] == 1
    assert m["retrieval_errors"] == 1
    assert m["tp"] == 1
    assert m["fp"] == 0
