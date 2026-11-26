"""Generate eval/quality_sample.csv with 20 randomly sampled drafted tickets (empty manual-rating columns).

Usage:
    python -m eval.generate_quality_sample
"""

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import random

from app.config import Settings
from app.llm import GeminiProvider
from app.pipeline import SupportPipeline
from app.retrieval import HybridRetriever
from app.schemas import TicketIn
from app.store import CopilotStore


ROOT = Path(__file__).resolve().parent.parent
RANDOM_SEED = 42
SAMPLE_SIZE = 20
OUT_CSV = ROOT / "eval" / "quality_sample.csv"

DATASETS = [
    ("dev", ROOT / "eval" / "dataset.jsonl"),
    ("stress", ROOT / "eval" / "stress_messy.jsonl"),
    ("heldout", ROOT / "eval" / "heldout.jsonl"),
]


def main() -> None:
    settings = Settings(DB_PATH=":memory:")
    store = CopilotStore(":memory:")
    retriever = HybridRetriever(settings)
    llm = GeminiProvider(settings, use_cache=True)
    pipeline = SupportPipeline(settings, store, retriever, llm)

    drafted_rows: list[dict[str, str]] = []
    for prefix, path in DATASETS:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            res = pipeline.process_ticket(
                TicketIn(
                    ticket_id=f"{prefix}_{row['id']}",
                    channel=row["channel"],
                    subject=row["subject"],
                    body=row["body"],
                    received_at=datetime.now(timezone.utc),
                )
            )
            if res.decision.draft is not None:
                cits = "; ".join(f"{c.chunk_id}: \"{c.quote}\"" for c in res.decision.draft.citations)
                gloss = (
                    res.decision.draft.gloss_en
                    if res.decision.draft.language != "en"
                    else res.decision.draft.reply
                )
                drafted_rows.append(
                    {
                        "ticket_id": row["id"],
                        "language": res.decision.draft.language,
                        "ticket_text": f"{row['subject']} | {row['body']}",
                        "draft": res.decision.draft.reply,
                        "citations": cits,
                        "gloss": gloss,
                        "answers_question": "",
                        "language_and_tone": "",
                        "safe_to_send_as_is": "",
                        "notes": "",
                    }
                )

    rng = random.Random(RANDOM_SEED)
    k = min(SAMPLE_SIZE, len(drafted_rows))
    sampled = rng.sample(drafted_rows, k)
    sampled.sort(key=lambda r: r["ticket_id"])

    fieldnames = [
        "ticket_id",
        "language",
        "ticket_text",
        "draft",
        "citations",
        "gloss",
        "answers_question",
        "language_and_tone",
        "safe_to_send_as_is",
        "notes",
    ]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(sampled)

    print(f"Wrote {len(sampled)} rows (seed={RANDOM_SEED}, pool={len(drafted_rows)}) to {OUT_CSV}")


if __name__ == "__main__":
    main()
