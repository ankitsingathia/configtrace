"""Builds the one JSON file the web page reads: rules, documents, findings, eval results.

    python -m configtrace.export

The site is static on purpose: audits run here, with the API key, and the
page only shows their results.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import yaml

from .audit import REPORTS, ROOT

OUT = ROOT / "web" / "src" / "audit.json"


def _yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / "data" / name).read_text(encoding="utf-8"))


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def build() -> dict:
    book, sources = _yaml("rulebook.yaml"), _yaml("sources.yaml")
    documents = [{"id": Path(s["file"]).stem, "insurer": s["insurer"], "kind": s["kind"], "url": s["url"],
                  "note": s.get("note")}
                 for s in sources["insurers"]]
    findings = [json.loads(line) for d in documents if (REPORTS / f"{d['id']}.jsonl").exists()
                for line in (REPORTS / f"{d['id']}.jsonl").read_text(encoding="utf-8").splitlines()]
    return {
        "generated": date.today().isoformat(),
        "sources": book["sources"],
        "rules": book["rules"],
        "documents": documents,
        "findings": findings,
        "evals": {name: _json(ROOT / "evals" / "results" / f"{name}.json") for name in ("retrieval", "planted")},
    }


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = build()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"{len(data['findings'])} findings from {len({f['doc'] for f in data['findings']})} documents -> {OUT}")
