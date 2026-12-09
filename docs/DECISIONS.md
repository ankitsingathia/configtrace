# Design decisions

Each decision records what was chosen, why, and the evidence. Where the
evidence was a failure, the failure is described.

## 1. The model quotes; code reads and compares

The model returns only quotes plus the clause id each came from. Numbers are
read out of those quotes by regex (`rules.READERS`) and compared with the
rulebook in code (`rules.judge`). A model can misread "24/36" or invent a
figure; a regex over the insurer's own words cannot invent one, and when it
cannot read a value it reports `unreadable` instead of guessing.

## 2. Every quote is checked word for word

`agent.verify` drops any quote that is not in the clause it cites (spacing,
case, ligatures and curly quotes ignored) and asks again, listing the rejected
quotes. After two attempts the rule is reported as `unreadable` and flagged
for a person. Tested in `tests/test_agent.py` with a scripted model.

## 3. Omissions are checked too, not just inventions

First live run: on IFFCO's clause 6.3 the model quoted "24/36 months" and left
out the sub-heading "ii. 48 Months waiting period" in the same clause, so the
audit said `ok`. A better prompt fixed that run, but a prompt is not a
guarantee. For "at most N" rules, `agent.unquoted_values` now reads every
duration in the cited clauses; any value the quotes left out sends the result
to review.

## 4. The model is never told the required value

With "(in force: 36)" in the prompt, the model returned no quotes at all for
Liberty's and SBI's 48-month clauses: it skipped text that contradicted the
value it was told. Removing the value fixed all six of those results. The
model extracts blind; only code knows the rule.

## 5. BM25 only, no embeddings

Measured with `evals/retrieval.py`: the clause stating each rule's value
reaches the agent in 99% of 88 answerable (document, rule) pairs at k=3 and
100% at k=6. The agent uses k=6. Embeddings would add an API dependency and a
cost with nothing to gain on this data. Revisit if recall drops on new
insurers.

## 6. Clause splitting with a block fallback

Wordings are split at their own clause numbers (6.1, 6.3 ...) so a finding
cites the clause an insurer would recognise. Table-style documents (Bajaj,
Tata) have too few numbered lines and fall back to PDF text blocks. Known
limit: Liberty's two-column layout interleaves columns, so some clause labels
there are wrong; the quotes and page numbers are still right.

## 7. Rules live in YAML, not code

Each rule in `data/rulebook.yaml` names its source, page, exact IRDAI quote,
the reader that extracts its value and the words retrieval searches for.
Adding a rule is a YAML edit, plus a reader only for a new kind of value.

## 8. Real PDF quirks handled in the readers, each with a test

- SBI's wording prints the rupee sign in the old Rupee Foradian font, which
  extracts as a backtick ("`5000/-").
- Tata's table merges columns, so its co-pay line starts with the cataract
  "25%". The co-pay reader takes the percent written right after "co-pay".
- "65years" with no space, and durations written as words ("five continuous
  years").
