"""Pydantic v2 data contracts for the Samako Support Copilot."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, model_validator


ChannelType = Literal["email", "shopify", "bol", "amazon", "chat"]
LanguageCode = Literal["nl", "de", "en", "other"]
DraftLanguageCode = Literal["nl", "de", "en"]
CategoryType = Literal[
    "order_status",
    "delivery",
    "return_refund",
    "product_usage",
    "product_safety",
    "complaint",
    "other",
]
DecisionReason = Literal[
    "safety_keyword",
    "safety_model",
    "high_amount",
    "legal_or_press",
    "low_confidence",
    "not_grounded",
    "injection_suspected",
    "other_language",
    "llm_error",
    "retrieval_error",
    "other",
]
DecisionSource = Literal["rule_gate", "llm_policy", "system_error"]
DraftStatus = Literal["pending", "approved", "rejected", "escalated_no_draft"]


class TicketIn(BaseModel):
    """Inbound support ticket submitted by n8n or API caller."""

    ticket_id: str = Field(min_length=1, max_length=64)
    channel: ChannelType
    subject: str = Field(max_length=300)
    body: str = Field(max_length=6000)
    received_at: datetime


class Triage(BaseModel):
    """Structured triage output produced by the triage LLM."""

    language: LanguageCode
    category: CategoryType
    confidence: float = Field(ge=0.0, le=1.0)
    safety_flag: bool
    amount_eur: float | None = None
    summary_en: str = ""


class Citation(BaseModel):
    """Supporting passage cited from a retrieved knowledge-base chunk."""

    chunk_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class DraftOut(BaseModel):
    """Structured reply draft produced by the drafting LLM."""

    reply: str
    language: DraftLanguageCode
    citations: list[Citation] = Field(default_factory=list)
    unanswerable: bool = False
    gloss_en: str = ""

    @model_validator(mode="after")
    def _validate_citations_when_answerable(self) -> "DraftOut":
        if not self.unanswerable and len(self.citations) < 1:
            raise ValueError("citations must contain at least 1 entry when unanswerable is False")
        return self


class Decision(BaseModel):
    """Final deterministic routing decision and optional draft."""

    needs_human: bool
    reasons: list[DecisionReason] = Field(default_factory=list)
    draft: DraftOut | None = None
    decision_source: DecisionSource = "llm_policy"


class RetrievedChunk(BaseModel):
    """Retrieved knowledge-base passage with relevance scores."""

    chunk_id: str
    language: str
    title: str
    text: str
    score: float
    lexical_score: float = 0.0


class StepMetrics(BaseModel):
    """Timing and token cost metrics for a single pipeline step."""

    step: str
    latency_ms: float
    pacing_ms: float = 0.0
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


class TicketMetrics(BaseModel):
    """Aggregated observability metrics for one processed ticket."""

    total_latency_ms: float
    total_model_latency_ms: float = 0.0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    steps: list[StepMetrics] = Field(default_factory=list)


class TicketResult(BaseModel):
    """Full pipeline response returned by POST /v1/tickets."""

    ticket_id: str
    draft_id: str
    status: DraftStatus
    triage: Triage
    decision: Decision
    retrieved_chunks: list[RetrievedChunk] = Field(default_factory=list)
    grounding_failures: list[str] = Field(default_factory=list)
    metrics: TicketMetrics
    idempotent_replay: bool = False


class DraftRecord(BaseModel):
    """Queue item returned to the human approval console."""

    draft_id: str
    ticket_id: str
    channel: ChannelType
    subject: str
    body: str
    received_at: str
    status: DraftStatus
    language: str
    category: str
    confidence: float
    decision_source: DecisionSource = "llm_policy"
    needs_human: bool
    reasons: list[str]
    summary_en: str = ""
    original_reply: str | None
    edited_reply: str | None
    gloss_en: str = ""
    citations: list[Citation] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunk] = Field(default_factory=list)
    grounding_failures: list[str] = Field(default_factory=list)
    outbound_payload: dict | None = None
    reject_reason: str | None = None
    metrics: TicketMetrics
    updated_at: str


class TranslationOut(BaseModel):
    """Structured translation output from LLM."""

    text: str
    summary: str | None = None


class TranslationRecord(BaseModel):
    """Cached display-only translation row."""

    ticket_id: str
    field: Literal["subject", "body", "draft_reply", "edited_reply"]
    source_lang: LanguageCode
    target_lang: DraftLanguageCode
    text: str
    summary: str | None = None
    numbers_match: bool
    mismatched_tokens: list[str] = Field(default_factory=list)
    model: str
    created_at: str


class GlossRequest(BaseModel):
    """On-demand gloss request for unsaved edited reply text."""

    text: str = Field(min_length=1, max_length=6000)
    source_lang: LanguageCode = "nl"
    target_lang: DraftLanguageCode = "en"


class GlossResponse(BaseModel):
    """Back-translation gloss with deterministic number-parity status."""

    text: str
    numbers_match: bool
    mismatched_tokens: list[str] = Field(default_factory=list)
    cached: bool = False


class TicketViewResponse(BaseModel):
    """Cross-lingual console view for a selected operator language."""

    draft: DraftRecord
    operator_lang: DraftLanguageCode
    reason_labels: list[str]
    summary: str
    ticket_translation: TranslationRecord
    draft_gloss: TranslationRecord | None = None


class DemoResetResponse(BaseModel):
    """Response after resetting demo state and seeding canonical scenarios."""

    cleared: bool
    seeded_count: int
    ticket_ids: list[str]


class EditDraftIn(BaseModel):
    """Human edit request body."""

    reply: str = Field(min_length=1, max_length=6000)
    actor: str = Field(default="reviewer", min_length=1, max_length=64)


class RejectDraftIn(BaseModel):
    """Human rejection request body."""

    reason: str = Field(min_length=2, max_length=500)
    actor: str = Field(default="reviewer", min_length=1, max_length=64)


class ApproveDraftIn(BaseModel):
    """Optional actor metadata on draft approval."""

    actor: str = Field(default="reviewer", min_length=1, max_length=64)


class ApproveResponse(BaseModel):
    """Response after approving a draft and generating the dry-run payload."""

    draft_id: str
    ticket_id: str
    status: DraftStatus
    outbound_payload: dict


class AuditEvent(BaseModel):
    """Append-only audit log entry."""

    event_id: int
    ticket_id: str
    draft_id: str | None
    event_type: str
    actor: str
    payload_hash: str
    detail: dict
    created_at: str


class ProblemDetail(BaseModel):
    """RFC 7807 error payload with stable machine-readable code."""

    type: str
    title: str
    status: int
    detail: str
    code: str
    errors: list[str] = Field(default_factory=list)
