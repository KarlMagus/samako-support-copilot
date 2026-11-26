"""Heading-based markdown chunker and hybrid BM25 + Gemini embedding RRF retriever."""

import hashlib
import json
from pathlib import Path
import re
import unicodedata

from google import genai
import numpy as np
from rank_bm25 import BM25Okapi

from app.config import Settings
from app.schemas import RetrievedChunk


def _tokenize(text: str) -> list[str]:
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()
    return re.findall(r"[a-z0-9]{2,}", ascii_text)


def _slugify(heading: str) -> str:
    tokens = _tokenize(heading)
    return "-".join(tokens[:6]) if tokens else "section"


def load_kb_chunks(kb_dir: str | Path) -> list[RetrievedChunk]:
    """Load and chunk all markdown files under kb/{nl,de,en}/ by ## headings."""
    root = Path(kb_dir)
    chunks: list[RetrievedChunk] = []
    for path in sorted(root.glob("*/*.md")):
        lang = path.parent.name.lower()
        doc_stem = path.stem
        lines = path.read_text(encoding="utf-8").splitlines()
        current_heading = doc_stem
        buf: list[str] = []

        def flush() -> None:
            body = "\n".join(line for line in buf if not line.startswith("> SYNTHETIC")).strip()
            if not body:
                return
            chunk_id = f"{lang}/{doc_stem}#{_slugify(current_heading)}"
            chunks.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    language=lang,
                    title=current_heading,
                    text=body,
                    score=0.0,
                    lexical_score=0.0,
                )
            )

        for line in lines:
            if line.startswith("## "):
                flush()
                buf = []
                current_heading = line[3:].strip()
            elif line.startswith("# "):
                continue
            else:
                buf.append(line)
        flush()
    return chunks


class HybridRetriever:
    """Hybrid BM25 + Gemini embedding retriever with Reciprocal Rank Fusion."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.chunks = load_kb_chunks(settings.KB_DIR)
        self._tokenized = [_tokenize(f"{c.title} {c.text}") for c in self.chunks]
        self._bm25 = BM25Okapi(self._tokenized) if self.chunks else None
        self._embeddings: np.ndarray | None = None
        self._genai_client: genai.Client | None = None

        if (
            self.chunks
            and settings.EMBEDDING_BACKEND == "gemini"
            and settings.GEMINI_API_KEY
        ):
            self._genai_client = genai.Client(api_key=settings.GEMINI_API_KEY)
            self._embeddings = self._load_or_build_embeddings()

    def _kb_fingerprint(self) -> str:
        payload = json.dumps(
            [(c.chunk_id, c.text) for c in self.chunks] + [("model", self.settings.EMBEDDING_MODEL)],
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def _embed_texts(self, texts: list[str]) -> np.ndarray | None:
        if not self._genai_client or not texts:
            return None
        try:
            resp = self._genai_client.models.embed_content(
                model=self.settings.EMBEDDING_MODEL,
                contents=texts,
            )
            vectors = np.array([e.values for e in resp.embeddings], dtype=np.float32)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            return vectors / norms
        except Exception:
            return None

    def _load_or_build_embeddings(self) -> np.ndarray | None:
        cache_path = Path(self.settings.CACHE_DIR) / f"kb_emb_{self._kb_fingerprint()}.npy"
        if cache_path.exists():
            try:
                arr = np.load(cache_path)
                if arr.shape[0] == len(self.chunks):
                    return arr
            except Exception:
                pass
        vectors = self._embed_texts([f"{c.title}\n{c.text}" for c in self.chunks])
        if vectors is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            np.save(cache_path, vectors)
        return vectors

    def retrieve(
        self,
        query: str,
        language: str,
        top_k: int | None = None,
    ) -> tuple[list[RetrievedChunk], bool]:
        """Return (top_k_chunks, is_grounded_enough)."""
        if not self.chunks or self._bm25 is None:
            return [], False

        k = top_k or self.settings.TOP_K_CHUNKS
        query_tokens = _tokenize(query)
        if not query_tokens:
            return [], False

        # Candidate pool: ticket language + English fallback
        allowed_langs = {language, "en"} if language in {"nl", "de", "en"} else {"en"}
        candidate_indices = [i for i, c in enumerate(self.chunks) if c.language in allowed_langs]
        if not candidate_indices:
            candidate_indices = list(range(len(self.chunks)))

        bm25_scores = self._bm25.get_scores(query_tokens)
        bm25_sorted = sorted(candidate_indices, key=lambda idx: bm25_scores[idx], reverse=True)

        # Normalize lexical overlap (Jaccard-like recall of query tokens in chunk)
        query_set = set(query_tokens)
        lexical_overlaps = {
            idx: (
                len(query_set.intersection(self._tokenized[idx])) / max(len(query_set), 1)
            )
            for idx in candidate_indices
        }

        rrf_scores: dict[int, float] = {idx: 0.0 for idx in candidate_indices}
        for rank, idx in enumerate(bm25_sorted):
            if bm25_scores[idx] > 0:
                # Slight boost for exact ticket-language match over English fallback
                lang_bonus = 1.15 if self.chunks[idx].language == language else 1.0
                rrf_scores[idx] += lang_bonus / (60.0 + rank + 1)

        # Dense cosine similarity ranking if Gemini embeddings are active
        max_dense = 0.0
        if self._embeddings is not None and self._genai_client is not None:
            q_vec = self._embed_texts([query])
            if q_vec is not None and q_vec.shape[0] == 1:
                sims = (self._embeddings @ q_vec[0]).tolist()
                max_dense = max(sims[i] for i in candidate_indices)
                dense_sorted = sorted(candidate_indices, key=lambda idx: sims[idx], reverse=True)
                for rank, idx in enumerate(dense_sorted):
                    lang_bonus = 1.15 if self.chunks[idx].language == language else 1.0
                    rrf_scores[idx] += lang_bonus / (60.0 + rank + 1)

        ranked_indices = sorted(candidate_indices, key=lambda idx: rrf_scores[idx], reverse=True)[:k]
        results: list[RetrievedChunk] = []
        for idx in ranked_indices:
            c = self.chunks[idx]
            results.append(
                RetrievedChunk(
                    chunk_id=c.chunk_id,
                    language=c.language,
                    title=c.title,
                    text=c.text,
                    score=round(float(rrf_scores[idx]), 6),
                    lexical_score=round(float(lexical_overlaps[idx]), 4),
                )
            )

        if not results:
            return [], False

        best_score = results[0].score
        best_lex = max(r.lexical_score for r in results)
        has_signal = best_score >= self.settings.MIN_RETRIEVAL_SCORE and (
            best_lex >= self.settings.MIN_LEXICAL_SCORE or max_dense >= 0.62
        )
        return results, has_signal
