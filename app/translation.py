"""Display-only cross-lingual translation service with SQLite caching and number-parity checks."""

from datetime import datetime, timezone
import hashlib
import re

from app.llm import LLMProvider
from app.schemas import DraftLanguageCode, LanguageCode, TranslationRecord
from app.store import CopilotStore


_NUM_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")
_ORDER_RE = re.compile(r"#?[A-Z]{2,4}-\d{3,}", re.IGNORECASE)


def _extract_parity_tokens(text: str) -> set[str]:
    tokens: set[str] = set()
    for m in _ORDER_RE.findall(text):
        tokens.add(f"ORD:{m.lstrip('#').upper()}")
    for raw in _NUM_RE.findall(text):
        norm = raw.replace(",", ".")
        if "." in norm:
            norm = norm.rstrip("0").rstrip(".")
        tokens.add(f"NUM:{norm}")
    return tokens


def check_number_and_order_parity(source_text: str, translated_text: str) -> tuple[bool, list[str]]:
    """Verify numbers, EUR amounts, and order IDs survive translation intact."""
    src = _extract_parity_tokens(source_text)
    dst = _extract_parity_tokens(translated_text)
    missing = sorted(src - dst)
    added = sorted(dst - src)
    mismatches = [f"missing:{t}" for t in missing] + [f"added:{t}" for t in added]
    return len(mismatches) == 0, mismatches


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]


class TranslationService:
    """Cached, strictly display-only translation helper for operators."""

    def __init__(self, store: CopilotStore, llm: LLMProvider, model_name: str = "gemini") -> None:
        self.store = store
        self.llm = llm
        self.model_name = model_name

    def get_or_create(
        self,
        ticket_id: str,
        field: str,
        source_text: str,
        source_lang: LanguageCode,
        target_lang: DraftLanguageCode,
        include_summary: bool = False,
        precomputed_text: str | None = None,
        precomputed_summary: str | None = None,
    ) -> tuple[TranslationRecord, bool]:
        """Return (TranslationRecord, was_cached). Never influences routing or grounding."""
        if not source_text.strip():
            rec = TranslationRecord(
                ticket_id=ticket_id,
                field=field,  # type: ignore[arg-type]
                source_lang=source_lang,
                target_lang=target_lang,
                text="",
                summary=precomputed_summary,
                numbers_match=True,
                mismatched_tokens=[],
                model="identity",
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            return rec, True

        # Same language needs no translation LLM call
        if source_lang == target_lang:
            first_line = source_text.strip().splitlines()[0][:120]
            rec = TranslationRecord(
                ticket_id=ticket_id,
                field=field,  # type: ignore[arg-type]
                source_lang=source_lang,
                target_lang=target_lang,
                text=source_text,
                summary=first_line if include_summary else None,
                numbers_match=True,
                mismatched_tokens=[],
                model="same_language",
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            return rec, True

        c_hash = _content_hash(source_text)
        cached = self.store.get_translation(ticket_id, field, target_lang, c_hash)
        if cached is not None:
            return cached, True

        # Zero-extra-latency path if pipeline already generated English gloss/summary
        if precomputed_text and target_lang == "en":
            ok, mismatches = check_number_and_order_parity(source_text, precomputed_text)
            rec = TranslationRecord(
                ticket_id=ticket_id,
                field=field,  # type: ignore[arg-type]
                source_lang=source_lang,
                target_lang=target_lang,
                text=precomputed_text,
                summary=precomputed_summary if include_summary else None,
                numbers_match=ok,
                mismatched_tokens=mismatches,
                model=self.model_name,
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            self.store.save_translation(rec, c_hash)
            return rec, False

        out, step_metrics, err = self.llm.translate(
            text=source_text,
            source_lang=source_lang,
            target_lang=target_lang,
            include_summary=include_summary,
        )
        if out is None:
            fallback_summary = precomputed_summary if (target_lang == "en" and precomputed_summary) else None
            rec = TranslationRecord(
                ticket_id=ticket_id,
                field=field,  # type: ignore[arg-type]
                source_lang=source_lang,
                target_lang=target_lang,
                text=f"[Translation unavailable: {err or 'unavailable'}]\n\n{source_text}",
                summary=fallback_summary,
                numbers_match=True,
                mismatched_tokens=[],
                model="fallback_original",
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            return rec, False

        ok, mismatches = check_number_and_order_parity(source_text, out.text)
        summary_val = (
            out.summary
            or (precomputed_summary if target_lang == "en" else None)
            or (out.text.strip().splitlines()[0][:120] if include_summary else None)
        )
        rec = TranslationRecord(
            ticket_id=ticket_id,
            field=field,  # type: ignore[arg-type]
            source_lang=source_lang,
            target_lang=target_lang,
            text=out.text,
            summary=summary_val if include_summary else None,
            numbers_match=ok,
            mismatched_tokens=mismatches,
            model=step_metrics.model or self.model_name,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self.store.save_translation(rec, c_hash)
        return rec, False
