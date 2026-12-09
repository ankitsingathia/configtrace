"""The audit agent, one run per (document, rule):

    retrieve -> extract -> verify --quotes fail, retries left--> extract
                                 \\-> judge -> END

The model only quotes. `verify` drops any quote that is not word for word in
the clause it cites and asks again with that feedback; `judge` reads and
compares the value in code (rules.judge). Anything not "ok" is flagged for a
person to review, with the quotes and pages to check it against.
"""
from __future__ import annotations

from typing import TypedDict

from langchain_core.runnables import Runnable
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from .ingest import Chunk
from .retrieve import Index
from .rules import READERS, Rule, Verdict, judge, quote_is_in

PROMPT = """You are checking an Indian health insurance policy wording against one IRDAI rule.

Rule: {rule}
(You are not told the required value on purpose: quote what the wording says, whatever it is.)

Copy, word for word, every sentence, heading or list line in the clauses below that states this
term for this policy. Lists often carry their own values in sub-headings (for example
"ii. 48 Months waiting period"): quote each such sub-heading separately, even when it
contradicts the sentence above it. Do not paraphrase or add anything. If no clause states it,
return no quotes.
{feedback}
{clauses}"""


class Quote(BaseModel):
    chunk_id: str = Field(description="id of the clause the words are copied from")
    text: str = Field(description="the words exactly as written in that clause")


class Quotes(BaseModel):
    quotes: list[Quote]


class State(TypedDict, total=False):
    rule: Rule
    index: Index
    clauses: list[Chunk]
    quotes: list[Quote]
    rejected: list[Quote]
    attempts: int
    verdict: Verdict


def build_agent(llm: Runnable, k: int = 6, max_attempts: int = 2):
    """`llm` is a chat model already bound to the `Quotes` schema (see audit.make_llm)."""

    def retrieve(state: State) -> State:
        return {"clauses": state["index"].search(state["rule"].search, k), "attempts": 0, "rejected": []}

    def extract(state: State) -> State:
        clauses = "\n\n".join(f"[{c.id}] (page {c.page_start}) {c.text}" for c in state["clauses"])
        feedback = ("These quotes were not found word for word in the clause they cite; copy exactly:\n"
                    + "\n".join(f"- [{q.chunk_id}] {q.text}" for q in state["rejected"])) if state["rejected"] else ""
        result: Quotes = llm.invoke(PROMPT.format(rule=state["rule"].name, feedback=feedback, clauses=clauses))
        return {"quotes": result.quotes, "attempts": state["attempts"] + 1}

    def verify(state: State) -> State:
        text = {c.id: c.text for c in state["clauses"]}
        good = [q for q in state["quotes"] if quote_is_in(q.text, text.get(q.chunk_id, ""))]
        return {"quotes": good, "rejected": [q for q in state["quotes"] if q not in good]}

    def retry_or_judge(state: State) -> str:
        return "extract" if state["rejected"] and state["attempts"] < max_attempts else "judge"

    def decide(state: State) -> State:
        return {"verdict": judge(state["rule"], [q.text for q in state["quotes"]])}

    graph = StateGraph(State)
    graph.add_node("retrieve", retrieve)
    graph.add_node("extract", extract)
    graph.add_node("verify", verify)
    graph.add_node("judge", decide)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "extract")
    graph.add_edge("extract", "verify")
    graph.add_conditional_edges("verify", retry_or_judge, ["extract", "judge"])
    graph.add_edge("judge", END)
    return graph.compile()


def unquoted_values(state: State) -> list:
    """For "at most N" rules: values in the cited clauses that the model left out of its quotes.

    The quote check catches invented words; this catches omitted ones, such as a
    stale "48 Months" sub-heading under an updated "24/36 months" sentence.
    """
    if state["rule"].check != "max" or not state["quotes"]:
        return []
    cited = {q.chunk_id for q in state["quotes"]}
    in_clauses = READERS[state["rule"].read](" ".join(c.text for c in state["clauses"] if c.id in cited)) or []
    return sorted(set(in_clauses) - set(state["verdict"].found or []))


def finding(doc: str, state: State) -> dict:
    """One output row: the verdict plus the evidence a reviewer needs."""
    v, pages = state["verdict"], {c.id: (c.label, c.page_start, c.page_end) for c in state["clauses"]}
    unquoted = unquoted_values(state)
    return {
        "doc": doc, "rule": state["rule"].id, "status": v.status, "found": v.found, "expected": v.expected,
        "unquoted": unquoted, "needs_review": v.status in ("deviation", "unreadable") or bool(unquoted),
        "quotes": [{"text": q.text, "clause": pages[q.chunk_id][0], "pages": pages[q.chunk_id][1:]} for q in state["quotes"]],
        "rejected_quotes": len(state["rejected"]), "attempts": state["attempts"],
    }
