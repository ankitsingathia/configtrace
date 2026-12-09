# ConfigTrace

Checks Indian health insurance policy wordings against the regulator's rules
and cites the exact clause behind every finding.

**Live audit:** https://configtrace.onrender.com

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
flowchart LR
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
| Planted wrong values caught | **not run yet** | `evals/planted.py`: 52 wrong values written into 5 up-to-date wordings |
| Agree with a plain keyword scan on stale terms | all 4 flagged documents | `evals/baseline_scan.py` |

What runs where, today:

- **On every push (CI):** the unit tests (agent flow tested with a scripted
  model, no API calls) and the retrieval eval, which fails below 100%.
- **Built, first run pending:** the planted-error eval. Its first run calls
  Gemini and records every answer in `evals/recordings/`. Once those are
  committed, CI replays them with no API key and fails on any miss or false
  alarm. Until then the CI step is skipped, and no detection rate is claimed.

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
