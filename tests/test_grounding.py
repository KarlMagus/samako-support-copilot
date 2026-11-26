"""Unit tests for the deterministic 5-point grounding checker."""

from app.grounding import verify_grounding
from app.schemas import Citation, RetrievedChunk


CHUNKS = [
    RetrievedChunk(
        chunk_id="en/returns_policy#return-window-and-conditions",
        language="en",
        title="Return window and conditions",
        text=(
            "Customers can return unopened and unused cleaning products within 30 days of delivery. "
            "For voluntary returns, a flat return label fee of EUR 4.95 is deducted from the refund amount."
        ),
        score=0.05,
        lexical_score=0.5,
    )
]


def test_valid_grounded_draft_passes() -> None:
    reply = (
        "You can return unopened cleaning products within 30 days of delivery. "
        "Please note that a flat return label fee of EUR 4.95 applies for voluntary returns."
    )
    cit = [
        Citation(
            chunk_id="en/returns_policy#return-window-and-conditions",
            quote="return unopened and unused cleaning products within 30 days of delivery",
        )
    ]
    ok, failures = verify_grounding(reply, cit, CHUNKS, "Can I return unopened bottles?", "en")
    assert ok is True
    assert failures == []


def test_unknown_chunk_id_fails() -> None:
    reply = "You can return unopened items within 30 days."
    cit = [Citation(chunk_id="en/fake#nope", quote="return unopened items within 30 days")]
    ok, failures = verify_grounding(reply, cit, CHUNKS, "Return question", "en")
    assert ok is False
    assert any(f.startswith("unknown_chunk_id:") for f in failures)


def test_altered_quote_fails() -> None:
    reply = "You can return unopened items within 30 days."
    cit = [
        Citation(
            chunk_id="en/returns_policy#return-window-and-conditions",
            quote="return opened products within 60 days",
        )
    ]
    ok, failures = verify_grounding(reply, cit, CHUNKS, "Return question", "en")
    assert ok is False
    assert any(f.startswith("quote_not_found:") for f in failures)


def test_invented_number_fails() -> None:
    reply = "You can return unopened products within 45 days of delivery."
    cit = [
        Citation(
            chunk_id="en/returns_policy#return-window-and-conditions",
            quote="return unopened and unused cleaning products within 30 days of delivery",
        )
    ]
    ok, failures = verify_grounding(reply, cit, CHUNKS, "Return question", "en")
    assert ok is False
    assert "ungrounded_numbers:45" in failures


def test_wrong_language_fails() -> None:
    reply = "U kunt ongeopende producten binnen 30 dagen terugsturen met een retourlabel van EUR 4,95."
    cit = [
        Citation(
            chunk_id="en/returns_policy#return-window-and-conditions",
            quote="return unopened and unused cleaning products within 30 days of delivery",
        )
    ]
    ok, failures = verify_grounding(reply, cit, CHUNKS, "Can I return unopened items?", "en")
    assert ok is False
    assert any(f.startswith("language_mismatch:") for f in failures)


def test_commitment_blocklist_fails() -> None:
    reply = "I have issued a refund right away for your return within 30 days."
    cit = [
        Citation(
            chunk_id="en/returns_policy#return-window-and-conditions",
            quote="return unopened and unused cleaning products within 30 days of delivery",
        )
    ]
    ok, failures = verify_grounding(reply, cit, CHUNKS, "Return question", "en")
    assert ok is False
    assert "forbidden_commitment:refund_already_issued" in failures
