"""Retrieval recall@k: does the clause that states each rule's value reach the agent?

A clause "answers" a rule when it matches that rule's pattern below: the
topic and a value close together, written by hand from reading the wordings.
Pairs where no clause in the document answers are reported, not scored.

    python evals/retrieval.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from configtrace.ingest import read_jsonl  # noqa: E402
from configtrace.retrieve import Index  # noqa: E402
from configtrace.rules import load_rules, normalise  # noqa: E402

MONEY = r"(?:rs|inr|₹|`)"  # "`" is the rupee sign in the old Rupee Foradian font
ANSWERS = {
    "ped_waiting_months": r"(?:pre-existing|ped).{0,250}?expiry of \d+",
    "specific_waiting_months": r"specific waiting period.{0,300}?\d+(?:/\d+)? ?months",
    "moratorium_months": r"completion of \w+ continuous (?:months|years)",
    "room_rent": rf"room.{{0,120}}?\d+ ?%.{{0,80}}?{MONEY}",
    "icu": rf"(?:icu|intensive care).{{0,120}}?\d+ ?%.{{0,80}}?{MONEY}",
    "cataract": rf"cataract.{{0,200}}?\d+ ?%.{{0,80}}?{MONEY}",
    "copay_percent": r"co-?pay.{0,150}?\d+ ?%",
    "pre_hospitalisation_days": r"pre[- ]?hospitali[sz]ation.{0,150}?\d+ ?days",
    "post_hospitalisation_days": r"post[- ]?hospitali[sz]ation.{0,150}?\d+ ?days",
    "ambulance_rs": rf"ambulance.{{0,100}}?{MONEY}\W{{0,3}}\d[\d,]*",
    "cumulative_bonus": r"cumulative bonus.{0,250}?\d+ ?%",
    "entry_age": r"entry age.{0,150}?\d{2}",
    "deductible": r"deductible",
}


def recall(ks=(3, 6, 10)):
    rules = [r for r in load_rules(ROOT / "data" / "rulebook.yaml") if r.id in ANSWERS]
    hits, scored, unanswerable = {k: 0 for k in ks}, 0, []
    for path in sorted((ROOT / "data" / "clauses").glob("*.jsonl")):
        index = Index(read_jsonl(path))
        for rule in rules:
            answers = {c.id for c in index.chunks if re.search(ANSWERS[rule.id], normalise(c.text))}
            if not answers:
                unanswerable.append(f"{path.stem}: {rule.id}")
                continue
            scored += 1
            ranked = [c.id for c in index.search(rule.search, max(ks))]
            for k in ks:
                hits[k] += bool(answers & set(ranked[:k]))
    return {k: hits[k] / scored for k in ks}, scored, unanswerable


if __name__ == "__main__":
    scores, scored, unanswerable = recall()
    print(f"{scored} answerable (document, rule) pairs")
    print("  ".join(f"recall@{k}: {v:.0%}" for k, v in scores.items()))
    print("no answering clause:", *unanswerable, sep="\n  ")
    out = ROOT / "evals" / "results" / "retrieval.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"pairs": scored, "recall_at_k": scores, "unanswerable": unanswerable}, indent=1), encoding="utf-8")
    sys.exit(0 if scores[6] == 1.0 else "FAIL: recall@6 below 100%; the agent reads the top 6 clauses")
