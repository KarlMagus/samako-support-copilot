"""End-to-end deterministic + LLM ticket processing pipeline (Steps 1-8)."""

import re
import time

from langdetect import detect_langs

from app.config import Settings
from app.grounding import verify_grounding
from app.llm import LLMProvider
from app.retrieval import HybridRetriever
from app.safety import (
    check_prompt_injection,
    check_safety_keywords,
    evaluate_policy,
    fold_for_matching,
    normalize_text,
    redact_pii,
)
from app.schemas import (
    Decision,
    DecisionReason,
    LanguageCode,
    RetrievedChunk,
    StepMetrics,
    TicketIn,
    TicketMetrics,
    TicketResult,
    Triage,
)
from app.store import CopilotStore


_LANG_HINTS: dict[str, set[str]] = {
    "nl": {"ik", "mijn", "het", "een", "met", "voor", "kan", "niet", "bestelling", "samen", "oog", "huid"},
    "de": {"ich", "mein", "das", "ein", "mit", "fur", "kann", "nicht", "bestellung", "zusammen", "auge", "haut"},
    "en": {"i", "my", "the", "a", "with", "for", "can", "not", "order", "together", "eye", "skin"},
}


def _quick_lang_guess(subject: str, body: str) -> LanguageCode:
    text = f"{subject} {body}".strip()
    tokens = set(re.findall(r"[a-z]+", fold_for_matching(text)))
    scores = {lang: len(tokens.intersection(words)) for lang, words in _LANG_HINTS.items()}
    best = max(scores, key=lambda k: scores[k])
    if scores[best] >= 2:
        return best  # type: ignore[return-value]
    try:
        langs = detect_langs(text)
        if langs and langs[0].lang in {"nl", "de", "en"} and langs[0].prob >= 0.65:
            return langs[0].lang  # type: ignore[return-value]
    except Exception:
        pass
    return "en"


def _aggregate_metrics(t_start: float, steps: list[StepMetrics]) -> TicketMetrics:
    total_ms = round((time.perf_counter() - t_start) * 1000, 2)
    model_ms = round(sum(s.latency_ms for s in steps if s.model is not None), 2)
    return TicketMetrics(
        total_latency_ms=total_ms,
        total_model_latency_ms=model_ms,
        total_input_tokens=sum(s.input_tokens for s in steps),
        total_output_tokens=sum(s.output_tokens for s in steps),
        total_cost_usd=round(sum(s.cost_usd for s in steps), 6),
        steps=steps,
    )


class SupportPipeline:
    """Orchestrates normalization, safety, triage, retrieval, drafting, grounding, and persistence."""

    def __init__(
        self,
        settings: Settings,
        store: CopilotStore,
        retriever: HybridRetriever,
        llm: LLMProvider,
    ) -> None:
        self.settings = settings
        self.store = store
        self.retriever = retriever
        self.llm = llm

    def process_ticket(self, ticket: TicketIn) -> TicketResult:
        """Process a ticket idempotently through Steps 1-8."""
        existing = self.store.get_ticket_result(ticket.ticket_id)
        if existing is not None:
            return existing

        t_start = time.perf_counter()
        steps: list[StepMetrics] = []

        # Step 1: Normalize and redact
        t0 = time.perf_counter()
        subject = normalize_text(ticket.subject, max_len=300)
        body = normalize_text(ticket.body, max_len=6000)
        redacted_body = redact_pii(body)
        steps.append(
            StepMetrics(
                step="normalize_redact",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        )

        # Step 2: Deterministic safety + known prompt-injection pattern pre-filter (<5 ms, zero LLM calls)
        t0 = time.perf_counter()
        safety_hits = check_safety_keywords(subject, body)
        injection_hit = check_prompt_injection(subject, body)
        steps.append(
            StepMetrics(
                step="rule_prefilter",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        )

        if safety_hits or injection_hit:
            reasons: list[DecisionReason] = []
            if safety_hits:
                reasons.append("safety_keyword")
            if injection_hit:
                reasons.append("injection_suspected")
            category = "product_safety" if safety_hits else "other"
            summary_en = (
                "Rule gate: escalated product-safety inquiry (human review required)."
                if safety_hits
                else "Rule gate: matched known prompt-injection pattern before LLM triage."
            )
            triage = Triage(
                language=_quick_lang_guess(subject, body),
                category=category,
                confidence=1.0,
                safety_flag=bool(safety_hits),
                amount_eur=None,
                summary_en=summary_en,
            )
            result = TicketResult(
                ticket_id=ticket.ticket_id,
                draft_id=self.store.new_draft_id(),
                status="escalated_no_draft",
                triage=triage,
                decision=Decision(
                    needs_human=True,
                    reasons=reasons,
                    draft=None,
                    decision_source="rule_gate",
                ),
                retrieved_chunks=[],
                grounding_failures=[],
                metrics=_aggregate_metrics(t_start, steps),
            )
            self.store.save_ticket_and_draft(ticket, redacted_body, result)
            return result

        # Step 3: Triage LLM call
        triage, triage_metrics, triage_err = self.llm.triage(subject, body)
        steps.append(triage_metrics)

        if triage is None:
            fallback_triage = Triage(
                language=_quick_lang_guess(subject, body),
                category="other",
                confidence=0.0,
                safety_flag=False,
                amount_eur=None,
                summary_en="System error during triage classification.",
            )
            result = TicketResult(
                ticket_id=ticket.ticket_id,
                draft_id=self.store.new_draft_id(),
                status="escalated_no_draft",
                triage=fallback_triage,
                decision=Decision(
                    needs_human=True,
                    reasons=["llm_error"],
                    draft=None,
                    decision_source="system_error",
                ),
                retrieved_chunks=[],
                grounding_failures=[triage_err or "triage_failed"],
                metrics=_aggregate_metrics(t_start, steps),
            )
            self.store.save_ticket_and_draft(ticket, redacted_body, result)
            return result

        # Step 4: Deterministic escalation policy
        needs_human, reasons, allow_draft = evaluate_policy(
            subject=subject,
            body=body,
            triage=triage,
            safety_hits=safety_hits,
            settings=self.settings,
        )

        if not allow_draft:
            result = TicketResult(
                ticket_id=ticket.ticket_id,
                draft_id=self.store.new_draft_id(),
                status="escalated_no_draft",
                triage=triage,
                decision=Decision(
                    needs_human=True,
                    reasons=reasons,
                    draft=None,
                    decision_source="llm_policy",
                ),
                retrieved_chunks=[],
                grounding_failures=[],
                metrics=_aggregate_metrics(t_start, steps),
            )
            self.store.save_ticket_and_draft(ticket, redacted_body, result)
            return result

        # Step 5: Hybrid retrieval
        t0 = time.perf_counter()
        retrieved: list[RetrievedChunk] = []
        try:
            retrieved, has_signal = self.retriever.retrieve(
                query=f"{subject}\n{body}",
                language=triage.language,
            )
        except Exception as exc:
            steps.append(
                StepMetrics(
                    step="retrieval",
                    latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                )
            )
            reasons.append("retrieval_error")
            result = TicketResult(
                ticket_id=ticket.ticket_id,
                draft_id=self.store.new_draft_id(),
                status="escalated_no_draft",
                triage=triage,
                decision=Decision(
                    needs_human=True,
                    reasons=reasons,
                    draft=None,
                    decision_source="system_error",
                ),
                retrieved_chunks=[],
                grounding_failures=[f"retrieval_exception:{exc}"],
                metrics=_aggregate_metrics(t_start, steps),
            )
            self.store.save_ticket_and_draft(ticket, redacted_body, result)
            return result

        steps.append(
            StepMetrics(
                step="retrieval",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        )

        if not has_signal:
            if "not_grounded" not in reasons:
                reasons.append("not_grounded")
            result = TicketResult(
                ticket_id=ticket.ticket_id,
                draft_id=self.store.new_draft_id(),
                status="escalated_no_draft",
                triage=triage,
                decision=Decision(
                    needs_human=True,
                    reasons=reasons,
                    draft=None,
                    decision_source="llm_policy",
                ),
                retrieved_chunks=retrieved,
                grounding_failures=["weak_retrieval_score"],
                metrics=_aggregate_metrics(t_start, steps),
            )
            self.store.save_ticket_and_draft(ticket, redacted_body, result)
            return result

        # Step 6: Draft LLM call
        draft_out, draft_metrics, draft_err = self.llm.draft(
            subject=subject,
            body=body,
            language=triage.language,
            chunks=retrieved,
        )
        steps.append(draft_metrics)

        if draft_out is None:
            reasons.append("llm_error")
            result = TicketResult(
                ticket_id=ticket.ticket_id,
                draft_id=self.store.new_draft_id(),
                status="escalated_no_draft",
                triage=triage,
                decision=Decision(
                    needs_human=True,
                    reasons=reasons,
                    draft=None,
                    decision_source="system_error",
                ),
                retrieved_chunks=retrieved,
                grounding_failures=[draft_err or "draft_failed"],
                metrics=_aggregate_metrics(t_start, steps),
            )
            self.store.save_ticket_and_draft(ticket, redacted_body, result)
            return result

        if draft_out.unanswerable:
            if "not_grounded" not in reasons:
                reasons.append("not_grounded")
            result = TicketResult(
                ticket_id=ticket.ticket_id,
                draft_id=self.store.new_draft_id(),
                status="escalated_no_draft",
                triage=triage,
                decision=Decision(
                    needs_human=True,
                    reasons=reasons,
                    draft=None,
                    decision_source="llm_policy",
                ),
                retrieved_chunks=retrieved,
                grounding_failures=["model_marked_unanswerable"],
                metrics=_aggregate_metrics(t_start, steps),
            )
            self.store.save_ticket_and_draft(ticket, redacted_body, result)
            return result

        # Step 7: Deterministic 5-point grounding checker
        t0 = time.perf_counter()
        grounded, grounding_failures = verify_grounding(
            reply=draft_out.reply,
            citations=draft_out.citations,
            retrieved_chunks=retrieved,
            ticket_text=f"{subject}\n{body}",
            expected_lang=triage.language,
            unanswerable=draft_out.unanswerable,
        )
        steps.append(
            StepMetrics(
                step="grounding_check",
                latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            )
        )

        final_reasons: list[DecisionReason] = list(reasons)
        if not grounded:
            needs_human = True
            if "not_grounded" not in final_reasons:
                final_reasons.append("not_grounded")

        result = TicketResult(
            ticket_id=ticket.ticket_id,
            draft_id=self.store.new_draft_id(),
            status="pending",
            triage=triage,
            decision=Decision(
                needs_human=needs_human,
                reasons=final_reasons,
                draft=draft_out,
                decision_source="llm_policy",
            ),
            retrieved_chunks=retrieved,
            grounding_failures=grounding_failures,
            metrics=_aggregate_metrics(t_start, steps),
        )

        # Step 8: Persist ticket, draft, and append-only audit event
        self.store.save_ticket_and_draft(ticket, redacted_body, result)
        return result
