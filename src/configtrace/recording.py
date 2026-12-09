"""Saves model answers by prompt so evals and CI replay them without API calls.

A prompt seen before is answered from the file. A new prompt goes to the live
model when one is given; with none (CI, no key) it fails loudly instead of
silently changing what is being measured.
"""
from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path

from langchain_core.runnables import Runnable, RunnableLambda

from .agent import Quotes


def recorded(path: Path, live: Runnable | None = None) -> Runnable:
    store = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    lock = threading.Lock()

    def answer(prompt: str) -> Quotes:
        key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:20]
        if key not in store:
            if live is None:
                raise LookupError(f"no recorded answer for prompt {key}; re-run with GEMINI_API_KEY set to record it")
            result = live.invoke(prompt).model_dump()
            with lock:
                store[key] = result
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(store, indent=1, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        return Quotes.model_validate(store[key])

    return RunnableLambda(answer)
