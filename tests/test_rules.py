from pathlib import Path

import pytest

from configtrace.rules import READERS, judge, load_rules, quote_is_in

RULES = {r.id: r for r in load_rules(Path(__file__).resolve().parents[1] / "data" / "rulebook.yaml")}


def test_every_checked_rule_has_a_reader():
    assert all(r.read in READERS for r in RULES.values() if r.check != "not_checked")


def test_quote_check_ignores_spacing_but_not_words():
    source = "excluded until the expiry of 36  months of continuous\ncoverage after the date of inception"
    assert quote_is_in("expiry of 36 months of continuous coverage", source)
    assert not quote_is_in("expiry of 48 months of continuous coverage", source)
    assert not quote_is_in("36 months", source)  # too short to prove anything


@pytest.mark.parametrize("reader, text, value", [
    ("months", "excluded until the expiry of 24/36 months of continuous coverage", [24, 36]),
    ("months", "After completion of eight continuous years under this policy", [96]),
    ("months", "within 30 days ... sixty continuous months", [60]),
    ("months", "After completion of five continuous years of coverage", [60]),
    ("days", "for a period of 30 days prior to the date of hospitalisation", [30]),
    ("percent_cap", "up to 2% of the Sum insured subject to maximum of Rs.5000/- per day", {"percent": 2, "max_rs": 5000}),
    ("percent_cap", "up to 5% of sum insured subject to maximum of Rs .10,000/- per day", {"percent": 5, "max_rs": 10000}),
    ("rupees", "road ambulance subject to a maximum of ₹ 2,000 per hospitalisation", 2000),
    ("bonus", "increased by 5% for each claim free year, maximum of 50% of the sum insured", {"per_year_percent": 5, "max_percent": 50}),
    ("bonus", "5% increase for every claim free year. Maximum up to 50%. Alternatively a 1% discount", {"per_year_percent": 5, "max_percent": 50}),
    ("age_range", "Minimum entry age shall be 18 years and maximum age at entry shall be 65", {"min_years": 18, "max_years": 65}),
    ("age_range", "between the age of 18 years and 65years, as Proposer", {"min_years": 18, "max_years": 65}),
    ("deductible", "No deductibles are permitted in this product.", "none"),
    ("deductible", "subject to all limits, sub limits, co-payments, deductibles as per the policy contract", None),
    ("copay", "the insured will bear a co-payment", None),
    ("copay", "Cataract - Up to 25% of Sum Insured. Co-Payment: Co-Payment of 5% on each and every claim", 5),
    ("rupees", "subject to a maximum of `2000/- per hospitalisation", 2000),
])
def test_readers(reader, text, value):
    assert READERS[reader](text) == value


def test_judging():
    assert judge(RULES["ped_waiting_months"], ["until the expiry of 36 months of continuous coverage"]).status == "ok"
    assert judge(RULES["moratorium_months"], ["After completion of eight continuous years"]).status == "deviation"
    # The IFFCO pattern: an updated opening line and a stale sub-heading in the same clause.
    v = judge(RULES["specific_waiting_months"], ["until the expiry of 24/36 months", "ii. 48 Months waiting period"])
    assert (v.status, v.found) == ("deviation", [24, 36, 48])
    assert judge(RULES["room_rent"], ["up to 1% of the Sum insured subject to maximum of Rs.5000/- per day"]).status == "deviation"
    assert judge(RULES["copay_percent"], []).status == "unreadable"
    # Found by the planted-error eval: two clauses say 30 days, the summary table says 60.
    v = judge(RULES["post_hospitalisation_days"], ["for a fixed period of 30 days", "Post For 60 days from the date of discharge"])
    assert (v.status, v.found) == ("deviation", [30, 60])
    assert judge(RULES["sum_insured_range"], ["Rs 50,000 to Rs 10 lakh"]).status == "not_checked"
