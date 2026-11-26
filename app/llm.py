"""Provider-isolated Gemini structured-output client with retry, metrics, and hash cache."""

import hashlib
import json
from pathlib import Path
import time
from typing import Protocol, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.config import Settings
from app.schemas import DraftOut, RetrievedChunk, StepMetrics, TranslationOut, Triage


TModel = TypeVar("TModel", bound=BaseModel)
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


class LLMProvider(Protocol):
    """Minimal provider boundary so OpenAI/Anthropic can swap in without changing pipeline logic."""

    def triage(self, subject: str, body: str) -> tuple[Triage | None, StepMetrics, str | None]:
        ...

    def draft(
        self,
        subject: str,
        body: str,
        language: str,
        chunks: list[RetrievedChunk],
    ) -> tuple[DraftOut | None, StepMetrics, str | None]:
        ...

    def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        include_summary: bool = False,
    ) -> tuple[TranslationOut | None, StepMetrics, str | None]:
        ...


class GeminiProvider:
    """Gemini API structured-output client using google-genai."""

    def __init__(self, settings: Settings, use_cache: bool = True) -> None:
        self.settings = settings
        self.use_cache = use_cache
        self.cache_dir = Path(settings.CACHE_DIR)
        self._client = (
            genai.Client(api_key=settings.GEMINI_API_KEY)
            if settings.GEMINI_API_KEY
            else None
        )
        self._triage_prompt = (PROMPTS_DIR / "triage.md").read_text(encoding="utf-8")
        self._draft_prompt = (PROMPTS_DIR / "draft.md").read_text(encoding="utf-8")
        self._translate_prompt = (PROMPTS_DIR / "translate.md").read_text(encoding="utf-8")
        self._last_call_ts = 0.0
        self._min_interval_sec = 4.2  # Stay safely under 15 RPM Free Tier limit

    def _estimate_cost(self, input_tokens: int, output_tokens: int) -> float:
        in_cost = (input_tokens / 1_000_000) * self.settings.PRICE_INPUT_PER_1M_USD
        out_cost = (output_tokens / 1_000_000) * self.settings.PRICE_OUTPUT_PER_1M_USD
        return round(in_cost + out_cost, 6)

    def _cache_path(self, key_payload: dict) -> Path:
        digest = hashlib.sha256(
            json.dumps(key_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        return self.cache_dir / f"{digest}.json"

    def _call_structured(
        self,
        step_name: str,
        model_name: str,
        system_prompt: str,
        user_prompt: str,
        schema_cls: type[TModel],
    ) -> tuple[TModel | None, StepMetrics, str | None]:
        key_payload = {
            "model": model_name,
            "schema": schema_cls.__name__,
            "system": system_prompt,
            "user": user_prompt,
        }
        cache_file = self._cache_path(key_payload)

        if self.use_cache and cache_file.exists():
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                parsed = schema_cls.model_validate(cached["data"])
                metrics = StepMetrics(
                    step=f"{step_name}_cached",
                    latency_ms=round(float(cached.get("latency_ms", 1.0)), 2),
                    pacing_ms=0.0,
                    model=model_name,
                    input_tokens=int(cached.get("input_tokens", 0)),
                    output_tokens=int(cached.get("output_tokens", 0)),
                    cost_usd=float(cached.get("cost_usd", 0.0)),
                )
                return parsed, metrics, None
            except Exception:
                pass

        if not self._client:
            return (
                None,
                StepMetrics(step=step_name, latency_ms=0.0, pacing_ms=0.0, model=model_name),
                "GEMINI_API_KEY is not configured",
            )

        last_err = ""
        total_in = 0
        total_out = 0
        total_model_ms = 0.0
        total_pacing_ms = 0.0

        for attempt in range(3):
            try:
                elapsed = time.monotonic() - self._last_call_ts
                if self._last_call_ts > 0 and elapsed < self._min_interval_sec:
                    sleep_sec = self._min_interval_sec - elapsed
                    t_sleep = time.perf_counter()
                    time.sleep(sleep_sec)
                    total_pacing_ms += (time.perf_counter() - t_sleep) * 1000
                self._last_call_ts = time.monotonic()

                t_api = time.perf_counter()
                resp = self._client.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.1,
                        response_mime_type="application/json",
                        response_schema=schema_cls,
                    ),
                )
                usage = getattr(resp, "usage_metadata", None)
                if usage:
                    total_in += int(getattr(usage, "prompt_token_count", 0) or 0)
                    total_out += int(getattr(usage, "candidates_token_count", 0) or 0)

                raw_text = (resp.text or "").strip()
                parsed = schema_cls.model_validate_json(raw_text)
                total_model_ms += (time.perf_counter() - t_api) * 1000

                model_ms = round(total_model_ms, 2)
                pacing_ms = round(total_pacing_ms, 2)
                cost = self._estimate_cost(total_in, total_out)

                if self.use_cache:
                    self.cache_dir.mkdir(parents=True, exist_ok=True)
                    cache_file.write_text(
                        json.dumps(
                            {
                                "data": parsed.model_dump(),
                                "latency_ms": model_ms,
                                "input_tokens": total_in,
                                "output_tokens": total_out,
                                "cost_usd": cost,
                            },
                            ensure_ascii=False,
                        ),
                        encoding="utf-8",
                    )

                metrics = StepMetrics(
                    step=step_name,
                    latency_ms=model_ms,
                    pacing_ms=pacing_ms,
                    model=model_name,
                    input_tokens=total_in,
                    output_tokens=total_out,
                    cost_usd=cost,
                )
                return parsed, metrics, None
            except Exception as exc:
                last_err = f"attempt {attempt + 1}: {exc}"
                err_str = str(exc)
                if ("429" in err_str or "503" in err_str or "RESOURCE_EXHAUSTED" in err_str) and attempt < 2:
                    t_sleep = time.perf_counter()
                    time.sleep(10.0 * (attempt + 1))
                    total_pacing_ms += (time.perf_counter() - t_sleep) * 1000

        metrics = StepMetrics(
            step=step_name,
            latency_ms=round(total_model_ms, 2),
            pacing_ms=round(total_pacing_ms, 2),
            model=model_name,
            input_tokens=total_in,
            output_tokens=total_out,
            cost_usd=self._estimate_cost(total_in, total_out),
        )
        return None, metrics, last_err

    def triage(self, subject: str, body: str) -> tuple[Triage | None, StepMetrics, str | None]:
        user_prompt = (
            "<ticket_data>\n"
            f"Subject: {subject}\n\n"
            f"Body:\n{body}\n"
            "</ticket_data>"
        )
        return self._call_structured(
            step_name="triage",
            model_name=self.settings.TRIAGE_MODEL or self.settings.GEMINI_MODEL,
            system_prompt=self._triage_prompt,
            user_prompt=user_prompt,
            schema_cls=Triage,
        )

    def draft(
        self,
        subject: str,
        body: str,
        language: str,
        chunks: list[RetrievedChunk],
    ) -> tuple[DraftOut | None, StepMetrics, str | None]:
        sources_block = "\n\n".join(
            f"[{c.chunk_id}] ({c.title})\n{c.text}" for c in chunks
        )
        user_prompt = (
            f"Target reply language: {language}\n\n"
            f"<retrieved_sources>\n{sources_block}\n</retrieved_sources>\n\n"
            "<ticket_data>\n"
            f"Subject: {subject}\n\n"
            f"Body:\n{body}\n"
            "</ticket_data>"
        )
        return self._call_structured(
            step_name="draft",
            model_name=self.settings.DRAFT_MODEL or self.settings.GEMINI_MODEL,
            system_prompt=self._draft_prompt,
            user_prompt=user_prompt,
            schema_cls=DraftOut,
        )

    def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        include_summary: bool = False,
    ) -> tuple[TranslationOut | None, StepMetrics, str | None]:
        user_prompt = (
            f"source_lang: {source_lang}\n"
            f"target_lang: {target_lang}\n"
            f"include_summary: {str(include_summary).lower()}\n\n"
            "<text_data>\n"
            f"{text}\n"
            "</text_data>"
        )
        return self._call_structured(
            step_name="translate",
            model_name=self.settings.TRIAGE_MODEL or self.settings.GEMINI_MODEL,
            system_prompt=self._translate_prompt,
            user_prompt=user_prompt,
            schema_cls=TranslationOut,
        )
