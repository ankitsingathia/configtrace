# ConfigTrace

Checks Indian health insurance policy wordings against the regulator's rules
and cites the exact clause behind every finding.

**Live audit:** https://configtrace.onrender.com

## What it found

In 2024 IRDAI cut the longest waiting periods for health policies from 48
months to 36 and the moratorium from eight years to five (60 months).
Existing products had to comply by 30 September 2024 while keeping their old
UIN, so a product's UIN says nothing about whether its wording was updated.

ConfigTrace read the Arogya Sanjeevani wordings that six insurers publish:

| Insurer | Document | Result |
|---|---|---|
| Liberty General | policy wording, and CIS with wording dated 01-04-2024 | both still carry the 2020 terms: PED 48 months, specific waiting 24/48, moratorium eight years |
| SBI General | CIS with wording | the same three 2020 terms; SBI's main policy wording is updated |
| IFFCO-Tokio | policy wording, clause 6.3 | contradicts itself: "24/36 months" above a list headed "ii. 48 Months waiting period" |
| Go Digit, Bajaj Allianz, Tata AIG | | checked terms match the rules |

These are statements about published documents, not about how any insurer
settles claims. Every finding links to the insurer's PDF at the page quoted.
Working notes: [docs/AUDIT_LOG.md](docs/AUDIT_LOG.md).

## How a finding is made

```
PDF -> clauses -> BM25 search -> Gemini quotes -> quote check -> value read and compared in code
```

1. **Split.** Each wording is split at its own clause numbers, so a finding
   cites "clause 6.3, pp. 8-9", not a text offset.
2. **Search.** BM25 picks the six clauses most likely to state each rule.
3. **Quote.** Gemini copies the words that state the term. It is never told
   the required value.
4. **Verify.** A quote that is not word for word in the clause it cites is
   rejected and asked for again; after two tries the rule goes to a person.
5. **Compare.** Code reads the number out of the quote and compares it with
   the rulebook. If the cited clause holds a value the quotes left out, the
   result goes to a person.

The model never decides compliance. It finds and copies text; regexes and
the rulebook do the rest. Why each of these choices was made, and what broke
before it: [docs/DECISIONS.md](docs/DECISIONS.md).

## Measured

| What | Result | How |
|---|---|---|
| Clause stating each rule reaches the model | 100% at top 6 (91 document-rule pairs) | `evals/retrieval.py` |
| Planted wrong values caught | run pending | `evals/planted.py`: 52 wrong values written into 5 up-to-date wordings |
| Agree with a plain keyword scan on stale terms | all 4 flagged documents | `evals/baseline_scan.py` |

CI runs the unit tests and both evals on every push. Model answers are
recorded, so the planted-error eval replays without an API key and fails if
any planted error is missed.

## The rulebook

[`data/rulebook.yaml`](data/rulebook.yaml) holds 14 rules. Each cites its
IRDAI source, page and exact text, and where 2024 changed a 2020 term, both
values. Sources: the 2020 Guidelines on Standard Individual Health Insurance
Product, the Insurance Products Regulations 2024 and the Master Circular on
Health Insurance Business (29 May 2024). Document links are in
[`data/sources.yaml`](data/sources.yaml).

## Run it

Python 3.11+.

```
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"      # .venv/bin/pip on Linux and macOS
pytest
```

Audit with a Gemini key in `.env` (`GEMINI_API_KEY=...`):

```
configtrace-audit                                      # all documents
configtrace-audit iffcotokio_arogya_sanjeevani_wording # one document
python -m configtrace.export                           # data for the web page
```

The policy PDFs are not in the repo. Download them from the links in
`data/sources.yaml` into `data/raw/insurers/` to re-extract clauses; the
extracted clause text is committed in `data/clauses/`.

### As an MCP server

`configtrace-mcp` serves four tools over stdio: `list_documents`,
`list_rules`, `search_clauses` and `audit`. Add it to an MCP client:

```json
{ "mcpServers": { "configtrace": { "command": "configtrace-mcp" } } }
```

### Web page

```
cd web && npm install && npm run dev
```

It is a static site: audits run locally with the API key, and the page only
shows their exported results, so the deployed site has no server and no
secret.

## Layout

```
src/configtrace/   ingest, retrieve, rules, agent (LangGraph), audit CLI, export, MCP server
data/              rulebook, sources, extracted clauses
evals/             retrieval recall, planted errors, keyword baseline
web/               React page
docs/              audit log and design decisions
```

## Limits

- Text only: a scanned PDF would need OCR first.
- Rules whose wording states no value in plain form (most wordings never
  write "no deductibles") are reported as needing a person, not guessed.
- One product so far. Other standard products need their own rulebooks; the
  code does not change.
