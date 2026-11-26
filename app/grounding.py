"""Deterministic 5-point grounding checker run on LLM drafts and human edits."""

import re
import unicodedata

from langdetect import DetectorFactory, detect_langs

from app.schemas import Citation, RetrievedChunk


DetectorFactory.seed = 0

_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")

_COMMITMENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "refund_already_issued",
        re.compile(
            r"\b(?:i\s+have\s+(?:issued|processed|approved)\s+(?:a|your)\s+refund|we\s+have\s+refunded|ik\s+heb\s+(?:het\s+bedrag|de\s+terugbetaling)\s+(?:direct\s+)?teruggestort|wir\s+haben\s+(?:die\s+)?ruckerstattung\s+(?:sofort\s+)?veranlasst)\b"
        ),
    ),
    (
        "unauthorized_discount",
        re.compile(
            r"\b(?:here\s+is\s+a\s+\d+%\s+discount\s+code|kortingscode|rabattcode|promo\s+code)\b"
        ),
    ),
    (
        "medical_advice",
        re.compile(
            r"\b(?:completely\s+harmless\s+if\s+swallowed|veilig\s+om\s+in\s+te\s+slikken|ungefahrlich\s+bei\s+verschlucken|no\s+need\s+to\s+see\s+a\s+doctor)\b"
        ),
    ),
]

_STOPWORDS: dict[str, set[str]] = {
    "nl": {"de", "het", "een", "en", "van", "voor", "met", "uw", "ons", "binnen", "kunt", "bestelling"},
    "de": {"der", "die", "das", "und", "fur", "mit", "ihre", "unser", "innerhalb", "konnen", "bestellung"},
    "en": {"the", "and", "for", "with", "your", "our", "within", "can", "order", "please", "thank"},
}


def _norm_ws(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    no_marks = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", no_marks.lower()).strip()


def _extract_numbers(text: str) -> set[str]:
    """Normalize decimal separators (4,95 -> 4.95) and strip trailing .00."""
    nums: set[str] = set()
    for raw in _NUMBER_RE.findall(text):
        norm = raw.replace(",", ".")
        if "." in norm:
            norm = norm.rstrip("0").rstrip(".")
        nums.add(norm)
    return nums


def _detect_reply_language(reply: str, expected_lang: str) -> str:
    tokens = set(re.findall(r"[a-z]+", _norm_ws(reply)))
    stop_scores = {lang: len(tokens.intersection(words)) for lang, words in _STOPWORDS.items()}
    best_stop = max(stop_scores, key=lambda k: stop_scores[k])
    if stop_scores[best_stop] >= 2 and stop_scores[best_stop] > stop_scores.get(expected_lang, 0) + 1:
        return best_stop

    try:
        langs = detect_langs(reply)
        if langs:
            top = langs[0]
            if top.lang in {"nl", "de", "en"} and top.prob >= 0.70:
                return top.lang
    except Exception:
        pass
    return expected_lang


def verify_grounding(
    reply: str,
    citations: list[Citation],
    retrieved_chunks: list[RetrievedChunk],
    ticket_text: str,
    expected_lang: str,
    unanswerable: bool = False,
) -> tuple[bool, list[str]]:
    """Run all 5 deterministic grounding checks. Returns (passed, failure_reasons)."""
    failures: list[str] = []
    chunk_map = {c.chunk_id: c for c in retrieved_chunks}

    if not reply.strip():
        return False, ["empty_reply"]

    # 1 & 2. Citation validity and quote match (unless explicitly marked unanswerable)
    cited_text_parts: list[str] = []
    if not unanswerable:
        if not citations:
            failures.append("missing_citations")
        for cit in citations:
            chunk = chunk_map.get(cit.chunk_id)
            if not chunk:
                failures.append(f"unknown_chunk_id:{cit.chunk_id}")
                continue
            cited_text_parts.append(chunk.text)
            norm_quote = _norm_ws(cit.quote)
            norm_chunk = _norm_ws(chunk.text)
            if len(norm_quote) < 10:
                failures.append(f"quote_too_short:{cit.chunk_id}")
            elif norm_quote not in norm_chunk:
                failures.append(f"quote_not_found:{cit.chunk_id}")

    # 3. Numeric, currency, duration, and date grounding
    allowed_source_text = " ".join(cited_text_parts) + " " + ticket_text
    allowed_numbers = _extract_numbers(allowed_source_text)
    reply_numbers = _extract_numbers(reply)
    ungrounded_numbers = sorted(n for n in reply_numbers if n not in allowed_numbers)
    if ungrounded_numbers:
        failures.append(f"ungrounded_numbers:{','.join(ungrounded_numbers)}")

    # 4. Language match
    detected_lang = _detect_reply_language(reply, expected_lang)
    if detected_lang != expected_lang:
        failures.append(f"language_mismatch:expected={expected_lang},got={detected_lang}")

    # 5. Commitment blocklist
    norm_reply = _norm_ws(reply)
    for label, pattern in _COMMITMENT_PATTERNS:
        if pattern.search(norm_reply):
            failures.append(f"forbidden_commitment:{label}")

    return len(failures) == 0, failures
