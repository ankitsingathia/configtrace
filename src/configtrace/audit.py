"""Audit policy wordings against the rulebook.

    configtrace-audit                                  # every document in data/clauses
    configtrace-audit iffcotokio_arogya_sanjeevani_wording

Writes one JSON line per rule to reports/audit/<document>.jsonl, so documents
can be re-run one at a time or in parallel. Settings come from the environment
or .env: GEMINI_API_KEY (required), CONFIGTRACE_MODEL, CONFIGTRACE_CONCURRENCY,
and LANGSMITH_TRACING=true with LANGSMITH_API_KEY to trace every model call.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_google_genai import ChatGoogleGenerativeAI

from .agent import Quotes, build_agent, finding
from .ingest import Chunk, read_jsonl
from .retrieve import Index
from .rules import load_rules

ROOT = Path(__file__).resolve().parents[2]
CLAUSES, REPORTS = ROOT / "data" / "clauses", ROOT / "reports" / "audit"


def make_llm():
    model = os.environ.get("CONFIGTRACE_MODEL", "gemini-2.5-flash")
    # Pace requests under the per-minute quota (free tier: 15) rather than retrying after a 429.
    # One retry layer only (the client's own backoff), so a spent daily quota fails in seconds, not minutes.
    rpm = float(os.environ.get("CONFIGTRACE_RPM", "12"))
    limiter = InMemoryRateLimiter(requests_per_second=rpm / 60, max_bucket_size=1)
    return ChatGoogleGenerativeAI(model=model, max_retries=3, timeout=60, rate_limiter=limiter).with_structured_output(Quotes)


def audit_document(doc: str, chunks: list[Chunk], agent, rules, concurrency: int = 4) -> list[dict]:
    index = Index(chunks)
    states = agent.batch([{"rule": r, "index": index} for r in rules], {"max_concurrency": concurrency})
    return [finding(doc, s) for s in states]


def load_env(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


def cli(argv: list[str] | None = None) -> None:
    load_env(ROOT / ".env")
    docs = (sys.argv[1:] if argv is None else argv) or sorted(p.stem for p in CLAUSES.glob("*.jsonl"))
    agent, rules = build_agent(make_llm()), load_rules(ROOT / "data" / "rulebook.yaml")
    REPORTS.mkdir(parents=True, exist_ok=True)
    for doc in docs:
        rows = audit_document(doc, read_jsonl(CLAUSES / f"{doc}.jsonl"), agent, rules, int(os.environ.get("CONFIGTRACE_CONCURRENCY", "4")))
        (REPORTS / f"{doc}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        flagged = [r for r in rows if r["needs_review"]]
        print(f"{doc}: {len(flagged)} of {len(rows)} need review")
        for r in flagged:
            print(f"  {r['status']:<11} {r['rule']:<26} found={r['found']} expected={r['expected']}")


if __name__ == "__main__":
    cli()
