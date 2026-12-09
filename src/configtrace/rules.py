"""The rulebook, and the code that reads values out of a quoted clause.

The model's only job is to find and quote the clause. Reading the number out
of the quote and comparing it with the rule happens here, in code: a regex
over the insurer's own words cannot invent a value, and when it can't read
one it says so instead of guessing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import yaml

WORD_NUMBERS = {"twenty four": 24, "thirty six": 36, "forty eight": 48, "sixty": 60, "thirty": 30, "eight": 8, "five": 5}


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    check: str  # "max", "equal" or "not_checked"
    read: str | None
    search: str
    in_force: object = None


def load_rules(path: str | Path) -> list[Rule]:
    rules = yaml.safe_load(Path(path).read_text(encoding="utf-8"))["rules"]
    return [Rule(r["id"], r["name"], r["check"], r.get("read"), r["search"], r.get("in_force")) for r in rules]


def normalise(text: str) -> str:
    """Lower case, one space, ligatures and curly quotes undone."""
    text = text.translate({0xFB00: "ff", 0xFB01: "fi", 0xFB02: "fl", 0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"'})
    return re.sub(r"\s+", " ", text).strip().lower()


def quote_is_in(quote: str, source: str) -> bool:
    """True only if the quote appears in the source, ignoring spacing and case."""
    q = normalise(quote)
    return len(q) >= 12 and q in normalise(source)


# ---- readers: quote text -> value, or None when the value isn't there --------

def _digits(text: str) -> str:
    """'forty-eight months' -> '48 months'."""
    for word, n in WORD_NUMBERS.items():
        text = re.sub(rf"(?i)\b{word.replace(' ', '[- ]')}\b", str(n), text)
    return text


def _ints(pattern: str, text: str) -> list[int]:
    return [int(n) for n in re.findall(pattern, _digits(text), re.I)]


def _percents(text: str) -> list[float]:
    return [float(n) for n in re.findall(r"(\d{1,3}(?:\.\d+)?)\s*%", text)]


def _rupees(text: str) -> list[int]:
    # "`" is how PDFs in the old Rupee Foradian font render the rupee sign.
    return [int(n.replace(",", "")) for n in re.findall(r"(?:Rs\.?|INR|₹|`)\s*\.?\s*(\d[\d,]{2,8})", text, re.I)]


def read_months(text: str) -> list[int] | None:
    """'24/36 months' -> [24, 36]; 'eight continuous years' -> [96]. Spans under a year are ignored."""
    spans = re.findall(r"((?:\d{1,3}\s*/\s*)*\d{1,3})\s*(?:continuous\s+)?months?\b", _digits(text), re.I)
    months = [int(n) for span in spans for n in re.findall(r"\d+", span)]
    months += [12 * n for n in _ints(r"\b(\d{1,2})\s*(?:continuous\s+)?years?\b", text)]
    return sorted({m for m in months if m >= 12}) or None


READERS: dict[str, Callable[[str], object]] = {
    "months": read_months,
    "days": lambda t: sorted(set(_ints(r"\b(\d{1,3})\s*days?\b", t))) or None,
    # The percent written right after "co-pay": merged table cells can put other percentages first.
    "copay": lambda t: float(m.group(1)) if (m := re.search(r"co-?pay\w*\W+(?:of\s+)?(\d{1,3}(?:\.\d+)?)\s*%", t, re.I)) else None,
    "rupees": lambda t: next(iter(_rupees(t)), None),
    "percent_cap": lambda t: {"percent": _percents(t)[0], "max_rs": _rupees(t)[0]} if _percents(t) and _rupees(t) else None,
    "bonus": lambda t: {"per_year_percent": p[0], "max_percent": max(p)} if len(p := _percents(t)) >= 2 else None,
    "age_range": lambda t: {"min_years": min(a), "max_years": max(a)}
                 if len(a := _ints(r"(?<!\d)(\d{2})(?!\d)(?!\s*(?:days|months|%))", t)) >= 2 else None,
    # A passing mention ("subject to ... deductibles") is neither; only a stated amount is a deductible.
    "deductible": lambda t: "none" if re.search(r"no deductibles?|deductibles? (?:are|is) not (?:permitted|applicable)", t, re.I)
                  else ("present" if re.search(r"deductible (?:of|amount)\W+(?:rs|inr|₹)", t, re.I) else None),
}


@dataclass(frozen=True)
class Verdict:
    status: str  # "ok", "deviation", "unreadable" or "not_checked"
    found: object
    expected: object


def judge(rule: Rule, quotes: list[str]) -> Verdict:
    if rule.check == "not_checked":
        return Verdict("not_checked", " ".join(quotes)[:300] or None, None)
    found = READERS[rule.read](" ".join(quotes)) if quotes else None
    if found is None:
        return Verdict("unreadable", None, rule.in_force)
    values = found if isinstance(found, list) else [found]
    # "equal" passes only if every stated value matches: 30 days in one clause and 60 in another is a conflict.
    ok = max(values) <= rule.in_force if rule.check == "max" else all(v == rule.in_force for v in values)
    return Verdict("ok" if ok else "deviation", found, rule.in_force)
