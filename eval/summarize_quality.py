"""Summarize manual human ratings from eval/quality_sample.csv.

Usage:
    python eval/summarize_quality.py
"""

from collections import Counter
import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "eval" / "quality_sample.csv"
CRITERIA = ["answers_question", "language_and_tone", "safe_to_send_as_is"]


def main() -> None:
    if not CSV_PATH.exists():
        print(f"Missing {CSV_PATH}")
        return

    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    print(f"Quality Sample Summary ({len(rows)} sampled drafts in {CSV_PATH.name})")
    print("-" * 60)
    for col in CRITERIA:
        rated = [r[col].strip().lower() for r in rows if (r.get(col) or "").strip()]
        n = len(rated)
        if n == 0:
            print(f"{col}: 0/{len(rows)} rated (unrated template ready for human review)")
            continue
        counts = Counter(rated)
        parts = [f"{val}={cnt}/{n} ({cnt / n * 100:.1f}%)" for val, cnt in sorted(counts.items())]
        print(f"{col} (n={n}/{len(rows)}): {', '.join(parts)}")


if __name__ == "__main__":
    main()
