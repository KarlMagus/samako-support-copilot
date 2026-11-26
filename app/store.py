"""SQLite persistence with ticket_id idempotency, translation cache, and append-only audit triggers."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any
import uuid

from app.schemas import (
    AuditEvent,
    Citation,
    DraftRecord,
    RetrievedChunk,
    TicketIn,
    TicketMetrics,
    TicketResult,
    TranslationRecord,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_payload(payload: Any) -> str:
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class CopilotStore:
    """SQLite-backed storage for tickets, drafts, translations, and append-only audit events."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._mem_conn: sqlite3.Connection | None = None
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._mem_conn.row_factory = sqlite3.Row
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._mem_conn is not None:
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    ticket_id TEXT PRIMARY KEY,
                    channel TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    redacted_body TEXT NOT NULL,
                    received_at TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS drafts (
                    draft_id TEXT PRIMARY KEY,
                    ticket_id TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL,
                    language TEXT NOT NULL,
                    category TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    decision_source TEXT NOT NULL DEFAULT 'llm_policy',
                    needs_human INTEGER NOT NULL,
                    reasons_json TEXT NOT NULL,
                    summary_en TEXT NOT NULL DEFAULT '',
                    original_reply TEXT,
                    edited_reply TEXT,
                    gloss_en TEXT NOT NULL DEFAULT '',
                    citations_json TEXT NOT NULL,
                    retrieved_chunks_json TEXT NOT NULL,
                    grounding_failures_json TEXT NOT NULL,
                    outbound_payload_json TEXT,
                    reject_reason TEXT,
                    metrics_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (ticket_id) REFERENCES tickets(ticket_id)
                );

                CREATE TABLE IF NOT EXISTS translations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT NOT NULL,
                    field TEXT NOT NULL,
                    source_lang TEXT NOT NULL,
                    target_lang TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    text TEXT NOT NULL,
                    summary TEXT,
                    numbers_match INTEGER NOT NULL,
                    mismatched_tokens_json TEXT NOT NULL,
                    model TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(ticket_id, field, target_lang, content_hash)
                );

                CREATE TABLE IF NOT EXISTS events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT NOT NULL,
                    draft_id TEXT,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    payload_hash TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TRIGGER IF NOT EXISTS prevent_events_update
                BEFORE UPDATE ON events
                BEGIN
                    SELECT RAISE(ABORT, 'events table is append-only');
                END;

                CREATE TRIGGER IF NOT EXISTS prevent_events_delete
                BEFORE DELETE ON events
                BEGIN
                    SELECT RAISE(ABORT, 'events table is append-only');
                END;
                """
            )
            # Safe additive migrations for pre-existing local SQLite databases
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(drafts)").fetchall()}
            if "decision_source" not in cols:
                conn.execute("ALTER TABLE drafts ADD COLUMN decision_source TEXT NOT NULL DEFAULT 'llm_policy'")
            if "summary_en" not in cols:
                conn.execute("ALTER TABLE drafts ADD COLUMN summary_en TEXT NOT NULL DEFAULT ''")
            if "gloss_en" not in cols:
                conn.execute("ALTER TABLE drafts ADD COLUMN gloss_en TEXT NOT NULL DEFAULT ''")

    def get_ticket_result(self, ticket_id: str) -> TicketResult | None:
        """Return stored TicketResult for an existing ticket_id (idempotency)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT result_json FROM tickets WHERE ticket_id = ?",
                (ticket_id,),
            ).fetchone()
        if not row:
            return None
        result = TicketResult.model_validate_json(row["result_json"])
        result.idempotent_replay = True
        return result

    def save_ticket_and_draft(
        self,
        ticket: TicketIn,
        redacted_body: str,
        result: TicketResult,
        actor: str = "pipeline",
    ) -> None:
        """Persist a newly processed ticket, its draft/escalation record, and audit event."""
        now = _utc_now()
        draft_reply = result.decision.draft.reply if result.decision.draft else None
        gloss_en = result.decision.draft.gloss_en if result.decision.draft else ""
        citations = (
            [c.model_dump() for c in result.decision.draft.citations]
            if result.decision.draft
            else []
        )
        retrieved = [c.model_dump() for c in result.retrieved_chunks]

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tickets (
                    ticket_id, channel, subject, body, redacted_body, received_at, result_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket.ticket_id,
                    ticket.channel,
                    ticket.subject,
                    ticket.body,
                    redacted_body,
                    ticket.received_at.isoformat(),
                    result.model_dump_json(),
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO drafts (
                    draft_id, ticket_id, status, language, category, confidence,
                    decision_source, needs_human, reasons_json, summary_en,
                    original_reply, edited_reply, gloss_en,
                    citations_json, retrieved_chunks_json, grounding_failures_json,
                    outbound_payload_json, reject_reason, metrics_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    result.draft_id,
                    ticket.ticket_id,
                    result.status,
                    result.triage.language,
                    result.triage.category,
                    result.triage.confidence,
                    result.decision.decision_source,
                    1 if result.decision.needs_human else 0,
                    json.dumps(result.decision.reasons),
                    result.triage.summary_en,
                    draft_reply,
                    None,
                    gloss_en,
                    json.dumps(citations),
                    json.dumps(retrieved),
                    json.dumps(result.grounding_failures),
                    None,
                    None,
                    result.metrics.model_dump_json(),
                    now,
                ),
            )
            self._append_event_conn(
                conn=conn,
                ticket_id=ticket.ticket_id,
                draft_id=result.draft_id,
                event_type="ticket_processed",
                actor=actor,
                detail={
                    "status": result.status,
                    "decision_source": result.decision.decision_source,
                    "needs_human": result.decision.needs_human,
                    "reasons": result.decision.reasons,
                    "category": result.triage.category,
                    "language": result.triage.language,
                },
            )

    def _append_event_conn(
        self,
        conn: sqlite3.Connection,
        ticket_id: str,
        draft_id: str | None,
        event_type: str,
        actor: str,
        detail: dict[str, Any],
    ) -> None:
        conn.execute(
            """
            INSERT INTO events (ticket_id, draft_id, event_type, actor, payload_hash, detail_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                draft_id,
                event_type,
                actor,
                _hash_payload(detail),
                json.dumps(detail, ensure_ascii=False),
                _utc_now(),
            ),
        )

    def append_event(
        self,
        ticket_id: str,
        draft_id: str | None,
        event_type: str,
        actor: str,
        detail: dict[str, Any],
    ) -> None:
        """Append an immutable audit event."""
        with self._connect() as conn:
            self._append_event_conn(conn, ticket_id, draft_id, event_type, actor, detail)

    def get_translation(
        self,
        ticket_id: str,
        field: str,
        target_lang: str,
        content_hash: str,
    ) -> TranslationRecord | None:
        """Return cached translation matching exact content_hash and target_lang."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM translations
                WHERE ticket_id = ? AND field = ? AND target_lang = ? AND content_hash = ?
                """,
                (ticket_id, field, target_lang, content_hash),
            ).fetchone()
        if not row:
            return None
        return TranslationRecord(
            ticket_id=row["ticket_id"],
            field=row["field"],
            source_lang=row["source_lang"],
            target_lang=row["target_lang"],
            text=row["text"],
            summary=row["summary"],
            numbers_match=bool(row["numbers_match"]),
            mismatched_tokens=json.loads(row["mismatched_tokens_json"]),
            model=row["model"],
            created_at=row["created_at"],
        )

    def save_translation(self, record: TranslationRecord, content_hash: str) -> None:
        """Upsert a display-only translation keyed by (ticket_id, field, target_lang, content_hash)."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO translations (
                    ticket_id, field, source_lang, target_lang, content_hash,
                    text, summary, numbers_match, mismatched_tokens_json, model, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.ticket_id,
                    record.field,
                    record.source_lang,
                    record.target_lang,
                    content_hash,
                    record.text,
                    record.summary,
                    1 if record.numbers_match else 0,
                    json.dumps(record.mismatched_tokens),
                    record.model,
                    record.created_at,
                ),
            )

    def reset_demo_data(self, actor: str = "demo_reset") -> None:
        """Clear operational tickets/drafts/translations while keeping events append-only."""
        with self._connect() as conn:
            conn.execute("DELETE FROM drafts")
            conn.execute("DELETE FROM tickets")
            conn.execute("DELETE FROM translations")
            self._append_event_conn(
                conn=conn,
                ticket_id="__demo__",
                draft_id=None,
                event_type="demo_reset",
                actor=actor,
                detail={"cleared": True},
            )

    def _row_to_draft_record(self, row: sqlite3.Row) -> DraftRecord:
        return DraftRecord(
            draft_id=row["draft_id"],
            ticket_id=row["ticket_id"],
            channel=row["channel"],
            subject=row["subject"],
            body=row["body"],
            received_at=row["received_at"],
            status=row["status"],
            language=row["language"],
            category=row["category"],
            confidence=row["confidence"],
            decision_source=row["decision_source"],
            needs_human=bool(row["needs_human"]),
            reasons=json.loads(row["reasons_json"]),
            summary_en=row["summary_en"],
            original_reply=row["original_reply"],
            edited_reply=row["edited_reply"],
            gloss_en=row["gloss_en"],
            citations=[Citation(**c) for c in json.loads(row["citations_json"])],
            retrieved_chunks=[RetrievedChunk(**c) for c in json.loads(row["retrieved_chunks_json"])],
            grounding_failures=json.loads(row["grounding_failures_json"]),
            outbound_payload=(
                json.loads(row["outbound_payload_json"])
                if row["outbound_payload_json"]
                else None
            ),
            reject_reason=row["reject_reason"],
            metrics=TicketMetrics.model_validate_json(row["metrics_json"]),
            updated_at=row["updated_at"],
        )

    def list_drafts(self, status: str | None = "pending") -> list[DraftRecord]:
        """List queue drafts filtered by status (or all when status in (None, 'all'))."""
        query = """
            SELECT d.*, t.channel, t.subject, t.body, t.received_at
            FROM drafts d
            JOIN tickets t ON d.ticket_id = t.ticket_id
        """
        params: tuple[Any, ...] = ()
        if status and status != "all":
            query += " WHERE d.status = ?"
            params = (status,)
        query += " ORDER BY d.updated_at DESC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_draft_record(r) for r in rows]

    def get_draft(self, draft_id: str) -> DraftRecord | None:
        """Fetch a single draft by draft_id."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT d.*, t.channel, t.subject, t.body, t.received_at
                FROM drafts d
                JOIN tickets t ON d.ticket_id = t.ticket_id
                WHERE d.draft_id = ?
                """,
                (draft_id,),
            ).fetchone()
        return self._row_to_draft_record(row) if row else None

    def get_draft_by_ticket_id(self, ticket_id: str) -> DraftRecord | None:
        """Fetch a single draft by ticket_id."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT d.*, t.channel, t.subject, t.body, t.received_at
                FROM drafts d
                JOIN tickets t ON d.ticket_id = t.ticket_id
                WHERE d.ticket_id = ?
                """,
                (ticket_id,),
            ).fetchone()
        return self._row_to_draft_record(row) if row else None

    def update_edit(self, draft_id: str, edited_reply: str, actor: str) -> DraftRecord | None:
        """Persist a human-edited reply while keeping original_reply intact."""
        draft = self.get_draft(draft_id)
        if not draft:
            return None
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                "UPDATE drafts SET edited_reply = ?, updated_at = ? WHERE draft_id = ?",
                (edited_reply, now, draft_id),
            )
            self._append_event_conn(
                conn=conn,
                ticket_id=draft.ticket_id,
                draft_id=draft_id,
                event_type="draft_edited",
                actor=actor,
                detail={"edited_length": len(edited_reply)},
            )
        return self.get_draft(draft_id)

    def approve_draft(
        self, draft_id: str, outbound_payload: dict[str, Any], actor: str
    ) -> DraftRecord | None:
        """Mark a pending draft approved and store its dry-run outbound payload."""
        draft = self.get_draft(draft_id)
        if not draft:
            return None
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE drafts
                SET status = 'approved', outbound_payload_json = ?, updated_at = ?
                WHERE draft_id = ?
                """,
                (json.dumps(outbound_payload, ensure_ascii=False), now, draft_id),
            )
            self._append_event_conn(
                conn=conn,
                ticket_id=draft.ticket_id,
                draft_id=draft_id,
                event_type="draft_approved",
                actor=actor,
                detail={"dry_run": True, "channel": outbound_payload.get("channel")},
            )
        return self.get_draft(draft_id)

    def reject_draft(self, draft_id: str, reason: str, actor: str) -> DraftRecord | None:
        """Mark a pending draft rejected with a human reason."""
        draft = self.get_draft(draft_id)
        if not draft:
            return None
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE drafts
                SET status = 'rejected', reject_reason = ?, updated_at = ?
                WHERE draft_id = ?
                """,
                (reason, now, draft_id),
            )
            self._append_event_conn(
                conn=conn,
                ticket_id=draft.ticket_id,
                draft_id=draft_id,
                event_type="draft_rejected",
                actor=actor,
                detail={"reason": reason},
            )
        return self.get_draft(draft_id)

    def get_audit_events(self, ticket_id: str | None = None) -> list[AuditEvent]:
        """Return append-only audit events, optionally filtered by ticket_id."""
        query = "SELECT * FROM events"
        params: tuple[Any, ...] = ()
        if ticket_id:
            query += " WHERE ticket_id = ?"
            params = (ticket_id,)
        query += " ORDER BY event_id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            AuditEvent(
                event_id=row["event_id"],
                ticket_id=row["ticket_id"],
                draft_id=row["draft_id"],
                event_type=row["event_type"],
                actor=row["actor"],
                payload_hash=row["payload_hash"],
                detail=json.loads(row["detail_json"]),
                created_at=row["created_at"],
            )
            for row in rows
        ]

    @staticmethod
    def new_draft_id() -> str:
        return f"drf_{uuid.uuid4().hex[:12]}"
