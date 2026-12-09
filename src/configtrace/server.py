"""MCP server: lets any MCP client (a desktop assistant, an IDE agent) use ConfigTrace as tools.

    configtrace-mcp                     # stdio, for local MCP clients

Tools reuse the same rulebook, search and agent as the CLI; nothing here
re-implements them.
"""
from __future__ import annotations

from dataclasses import asdict
from functools import cache

from mcp.server.mcpserver import MCPServer

from .agent import build_agent
from .audit import CLAUSES, ROOT, audit_document, load_env, make_llm
from .ingest import read_jsonl
from .retrieve import Index
from .rules import load_rules

server = MCPServer("configtrace", instructions=(
    "Audits Indian health insurance policy wordings (Arogya Sanjeevani) against IRDAI rules. "
    "Every finding cites the insurer's clause, page and exact words; values are compared in code, not by the model."))


@cache
def _rules():
    return {r.id: r for r in load_rules(ROOT / "data" / "rulebook.yaml")}


@cache
def _chunks(document: str):
    if document not in list_documents():
        raise ValueError(f"unknown document {document!r}; call list_documents")
    return read_jsonl(CLAUSES / f"{document}.jsonl")


@server.tool()
def list_documents() -> list[str]:
    """Policy wordings available to audit."""
    return sorted(p.stem for p in CLAUSES.glob("*.jsonl"))


@server.tool()
def list_rules() -> list[dict]:
    """The IRDAI rules each wording is checked against, with the value in force."""
    return [{"id": r.id, "name": r.name, "check": r.check, "in_force": r.in_force} for r in _rules().values()]


@server.tool()
def search_clauses(document: str, query: str, k: int = 6) -> list[dict]:
    """Clauses of one wording that best match a query (BM25), with clause number and pages."""
    return [asdict(c) for c in Index(_chunks(document)).search(query, min(k, 20))]


@server.tool()
def audit(document: str, rule_ids: list[str] | None = None) -> list[dict]:
    """Checks a wording against the rules (all, or the ids given). Calls Gemini once or twice per rule.

    Each result: status (ok / deviation / unreadable / not_checked), the value found, the value
    in force, the verified quotes with clause and pages, and whether a person should review it.
    """
    unknown = set(rule_ids or []) - _rules().keys()
    if unknown:
        raise ValueError(f"unknown rule ids {sorted(unknown)}; call list_rules")
    rules = [r for r in _rules().values() if not rule_ids or r.id in rule_ids]
    return audit_document(document, _chunks(document), _agent(), rules)


@cache
def _agent():
    load_env(ROOT / ".env")
    return build_agent(make_llm())


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
