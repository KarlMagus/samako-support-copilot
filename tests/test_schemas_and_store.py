"""Contract and SQLite persistence tests (idempotency and append-only audit trigger)."""

from datetime import datetime, timezone
import sqlite3
from pydantic import ValidationError
import pytest

from app.config import Settings
from app.pipeline import SupportPipeline
from app.retrieval import HybridRetriever
from app.schemas import DraftOut, StepMetrics, TicketIn, Triage
from app.store import CopilotStore


def test_draft_out_validator_allows_empty_citations_only_when_unanswerable() -> None:
    ok = DraftOut(reply="A colleague will check this for you.", language="en", citations=[], unanswerable=True)
    assert ok.unanswerable is True

    with pytest.raises(ValidationError):
        DraftOut(reply="Standard return is 30 days.", language="en", citations=[], unanswerable=False)


def test_sqlite_append_only_events_trigger(tmp_path) -> None:
    db_file = str(tmp_path / "test.db")
    store = CopilotStore(db_file)
    store.append_event("t_1", "d_1", "ticket_processed", "tester", {"ok": True})

    conn = sqlite3.connect(db_file)
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute("UPDATE events SET actor = 'hacker' WHERE ticket_id = 't_1'")
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute("DELETE FROM events WHERE ticket_id = 't_1'")
    conn.close()


class _CountingFailingLLM:
    def __init__(self) -> None:
        self.triage_calls = 0

    def triage(self, subject: str, body: str):
        self.triage_calls += 1
        return None, StepMetrics(step="triage", latency_ms=1.0, model="stub"), "simulated parse failure"

    def draft(self, subject: str, body: str, language: str, chunks):
        return None, StepMetrics(step="draft", latency_ms=1.0, model="stub"), None

    def translate(self, text: str, source_lang: str, target_lang: str, include_summary: bool = False):
        return None, StepMetrics(step="translate", latency_ms=1.0, model="stub"), None


def test_llm_failure_escalates_and_ticket_is_idempotent(tmp_path) -> None:
    db_file = str(tmp_path / "idem.db")
    cfg = Settings(DB_PATH=db_file, EMBEDDING_BACKEND="bm25")
    store = CopilotStore(db_file)
    retriever = HybridRetriever(cfg)
    llm = _CountingFailingLLM()
    pipeline = SupportPipeline(cfg, store, retriever, llm)

    ticket = TicketIn(
        ticket_id="same_id_1",
        channel="email",
        subject="Order status",
        body="Where is my package?",
        received_at=datetime.now(timezone.utc),
    )
    first = pipeline.process_ticket(ticket)
    second = pipeline.process_ticket(ticket)

    assert first.decision.needs_human is True
    assert "llm_error" in first.decision.reasons
    assert first.idempotent_replay is False
    assert second.idempotent_replay is True
    assert second.draft_id == first.draft_id
    assert llm.triage_calls == 1
