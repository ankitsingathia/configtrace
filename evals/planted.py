"""Planted errors: can the agent catch a wrong value it has never seen?

For each up-to-date wording, every clause that states a rule's value (found
with the patterns in retrieval.py) gets a wrong value written in, e.g. room
rent "2%" -> "1%". The agent audits the clean and the planted copy:

  detected     planted rules reported as a deviation
  reviewed     planted rules sent to a person in any form (must be all)
  false alarm  clean rules reported as a deviation (must be none)

The run fails if a planted error reaches no person or a clean rule is
flagged: the system's promise is that nothing wrong passes unreviewed, while
a left-out value goes to review rather than being called a deviation.

Only rules the agent reads as "ok" on the clean copy are planted, so every
miss is the agent's, not the document's. Model answers are recorded in
evals/recordings/, so a re-run replays them; set GEMINI_API_KEY to record new ones.

    python evals/planted.py
"""
import dataclasses
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from configtrace.agent import build_agent  # noqa: E402
from configtrace.audit import CLAUSES, audit_document, load_env, make_llm  # noqa: E402
from configtrace.ingest import read_jsonl  # noqa: E402
from configtrace.recording import recorded  # noqa: E402
from configtrace.rules import load_rules  # noqa: E402
from retrieval import ANSWERS, MONEY  # noqa: E402

DOCS = ["godigit_arogya_sanjeevani_wording", "sbigeneral_arogya_sanjeevani_wording", "iffcotokio_arogya_sanjeevani_wording",
        "bajajallianz_arogya_sanjeevani_wording", "tataaig_arogya_sanjeevani_cis"]

# Deviations already in the published wording (docs/AUDIT_LOG.md), not false alarms.
REAL_FINDINGS = {("iffcotokio_arogya_sanjeevani_wording", "specific_waiting_months")}

# rule -> (the value inside the stating clause, the wrong value written in its place)
PLANTS = {
    "ped_waiting_months": (r"expiry of \d+", "expiry of 48"),
    "specific_waiting_months": (r"\d+(?:/\d+)? ?months", "24/48 months"),
    "moratorium_months": (r"completion of \w+ continuous (?:months|years)", "completion of eight continuous years"),
    "room_rent": (r"\d+ ?%", "1%"),
    "icu": (r"\d+ ?%", "2%"),
    "cataract": (r"\d+ ?%", "20%"),
    "copay_percent": (r"(co-?pay\w*\W+(?:of )?)\d+ ?%", r"\g<1>10%"),
    "pre_hospitalisation_days": (r"\d+ ?days", "15 days"),
    "post_hospitalisation_days": (r"\d+ ?days", "30 days"),
    "ambulance_rs": (rf"{MONEY}\.? ?\.? ?\d[\d,]*", "Rs.1000"),
    "cumulative_bonus": (r"\d+ ?%", "10%"),
}


def plant(chunks, rule_id):
    """Copies of the chunks with the wrong value written into every clause stating the rule."""
    value, wrong = PLANTS[rule_id]
    out, changed = [], 0
    for c in chunks:
        text = re.sub(ANSWERS[rule_id], lambda m: re.sub(value, wrong, m.group(), count=1, flags=re.I), c.text, flags=re.I)
        changed += text != c.text
        out.append(dataclasses.replace(c, text=text))
    return out, changed


def main():
    load_env(ROOT / ".env")
    live = make_llm() if os.environ.get("GEMINI_API_KEY") else None
    agent = build_agent(recorded(ROOT / "evals" / "recordings" / "gemini-2.5-flash.json", live))
    rules = {r.id: r for r in load_rules(ROOT / "data" / "rulebook.yaml")}
    planted = [r for r in rules.values() if r.id in PLANTS]
    results, false_alarms = [], []

    for doc in DOCS:
        chunks = read_jsonl(CLAUSES / f"{doc}.jsonl")
        clean = {r["rule"]: r for r in audit_document(doc, chunks, agent, planted)}
        false_alarms += [f"{doc}: {k} found={r['found']}" for k, r in clean.items()
                         if r["status"] == "deviation" and (doc, k) not in REAL_FINDINGS]
        for rule_id, row in clean.items():
            if row["status"] != "ok":
                continue
            copy, changed = plant(chunks, rule_id)
            if not changed:
                continue
            got = audit_document(doc, copy, agent, [rules[rule_id]])[0]
            results.append({"doc": doc, "rule": rule_id, "clauses_changed": changed,
                            "status": got["status"], "found": got["found"], "flagged": got["needs_review"]})

    detected = [r for r in results if r["status"] == "deviation"]
    out = ROOT / "evals" / "results" / "planted.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"results": results, "clean_deviations": false_alarms}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"planted {len(results)} errors in {len(DOCS)} documents")
    print(f"detected as deviation: {len(detected)}/{len(results)}"
          f"  (flagged for review in any form: {sum(r['flagged'] for r in results)}/{len(results)})")
    print("missed:", *[f"{r['doc']}: {r['rule']} -> {r['status']} {r['found']}" for r in results if r not in detected], sep="\n  ")
    print("false alarms on clean copies:", *false_alarms, sep="\n  ")
    unreviewed = [r for r in results if not r["flagged"]]
    sys.exit(0 if not unreviewed and not false_alarms else "FAIL: a planted error reached no reviewer, or a clean rule was flagged")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
