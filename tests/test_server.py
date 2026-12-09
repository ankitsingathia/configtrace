"""The MCP server, exercised through a real MCP client over the protocol (no model calls)."""
import asyncio

import pytest
from mcp.client import Client

from configtrace.server import list_documents, server

DOC = "iffcotokio_arogya_sanjeevani_wording"
pytestmark = pytest.mark.skipif(DOC not in list_documents(), reason="clause files not built")


def call(tool, args):
    async def go():
        async with Client(server) as client:
            return await client.call_tool(tool, args)
    return asyncio.run(go())


def test_tools_are_listed():
    async def go():
        async with Client(server) as client:
            return {t.name for t in (await client.list_tools()).tools}
    assert asyncio.run(go()) == {"list_documents", "list_rules", "search_clauses", "audit"}


def test_search_returns_the_clause_with_its_pages():
    result = call("search_clauses", {"document": DOC, "query": "moratorium sixty continuous months", "k": 1})
    clause = result.structured_content["result"][0]
    assert not result.is_error and "moratorium" in clause["text"].lower() and clause["page_start"] > 0


def test_only_known_documents_and_rules_are_accepted():
    assert call("search_clauses", {"document": "../../.env", "query": "x"}).is_error
    assert call("audit", {"document": DOC, "rule_ids": ["no_such_rule"]}).is_error
