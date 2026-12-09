from configtrace.ingest import (
    clauses_in_order,
    MAX_CHARS, CLAUSE_LINE, count_numbered_lines, split_by_block, split_by_clause,
)


def test_clause_line_matches_policy_numbering():
    assert CLAUSE_LINE.match("6.3. Specific Waiting Period: (Code- Excl02)").group(1) == "6.3"
    assert CLAUSE_LINE.match("3.35 Pre-Existing Disease (PED)").group(1) == "3.35"
    assert CLAUSE_LINE.match("  7 EXCLUSIONS").group(1) == "7"
    assert CLAUSE_LINE.match("Rs. 5000 per day") is None


def test_each_clause_keeps_its_number_and_pages():
    pages = [
        "6.1. Pre-Existing Diseases (Code- Excl01)\na) Expenses related to the treatment of a pre-existing Disease (PED) "
        "shall be excluded until the expiry of 36 months of continuous coverage.",
        "continued on the next page with more words about portability and enhancement of the sum insured.\n"
        "6.2. First Thirty Days Waiting Period (Code- Excl03)\nExpenses related to the treatment of any illness "
        "within 30 days from the first policy commencement date shall be excluded.",
    ]
    chunks = split_by_clause("demo", pages)
    by_label = {c.label: c for c in chunks}
    assert by_label["6.1"].page_start == 1 and by_label["6.1"].page_end == 2
    assert "36 months" in by_label["6.1"].text and "portability" in by_label["6.1"].text
    assert by_label["6.2"].page_start == 2 and "30 days" in by_label["6.2"].text


def test_short_list_items_are_merged_not_split():
    pages = ["6.3. Specific Waiting Period: listed conditions are excluded until the expiry of 24/36 months "
             "of continuous coverage after the date of inception of the first policy.\n1. Hernia\n2. Hydrocele\n3. Gout"]
    chunks = split_by_clause("demo", pages)
    assert len(chunks) == 1 and "Hydrocele" in chunks[0].text


def test_long_clauses_are_split_and_ids_stay_unique():
    sentence = "This is a sentence about hospitalisation expenses and limits. "
    pages = ["10.1 Coverage\n" + sentence * 120]
    chunks = split_by_clause("demo", pages)
    assert len(chunks) > 1 and all(len(c.text) <= MAX_CHARS for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)


def test_unnumbered_tables_fall_back_to_blocks_with_pages():
    blocks = [(1, "Room Rent"), (1, "2% of SI, max Rs 5000 per day"), (2, "Co-payment"), (2, "5% on all claims")]
    chunks = split_by_block("cis", blocks)
    assert [c.page_start for c in chunks] == [1, 2]
    assert "Rs 5000" in chunks[0].text and chunks[0].method == "block"


def test_spacing_is_normalised():
    pages = ["6.3. Specific Waiting Period: excluded until the expiry of 24/36 months of continuous coverage after "
             "inception.\nii.  48  Months waiting period\n1. Treatment for joint replacement"]
    assert "ii. 48 Months waiting period" in split_by_clause("demo", pages)[0].text


def test_count_numbered_lines():
    assert count_numbered_lines(["1. one thing\ntext\n2.1 another"]) == 2


def test_reading_order_is_judged_by_clause_numbers():
    scrambled = ["3.21. Hospitalisation\n3.16. Disclosure\n3.17. Emergency care"]
    in_order = ["3.16. Disclosure\n3.17. Emergency care\n3.21. Hospitalisation"]
    assert clauses_in_order(in_order) == 2 and clauses_in_order(scrambled) == 1
