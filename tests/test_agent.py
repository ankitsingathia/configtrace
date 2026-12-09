"""The agent's control flow, with a scripted model in place of Gemini."""
from pathlib import Path

from langchain_core.runnables import RunnableLambda

from configtrace.agent import Quote, Quotes, build_agent, finding
from configtrace.ingest import Chunk
from configtrace.retrieve import Index
from configtrace.rules import load_rules

RULES = {r.id: r for r in load_rules(Path(__file__).resolve().parents[1] / "data" / "rulebook.yaml")}
CLAUSE = Chunk("c1", "demo", "6.3", 8, 9, "6.3. Specific Waiting Period: excluded until the expiry of 24/36 months "
               "of continuous coverage. ii. 48 Months waiting period 1. Treatment for joint replacement", "clause")
INDEX = Index([CLAUSE, Chunk("c2", "demo", "4.3", 5, 5, "4.3. Cataract treatment up to 25% of sum insured", "clause")])


def scripted(*replies):
    calls = iter(replies)
    return RunnableLambda(lambda prompt: Quotes(quotes=[Quote(chunk_id="c1", text=t) for t in next(calls)]))


def run(llm):
    return build_agent(llm, k=2).invoke({"rule": RULES["specific_waiting_months"], "index": INDEX})


def test_stale_value_in_the_clause_is_a_deviation():
    state = run(scripted(["expiry of 24/36 months of continuous coverage", "ii. 48 Months waiting period"]))
    row = finding("demo", state)
    assert (row["status"], row["found"], row["needs_review"]) == ("deviation", [24, 36, 48], True)
    assert row["quotes"][1]["clause"] == "6.3" and row["quotes"][1]["pages"] == (8, 9)


def test_invented_quote_is_rejected_then_retried():
    state = run(scripted(["expiry of 24/36 months of continuous coverage", "ii. 36 Months waiting period"],
                         ["expiry of 24/36 months of continuous coverage", "ii. 48 Months waiting period"]))
    assert state["attempts"] == 2 and state["verdict"].found == [24, 36, 48]


def test_gives_up_after_max_attempts_and_flags_for_review():
    state = run(scripted(["made up text that is not there"], ["still made up text"]))
    assert state["attempts"] == 2 and state["verdict"].status == "unreadable"


def test_value_left_out_of_the_quotes_is_flagged():
    row = finding("demo", run(scripted(["expiry of 24/36 months of continuous coverage"])))
    assert (row["status"], row["unquoted"], row["needs_review"]) == ("ok", [48], True)
