# Audit log: Arogya Sanjeevani wordings vs the 2024 rules

Working notes, updated as documents are checked. Every finding cites the
insurer's document, clause and page, and the IRDAI rule it is compared with
(`data/rulebook.yaml`). These are statements about **published documents**,
not about how any insurer actually settles claims.

## The three rules that changed in 2024

| Rule | 2020 standard | In force | Source |
|---|---|---|---|
| Pre-existing disease waiting | 48 months | at most 36 months | Insurance Products Regulations 2024, cl. 7 |
| Specific waiting periods | up to 48 months | up to 36 months | same, definition 1.7 |
| Moratorium | 8 years | 60 months | same, cl. 8 |

Existing products had to comply by **30 Sep 2024**, keeping the same UIN
(Master Circular on Health Insurance Business, 29 May 2024). A UIN therefore
says nothing about whether the wording was updated.

## First pass (keyword baseline, `evals/baseline_scan.py`), 9 Dec 2026

| Insurer | Document | Result | Status |
|---|---|---|---|
| Bajaj Allianz | policy wording (UIN BAJHLIP21606V022021) | no 2020 values found | baseline only |
| Go Digit | policy wording (GODHLIP24179V022324) | PED 36, specific 24/36, moratorium 60 | consistent |
| IFFCO-Tokio | policy wording (IFFHLIP20161V011920) | clause 6.3 says "24/36 months" but its own list keeps the sub-heading "ii. 48 Months waiting period" (joint replacement, osteoarthritis), pp 8-9 | **internal contradiction** |
| Liberty General | policy wording, and CIS with wording "Effective from 01-04-2024" (LIBHLIP20167V011920) | both carry PED 48, specific 24/48, moratorium "eight continuous years" | **needs confirmation**: product page still offers Buy/Renew, links no wording; the only wording on the download page is labelled "Withdrawn" |
| SBI General | two documents online | policy wording: 36/36/60; second document (CIS with wording, SBIHLIP20180V011920): PED 48, specific 48 | **two versions online, one outdated** |
| Tata AIG | CIS (TATHLIP20169V011920) | no 2020 values found | baseline only |

"Baseline only" means only the keyword scan has run: it can miss a stale
value written another way. The agent pass will check every rule.

## Limits of the baseline worth knowing

- It flags any "48 months", so a reader must confirm each hit is a waiting
  period. All hits above were confirmed by reading the clause.
- Liberty's policy wording stores its text out of order, which first put
  its clauses under wrong numbers. Fixed: reading order is now chosen per
  document (docs/DECISIONS.md, 7), and Liberty's terms cite clauses 6.1, 6.3
  and 8.
