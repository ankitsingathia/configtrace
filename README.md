# ConfigTrace

Checks Indian health insurance policy wordings against the regulator's rules
and cites the exact clause behind every finding.

**Live audit:** https://configtrace.onrender.com (free hosting: the first load can take
up to a minute while it wakes; the recording below shows the same page)

![50-second walk-through: the findings matrix, IFFCO's contradictory clause with its quotes, a Liberty finding with its document note, a matching cell, and the planted-error results](docs/demo.gif)

## What it found

In 2024 IRDAI cut the longest waiting periods for health policies from 48
months to 36 and the moratorium from eight years to five (60 months).
Existing products had to comply by 30 September 2024 while keeping their old
UIN, so a product's UIN says nothing about whether its wording was updated.

ConfigTrace read eight Arogya Sanjeevani documents that six insurers have
posted publicly:

| Insurer | Document | Result |
|---|---|---|
| Liberty General | policy wording, and CIS with wording dated 01-04-2024 | both carry the 2020 terms: PED 48 months, specific waiting 24/48, moratorium eight years |
| SBI General | CIS with wording | the same three 2020 terms; SBI also posts an updated policy wording |
| IFFCO-Tokio | policy wording, clause 6.3 | contradicts itself: "24/36 months" above a list headed "ii. 48 Months waiting period" |
| Go Digit, Bajaj Allianz, SBI General (policy wording), Tata AIG | | no replaced terms found |

**What this does and does not show.** These are documents reachable on the
insurers' websites in December 2026. Neither Liberty file is linked from
Liberty's site (its download page lists only a file labelled "Withdrawn"),
and SBI posts an updated wording beside its older document. So the findings
say that outdated or contradictory wordings are publicly posted; they do not
show which wording governs a policy sold today, or how any insurer settles
claims. Every finding links to the PDF at the page quoted. Working notes:
[docs/AUDIT_LOG.md](docs/AUDIT_LOG.md).

## How a finding is made

```mermaid
flowchart TD
  PDF["Insurer PDF"] --> ING["ingest<br/>clause split, reading order"]
  ING --> CL[("clauses")]
  RB[("rulebook.yaml<br/>14 IRDAI rules")] --> RET
  subgraph AGENT["LangGraph agent: one run per document and rule"]
    RET["retrieve<br/>BM25, top 6"] --> EXT["extract<br/>Gemini copies quotes"]
    EXT --> VER{"verify<br/>word for word?"}
    VER -- "rejected, retry left" --> EXT
    VER --> JUD["judge<br/>code reads the value<br/>and compares"]
  end
  CL --> RET
  JUD --> REP["report row<br/>status, quotes, pages"]
  REP -- "deviation, unreadable<br/>or value left out" --> HR["needs human review"]
  REP --> EXP["export"] --> WEB["static React page"]
  MCP["MCP server<br/>4 tools"] -. "calls" .-> AGENT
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
| Planted wrong values reported as deviations | 50 of 51; all 51 reach a person | `evals/planted.py`, table below |
| Agree with a plain keyword scan on stale terms | all 4 flagged documents | `evals/baseline_scan.py` |

### Planted errors

`evals/planted.py` takes the five wordings that are up to date, writes a wrong
value into every clause that states a rule (room rent "2%" becomes "1%", the
moratorium "five years" becomes "eight"), and audits the clean and the
planted copy. Only rules the agent reads as `ok` on the clean copy, and whose
value the planting pattern finds, are planted: 51 errors from 11 rules in 5
documents.

| | Count |
|---|---|
| Planted errors | 51 |
| Reported as a deviation | 50 (recall 98%) |
| Not a deviation, but sent to a person | 1: a value the model left out of its quotes (below) |
| Passed with no review | 0 |
| Clean checks reported as a deviation (false alarms) | 0 of 54 (precision 100%) |
| Clean checks sent to a person anyway | 3 of 54: twice the clause held a second value the model did not quote; once (Tata, pre-existing diseases) the reader could not read the value |

The one non-deviation: planting "eight continuous years" into SBI's clause
7.20 left "This period of sixty continuous months" in the same clause. The
model quoted the 60, the code saw 96 months in the clause unquoted, and sent
it to review. A left-out value goes to a person rather than being called a
deviation, because it can belong to a different term in the same clause.

What these numbers do not show: the planted errors are value swaps in real
wordings, so they test reading and comparing, not every way a real wording
can be wrong. They are also not untouched: the first run gave 49 of 51, and
one miss exposed a code bug that was fixed before the second (next section).

**What runs where.** CI runs the unit tests, the retrieval eval (fails below
100%) and the planted-error eval on every push. The planted eval replays the
110 recorded Gemini answers in `evals/recordings/`, so it needs no API key;
it fails if any planted error reaches no person or any clean rule is
flagged. A prompt or retrieval change misses the recording and fails loudly
until it is recorded again with a key.

## One finding, end to end

IFFCO-Tokio's policy wording, rule "longest specific waiting period, at most
36 months" (IRDAI 2024):

1. **Ingest.** The PDF is split at its own clause numbers; clause 6.3 spans
   pages 8 and 9.
2. **Retrieve.** BM25 on the rule's search terms ranks clause 6.3 first of
   the top six (6.3, 6.2, 3.50, 3.42, 6.1, 4.6).
3. **Extract.** Gemini, not told the required value, returns two quotes from
   6.3: the opening sentence "...excluded until the expiry of 24/36 months of
   continuous coverage..." and the sub-heading "ii. 48 Months waiting period".
4. **Verify.** Both quotes occur word for word in clause 6.3; none rejected,
   so no retry.
5. **Compare.** The months reader gets 24, 36 and 48 from the quotes. The
   rule is "at most 36", and 48 is over it: deviation.
6. **Review.** The finding goes to a person with both quotes and a link to
   page 8 of IFFCO's PDF, where the clause can be read in full: it says
   "24/36 months" and then lists conditions under a 48-month heading.

## When it failed, and how it recovered

- **The first live run passed IFFCO.** The model quoted "24/36 months" and
  left out the "48 Months" sub-heading, so the audit said `ok`. A better
  prompt fixed that run, but a prompt is not a guarantee: the code now reads
  every value in the cited clauses and sends any the quotes left out to a
  person. The SBI planted error above is that check working.
- **Told the answer, the model hid evidence.** With the required value in the
  prompt, it returned no quotes for Liberty's and SBI's 48-month clauses. With
  the value removed, all six came back.
- **The planted-error eval found a judging bug.** In SBI's wording, two
  planted clauses said "30 days" for post-hospitalisation and the summary
  table still said "60 days". The model quoted all three; the reader kept the
  largest, 60, and passed it. Now a rule that must equal a value passes only
  if every value quoted equals it, so the conflict is reported. Re-judging
  the eight real audits with the fix changed none of them.
- **The free API quota stopped a run halfway.** Four requests at a time
  broke the free tier's 15 a minute. The client now paces itself at 12 a
  minute (`CONFIGTRACE_RPM`), and recorded answers are saved one at a time,
  so a rerun picks up where the last one stopped.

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
