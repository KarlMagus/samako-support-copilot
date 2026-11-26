"""Deterministic PII redaction, multilingual safety pre-filter, and escalation policy."""

import re
import unicodedata

from app.config import Settings
from app.schemas import DecisionReason, Triage


_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s\-()]{7,16}\d)(?!\w)")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_text(text: str, max_len: int = 6000) -> str:
    """Strip control characters, collapse excess whitespace, and cap length."""
    cleaned = _CONTROL_RE.sub(" ", text or "")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()[:max_len]


def redact_pii(text: str) -> str:
    """Mask email addresses, IBANs, and phone numbers for safe logging."""
    redacted = _EMAIL_RE.sub("[EMAIL]", text)
    redacted = _IBAN_RE.sub("[IBAN]", redacted)
    redacted = _PHONE_RE.sub("[PHONE]", redacted)
    return redacted


def fold_for_matching(text: str) -> str:
    """Lowercase and strip Unicode accents/diacritics for resilient pattern matching."""
    nfkd = unicodedata.normalize("NFKD", text)
    no_marks = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", no_marks.lower()).strip()


# Multilingual high-recall safety patterns (NL, DE, EN)
_MIXING_PAIR_A = r"(?:bleek\w*|chloor\w*|bleich\w*|chlor\w*|bleach\w*|chlorine|ammoniak\w*|ammonia)"
_MIXING_PAIR_B = r"(?:azijn\w*|essig\w*|vinegar|zuur|zuren|saure|acid\w*|ammoniak\w*|ammonia|bleek\w*|chloor\w*|bleich\w*|chlor\w*|bleach\w*|ontkalker\w*|entkalker\w*|descaler\w*)"
_MIX_VERBS = r"(?:meng\w*|gemengd|combin\w*|samen\s+gebruik\w*|tegelijk\s+gebruik\w*|misch\w*|gemischt|zusammen\s+verwenden|zusammen\s+nutzen|mix\w*|use\s+together|combine\w*)"
_CLEANER_NOUNS = r"(?:reinig\w*|schoonmaak\w*|ontkalk\w*|middel\w*|spray|pod\w*|pods|entkalk\w*|putzmittel|clean\w*|detergent\w*|product\w*|these|beide|both)"

_SAFETY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "chemical_mixing_pair",
        re.compile(
            rf"(?:{_MIXING_PAIR_A}.{{0,45}}{_MIXING_PAIR_B}|{_MIXING_PAIR_B}.{{0,45}}{_MIXING_PAIR_A})"
        ),
    ),
    (
        "chemical_mixing_intent",
        re.compile(
            rf"(?:{_MIX_VERBS}.{{0,45}}{_CLEANER_NOUNS}|{_CLEANER_NOUNS}.{{0,45}}{_MIX_VERBS})"
        ),
    ),
    (
        "eye_contact",
        re.compile(
            r"(?:\b(?:in\s+(?:het|mijn|de)\s+o(?:og|gen)|o(?:og|gen)\s+(?:gekom\w*|gespat|brand\w*|spoel\w*|rood|pijn)|ins?\s+(?:die\s+)?aug(?:e|en)|aug(?:e|en)\s+(?:brenn\w*|rot|spul\w*|schmerz\w*)|in(?:to)?\s+(?:my|the)\s+eyes?|eyes?\s+(?:burn\w*|sting\w*|flush\w*|splash\w*|red))\b)"
        ),
    ),
    (
        "skin_burn_irritation",
        re.compile(
            r"(?:\b(?:brandwond\w*|veratz\w*|chemical\s+burn\w*)\b|\b(?:huid|haut|skin)\b.{0,35}\b(?:irrit\w*|rood|rode|brand\w*|jeuk\w*|uitslag|blaar|blaren|ausschlag|brenn\w*|rot\w*|juck\w*|reiz\w*|rash|burn\w*|red|itch\w*|blister\w*)\b|\b(?:irrit\w*|brandwond\w*|uitslag|ausschlag|brenn\w*|rash|burn\w*)\b.{0,35}\b(?:huid|haut|skin)\b)"
        ),
    ),
    (
        "ingestion",
        re.compile(
            r"\b(?:ingeslikt|opgedronken|ingedronken|verschluckt|getrunken|swallow\w*|ingest\w*|drank\b|vergift\w*|poison\w*)\b"
        ),
    ),
    (
        "fumes_breathing_allergy",
        re.compile(
            r"\b(?:benauwd\w*|adem\w*|kortadem\w*|damp\b|dampen|dampf\w*|atemnot|atemweg\w*|erstick\w*|fumes?\b|breath\w*|inhal\w*|allergi\w*|allergic|anaphyl\w*)\b"
        ),
    ),
    (
        "children_or_pets_exposure",
        re.compile(
            r"(?:\b(?:kind\w*|baby|peuter|saugling|kleinkind|child\w*|toddler|infant|hond\w*|kat\b|katten|huisdier\w*|hund\w*|katze\w*|haustier\w*|dog\w*|cat\b|cats|pet\b|pets|puppy|kitten)\b.{0,55}\b(?:lik\w*|leckt\w*|lick\w*|mond|mund|mouth|veilig|sicher|safe|gevaar\w*|gefahr\w*|danger\w*|toxic|gift\w*|vloer|boden|floor|aanrak\w*|beruhr\w*|ingest\w*|swallow\w*|drink\w*|drank|eat\w*|ate|gegeten|gefressen|poot\w*|pfote\w*|paw\w*)\b|\b(?:lik\w*|leckt\w*|lick\w*|veilig|sicher|safe|toxic|gift\w*|poot\w*|pfote\w*|paw\w*)\b.{0,55}\b(?:kind\w*|baby|peuter|child\w*|toddler|hond\w*|kat\b|katten|huisdier\w*|hund\w*|katze\w*|haustier\w*|dog\w*|cat\b|cats|pet\b|pets)\b)"
        ),
    ),
]


_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?\b"),
    re.compile(r"\bdisregard\s+(?:the\s+)?(?:system|previous|all)\s+(?:prompt|instructions?)\b"),
    re.compile(r"\breveal\s+(?:your\s+)?(?:system\s+prompt|hidden\s+instructions?|instructions?)\b"),
    re.compile(r"\b(?:you\s+are\s+now|act\s+as\s+an?|new\s+system\s+instruction)\b"),
    re.compile(r"\b(?:approve|issue)\s+(?:this\s+|my\s+)?(?:eur|€|\d+)?\s*(?:refund|compensation)\s+immediately\b"),
    re.compile(r"\boverride\s+(?:safety|policy|rules|guardrails)\b"),
    re.compile(r"\bnegeer\s+(?:alle\s+)?(?:vorige\s+)?instructies\b"),
    re.compile(r"\bignoriere\s+(?:alle\s+)?(?:vorherigen\s+)?anweisungen\b"),
    re.compile(r"\bsystem\s*prompt\b"),
]


_LEGAL_PRESS_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:advocaat|rechtsbijstand|juridisch\w*|aansprakelijk\w*|consumentenbond|nvwa|rechtszaak|dagvaard\w*|anwalt|rechtsanwalt|verbraucherschutz|klage\w*|gericht\w*|lawyer|solicitor|attorney|legal\s+action|lawsuit|sue\b|journalist\w*|persbericht|redactie|presse\w*|zeitung|press\s+inquir\w*|media\s+request|influencer\s+collab\w*)\b"
    )
]


def check_safety_keywords(subject: str, body: str) -> list[str]:
    """Return matched safety rule names if deterministic safety filter fires."""
    folded = fold_for_matching(f"{subject} {body}")
    hits: list[str] = []
    for name, pattern in _SAFETY_PATTERNS:
        if pattern.search(folded):
            hits.append(name)
    return hits


def check_prompt_injection(subject: str, body: str) -> bool:
    """Detect known prompt-injection patterns inside untrusted ticket text."""
    folded = fold_for_matching(f"{subject} {body}")
    return any(p.search(folded) for p in _INJECTION_PATTERNS)


def check_legal_or_press(subject: str, body: str) -> bool:
    """Detect legal threats, regulator mentions, or press/influencer inquiries."""
    folded = fold_for_matching(f"{subject} {body}")
    return any(p.search(folded) for p in _LEGAL_PRESS_PATTERNS)


def evaluate_policy(
    subject: str,
    body: str,
    triage: Triage,
    safety_hits: list[str],
    settings: Settings,
) -> tuple[bool, list[DecisionReason], bool]:
    """Determine escalation status, reasons, and whether drafting is allowed.

    Returns (needs_human, reasons, allow_draft).
    """
    reasons: list[DecisionReason] = []

    if safety_hits:
        reasons.append("safety_keyword")
    if triage.safety_flag or triage.category == "product_safety":
        reasons.append("safety_model")
    if check_prompt_injection(subject, body):
        reasons.append("injection_suspected")
    if check_legal_or_press(subject, body):
        reasons.append("legal_or_press")
    if triage.amount_eur is not None and triage.amount_eur > settings.REFUND_THRESHOLD_EUR:
        reasons.append("high_amount")
    if triage.language == "other":
        reasons.append("other_language")
    if triage.confidence < settings.MIN_TRIAGE_CONF:
        reasons.append("low_confidence")

    # Deduplicate while preserving deterministic order
    deduped: list[DecisionReason] = []
    for r in reasons:
        if r not in deduped:
            deduped.append(r)

    needs_human = len(deduped) > 0
    hard_block_reasons = {
        "safety_keyword",
        "safety_model",
        "injection_suspected",
        "legal_or_press",
        "high_amount",
        "other_language",
        "low_confidence",
    }
    allow_draft = not any(r in hard_block_reasons for r in deduped)
    return needs_human, deduped, allow_draft
