"""Keyword baseline, no AI: finds wording that still carries a 2020 value the
2024 rules replaced (48-month waiting periods, an eight-year moratorium).

This is the yardstick for the agent. It is fast and cheap but blind to
meaning: it flags any "48 months" wherever it appears and cannot tell a stale
waiting period from, say, an unrelated 48-month figure. Every hit is printed
with its clause and page so a person can judge it.

    python evals/baseline_scan.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from configtrace.ingest import read_jsonl  # noqa: E402

PATTERNS = {
    "48-month waiting period (2024 cap is 36)": re.compile(r"\b(48|forty[- ]eight)\s*\(?\d*\)?\s*months?", re.I),
    "8-year moratorium (2024 rule is 60 months)": re.compile(r"\beight\s+(continuous\s+)?years|\b8\s+(continuous\s+)?years", re.I),
}


def scan(clause_dir: Path) -> list[dict]:
    hits = []
    for path in sorted(clause_dir.glob("*.jsonl")):
        for chunk in read_jsonl(path):
            for rule, pattern in PATTERNS.items():
                for match in pattern.finditer(chunk.text):
                    start = max(0, match.start() - 140)
                    hits.append({
                        "doc": chunk.doc, "rule": rule, "clause": chunk.label,
                        "pages": f"{chunk.page_start}-{chunk.page_end}",
                        "context": chunk.text[start: match.end() + 120],
                    })
    return hits


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    clause_dir = Path(__file__).resolve().parents[1] / "data" / "clauses"
    docs = sorted(p.stem for p in clause_dir.glob("*.jsonl"))
    hits = scan(clause_dir)
    flagged = {h["doc"] for h in hits}
    for doc in docs:
        print(f"{'FLAG' if doc in flagged else 'ok  '}  {doc}")
    for h in hits:
        print(f"\n[{h['doc']}] clause {h['clause']}, pages {h['pages']}: {h['rule']}\n  ...{h['context']}...")
