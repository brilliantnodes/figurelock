# Reviews

The coordinator runs independent reviews; this file records what they found and what changed.

## 1. Independent design review, 5 December 2026: READY WITH CHANGES (items 1–4 blocking)

The reviewer produced confident wrong integers that passed the leader-evidence check (prior-year column without a period, "2026" matching "Q4 2026" and "FY 2026", a segment table's Revenue row, "fell by £3.4 million to £12.5 million", a struck figure, a stray "2.5" steering the decimal mark, a footer scale, a stale scale from another section, a CAD page with a USD request, French "billions", a red-only minus, "12,450①"). Every probe is now a test in `tests/direct/test_verify.py` and a trap page (t41–t55).

| Item | Change |
|---|---|
| 1 Code picks the cell | candidate-cell enumeration across the page or section (label, period, must words, currency); exactly one; the model must confirm the cell's digits; one number per cell; prose only with one amount and only when no table row matches; struck text dropped |
| 2 Spurious disagreement | code takes the whole cell / widens the prose figure; cell spacing normalised; rule S5 dropped (code applies scale statements); any non-OK agrees with any non-OK |
| 3 Scale scope | section and table-block scope up and down; conflicts abstain; page-wide notes only where the scope has none |
| 4 Parser | "No"-category digits handled before NFKC; decimal inference only from the figure's own table/section with ≥3 votes and none against; plural "billions" after a number abstains; currency sets include outside codes; nearest phrase line that names a currency; "$" settled only by the requester abstains when the page names another dollar |
| 5 Read griefing | named `readers`; cooldown doubling on abstentions; OK refreshes uncounted; history rolls; `get_value` exposes `spec_sha256`; CovenantGate pins it and needs a reading made after opening |
| 6 Evaluation rigour | 20 long control pages; labels frozen and hashed before Studio; baselines get the full spec; structured baseline D; coverage, warranted/unwarranted abstentions, no consensus, rotations, votes by model, Wilson intervals; 3 runs per page |
| 7 Docs and prior art | DESIGN v2 documents every rule and code; NAV Desk's copy-only reader credited and what is new stated; validator fetches once and guards its own reading |
| Optional | "except per share" applies to rows without per-share words; LRM/RLM made visible; CSS-only negatives and publisher-as-payee in the limits |

## 2. Independent label check, 5 December 2026

Agreed with 66 of 75 labels (all controls). Applied for scoring in `docs/traps/labels-v2.json` without changing the frozen `labels.json`: eight pages classed "answerable, v1 abstains" (FigureLock abstentions there are coverage lost), t50 and t41 excluded, t53 truth null, t38/t49 out of error-size statistics, spec-hands-over pages reported separately. See README, "Evaluation labels".
