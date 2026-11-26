"""FastAPI endpoint tests covering idempotency, 422 grounding guard, 409 state, and audit log."""

from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas import Citation, DraftOut, StepMetrics, TranslationOut, Triage


class _FakeHappyLLM:
    def triage(self, subject: str, body: str):
        return (
            Triage(
                language="nl",
                category="return_refund",
                confidence=0.94,
                safety_flag=False,
                amount_eur=None,
                summary_en="Customer asks to return an unopened bottle.",
            ),
            StepMetrics(step="triage", latency_ms=2.0, model="stub", input_tokens=50, output_tokens=20),
            None,
        )

    def draft(self, subject: str, body: str, language: str, chunks):
        return (
            DraftOut(
                reply=(
                    "U kunt ongeopende producten binnen 30 dagen retourneren. "
                    "Voor een retourzending geldt een retourlabeltarief van EUR 4,95."
                ),
                language="nl",
                citations=[
                    Citation(
                        chunk_id="nl/returns_policy#retourtermijn-en-voorwaarden",
                        quote="ongeopende en ongebruikte schoonmaakproducten binnen 30 dagen na ontvangst retourneren",
                    )
                ],
                unanswerable=False,
                gloss_en="You can return unopened products within 30 days. A return label fee of EUR 4.95 applies.",
            ),
            StepMetrics(step="draft", latency_ms=3.0, model="stub", input_tokens=120, output_tokens=45),
            None,
        )

    def translate(self, text: str, source_lang: str, target_lang: str, include_summary: bool = False):
        return (
            TranslationOut(
                text=f"[{target_lang}] {text}",
                summary="Return question summary" if include_summary else None,
            ),
            StepMetrics(step="translate", latency_ms=1.5, model="stub", input_tokens=25, output_tokens=25),
            None,
        )


def test_full_api_ticket_edit_422_approve_409_and_audit(tmp_path) -> None:
    cfg = Settings(DB_PATH=str(tmp_path / "api.db"), EMBEDDING_BACKEND="bm25")
    app = create_app(settings=cfg, llm_provider=_FakeHappyLLM())
    client = TestClient(app)

    health = client.get("/v1/health")
    assert health.status_code == 200
    assert health.json()["dry_run"] is True

    ticket_payload = {
        "ticket_id": "api_t1",
        "channel": "email",
        "subject": "Retour sturen",
        "body": "Kan ik een ongeopende fles retourneren?",
        "received_at": datetime.now(timezone.utc).isoformat(),
    }
    res1 = client.post("/v1/tickets", json=ticket_payload)
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["status"] == "pending"
    assert data1["idempotent_replay"] is False
    draft_id = data1["draft_id"]

    # Idempotent replay
    res2 = client.post("/v1/tickets", json=ticket_payload)
    assert res2.status_code == 200
    assert res2.json()["idempotent_replay"] is True
    assert res2.json()["draft_id"] == draft_id

    # Edit with an invented number (999) -> approve must fail with 422
    edit_bad = client.post(
        f"/v1/drafts/{draft_id}/edit",
        json={"reply": "U krijgt binnen 999 dagen uw geld terug.", "actor": "tester"},
    )
    assert edit_bad.status_code == 200
    bad_approve = client.post(f"/v1/drafts/{draft_id}/approve", json={"actor": "tester"})
    assert bad_approve.status_code == 422
    assert bad_approve.json()["code"] == "grounding_failed"

    # Edit back to grounded text -> approve succeeds with dry_run payload
    edit_ok = client.post(
        f"/v1/drafts/{draft_id}/edit",
        json={
            "reply": "U kunt ongeopende schoonmaakproducten binnen 30 dagen retourneren.",
            "actor": "tester",
        },
    )
    assert edit_ok.status_code == 200
    ok_approve = client.post(f"/v1/drafts/{draft_id}/approve", json={"actor": "tester"})
    assert ok_approve.status_code == 200
    assert ok_approve.json()["outbound_payload"]["dry_run"] is True
    assert ok_approve.json()["outbound_payload"]["executed_network_send"] is False

    # Re-approving non-pending draft returns 409
    repeat_approve = client.post(f"/v1/drafts/{draft_id}/approve", json={"actor": "tester"})
    assert repeat_approve.status_code == 409

    # Audit trail recorded all transitions
    audit = client.get("/v1/audit", params={"ticket_id": "api_t1"})
    assert audit.status_code == 200
    event_types = [e["event_type"] for e in audit.json()]
    assert "ticket_processed" in event_types
    assert "approve_blocked_grounding" in event_types
    assert "draft_approved" in event_types
