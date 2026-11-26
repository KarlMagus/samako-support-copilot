"""Dry-run outbound payload builder. Contains ZERO HTTP or network imports."""

from datetime import datetime, timezone
from typing import Any

from app.schemas import Citation


def build_dry_run_payload(
    ticket_id: str,
    draft_id: str,
    channel: str,
    subject: str,
    reply_body: str,
    language: str,
    citations: list[Citation],
) -> dict[str, Any]:
    """Construct a helpdesk-agnostic dry-run outbound payload without sending anything."""
    return {
        "dry_run": True,
        "executed_network_send": False,
        "target_channel": channel,
        "channel": channel,
        "ticket_id": ticket_id,
        "draft_id": draft_id,
        "language": language,
        "subject": f"Re: {subject}",
        "reply_body": reply_body,
        "citations": [c.model_dump() for c in citations],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
