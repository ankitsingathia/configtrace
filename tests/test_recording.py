import pytest
from langchain_core.runnables import RunnableLambda

from configtrace.agent import Quote, Quotes
from configtrace.recording import recorded

ANSWER = Quotes(quotes=[Quote(chunk_id="c1", text="Co-payment of 5% on each claim")])


def test_records_once_then_replays_without_the_model(tmp_path):
    calls = []
    live = RunnableLambda(lambda p: calls.append(p) or ANSWER)
    path = tmp_path / "rec.json"
    assert recorded(path, live).invoke("prompt") == ANSWER
    assert recorded(path).invoke("prompt") == ANSWER  # fresh load, no live model
    assert len(calls) == 1


def test_unrecorded_prompt_without_a_model_fails_loudly(tmp_path):
    with pytest.raises(LookupError):
        recorded(tmp_path / "rec.json").invoke("never seen")
