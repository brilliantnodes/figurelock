# Reviews

The coordinator runs independent reviews by separate AI review agents (not the agent that wrote the code, and not people); this file records what they found and what changed.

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

Agreed with 66 of 75 labels (all controls). Applied for scoring in `docs/traps/labels-v2.json` without changing the frozen labels (`labels-v1.json`): nine pages classed "answerable, v1 abstains" (FigureLock abstentions there are coverage lost), t50 and t41 excluded, t53 truth null, t38/t49 out of error-size statistics, spec-hands-over pages reported separately. See README, "Evaluation labels".

## 3. Independent final audit, 5 December 2026: SUBMIT AFTER FIXES

Confirmed: 867 tests, 133/133 mutants, the rescoring, and a separate 20-run on-chain sample. Findings and changes:

| Item | Change |
|---|---|
| 1 Critical: another row's unit label rescaled the figure ("Shares outstanding (millions)" turned EUR 12,450,000 into 12,450,000,000,000, all validators agreeing) | only the figure's own row, header and note rows (no amounts), the caption and surrounding lines govern scale and currency; data rows' labels speak for themselves; tests, mutants and traps t56, t57 |
| 2 Model spans not scoped | a model's scale or currency span counts only if it is text of a statement line, otherwise it is ignored (an honest A_CURRENCY_AMBIGUOUS stays so); trap t58 |
| 3 Prose did not really pick | sentences naming targets, guidance, forecasts, budgets, outlook, quarters, halves, or excluding/adjusted/pro forma/underlying/like-for-like measures abstain (A_PROSE_QUALIFIER) unless asked for; prose limits stated in README and DESIGN; traps t59–t61 |
| 4 Numbers | README and this file corrected: nine "v1 abstains" pages (27 runs) plus 3 span failures; two UNDETERMINED (A/t15, B/t50), both resent; "Rotations" defined; controls carry section and decimal |
| 5 Credits | Penumbra credited in README, DESIGN section 9 and the results page; NumberFeed, QuoteCheck, Burningart, Chainlink, FinQA, FAITH in DESIGN section 9 |
| Optional, done | quarter/half/forecast columns are never candidates unless asked (t42 now answers the full year; trap t63); a part row beside a "Total" row abstains (trap t62); CovenantGate refuses a final never-expiring reading and a payee who cannot read; 12 CovenantGate mutants |
| Optional, not done | period read from a year-valued data cell (documented limit); rolling read window; empty evidence for non-OK results (page and evidence hashes of non-OK results are informational) |
| 6 Evaluation | t56–t63 appended; labels-v3 frozen and pushed before runs; FigureLock re-run on all 83 pages, A/B/D on the new pages; the first evaluation kept as the superseded record |
| Results | FigureLock 0 wrong of 243 scored runs (95% CI 0–1.6%), coverage 76.5%; baselines 17/21/20 wrong; 112-transaction on-chain sample all match; composition re-run on the final code and verified; mutation 151/151; 913 tests |
| Coordinator, after the audit | FigureQuorum (phu1271997/quorum-oracles, commit 50186f0) read and credited in README, DESIGN section 9 and the results page as the closest prior work: same goal (exact integer agreed by validators, integer arithmetic, verbatim quotes), different mechanism (model-supplied value approved by a second model pass and folded over several pinned reports, against code-selected and code-parsed money figures from one live page with exact tuple agreement). QuoteCheck is Senjueth/genlayer-quotecheck, the portal project |

## 4. Steward request and independent units check, 13 December 2026

The portal steward asked for a fix: 100 under a "(basis points)" column header was read as 100%, not 1%, because the header's unit was kept only as a yes/no "percent" flag. Requested: track percent and basis points as units, abstain when they conflict, redeploy, resubmit. First fix (commit eaca06f): units kept as a set from the value, label, column path and the request's scale field; one unit or abstain (A_UNIT_CONFLICT); tests and three fictional pages (`docs/units/u01`–`u03`).

An independent review by a separate AI review agent (not the one that wrote the fix) confirmed the steward's cases, the contract sync and no change on the 306 trap cases, and found:

| Item | Change |
|---|---|
| 1 Must fix: mutation patterns for the parser were stale | patterns updated; 6 new mutants for the units logic (conflicting units accepted, header unit as a flag, last mark wins, context ignored, acronyms as units, notes with a figure read as unit statements); 157/157 caught |
| 2 Must fix: a unit stated in the caption, the corner cell or a note above the table was ignored | for percent requests, the nearest section row, the caption and short statement lines in the scale scope (no amount, at most 160 characters) are read for units (narrowed after the second check, below) |
| 3 "BP"/"BPS" as company names read as basis points | upper-case forms count only after "(", "[" or "in" |
| 4 Section rows and the model's scale span | the nearest section row above is read; the model's span joins the set, so a disagreeing span abstains |
| 5 A label "Net interest spread (bps)" did not match "Net interest spread" | a trailing unit bracket is ignored when matching the label, and still read as a unit |
| 6 Two marks in one value ("1% bp"), and units in prose | two different marks abstain (A_UNIT_CONFLICT); prose sentences are read for units |
| 7 Empty header cells take the nearest filled cell to the left | not changed (merged-header heuristic); stated as a limit in README and DESIGN 6.2.1 |
| 8 Docs | DESIGN 4 and 6.2.1, README results, tests and limits, this section |
| Results | 916 direct tests; 157/157 mutants (superseded by the second check below) |

A second independent check (a separate AI review agent, not the one that wrote either round) confirmed the steward's three cases, the contract sync and the Studio record's contract hash, and found that the first round's context reading could itself produce confident wrong numbers. All its items were applied:

| Item | Change |
|---|---|
| 1 Must fix: the section-row walk skipped unit-less section rows and treated a row of dashes or "nm" as a section row, so a farther "Spreads (bp)" turned a bare 14.2 under "in %" into 0.142% | the walk stops at the nearest section row (value cells all empty), unit or not; rows with any value, dashes included, are skipped; the corner cell of the heading row is read directly (not a first row of dashes) |
| 2 Must fix: a note with no figure ("Our stake in BP is unchanged.", "Source: bp Energy Outlook.", the next table's intro "spreads in basis points") could set a bare value's unit | units around the table (section row, caption, notes, the rest of a sentence) can only make a reading abstain, never set its unit (the model's scale span still could; closed in the third check); only units stated as such count there (after "in", "(" or "["), and an ambiguous abbreviation or an upper-case "(BP)" ticker is ignored |
| 3 Docs claimed the corner cell was in the column path, and that the nearest section row governs | DESIGN 6.2.1, README and this section rewritten to what the code does; the corner cell now counts for AMOUNT requests too (a corner "in %" over an amount table abstains, A_KIND) |
| Should fix: AMOUNT readings changed ("Spread BPS" in a € thousands table read as €145,000; a "Revenue (per cent)" row taken as "Revenue") | an abbreviation that may be a name gives an ambiguous unit, so an AMOUNT abstains (A_KIND) and a PERCENT abstains (A_UNIT_CONFLICT); percent-unit label brackets are ignored only for PERCENT requests |
| Should fix: "upper-case BP/BPS" in the docs did not match the code (any spelling not all lower case) | docs state the rule as coded |
| Should fix: a "%" in passing ("% change is calculated on unrounded figures") made the steward's table abstain | only units stated after "in", "(" or "[" count around the table; that note is now ignored |
| Should fix: ordinary % tables abstain when a nearby note states basis points | kept (safe abstention), stated as a limit in DESIGN 6.2.1 and README |
| Results | 916 direct tests (every probe above is now an assertion in `test_units_around_the_table_must_agree`); 166/166 mutants (superseded by the third check below) |

A third independent check (another separate AI review agent) confirmed the steward's cases, the sync, the Studio record's hash and 217/217 trap tests on old and new code, and found three more ways to a wrong number. All were applied:

| Item | Change |
|---|---|
| 1 Must fix: the corner of the table's first row reached past later heading rows ("Capital ratios \| 2026 \| 2025") and section rows, so a "Spreads (bps)" corner turned CET1 14.2 into 0.142% | the corner is the label of the nearest heading row above the figure; a section row stops the walk with no corner |
| 2 Must fix: the model's scale span could set the unit from a section row or caption (also below the figure), and three docs said that could not happen | for a PERCENT request the model's span can only disagree; docs corrected |
| 3 Must fix: a column header "BP" (a company) was read as basis points | an abbreviation is definite only after "(" or "[", after a number, or as a lower-case "bps" alone or after "in", "," or "/"; "BP", "Stake in bp" and "Spread BPS" are ambiguous and abstain |
| Should fix: docs said "the request" sets the unit; an ambiguous corner was silently dropped | docs say what the code does; an ambiguous corner abstains for PERCENT and is ignored for AMOUNT (superseded by the fourth check: the corner can now only disagree, and an ambiguous corner is ignored) |
| Not changed | two HTML tables with nothing between them are one block in the cleaned text (true before this change for periods, scale and currency); stated as a limit |
| Results | 916 direct tests; 170/170 mutants (superseded by the fourth check below) |

A fourth independent check (another separate AI review agent) confirmed the steward's cases, the sync and the Studio hash, and that AMOUNT requests could not newly answer. It found two more ways to a wrong number, both in places that are not the figure's own. The rule was then made strict: only the value, its row label and its own heading cells set a percent unit.

| Item | Change |
|---|---|
| 1 Must fix: a column heading "2026 (bps)" reached past a later sub-heading row ("Capital ratios \| 2026 \| 2025") or a section row, turning CET1 14.2 into 0.142% | only the nearest run of heading rows above the figure counts; a sub-heading or a section row in between splits the table |
| 2 Must fix: a unit after a number in a label or heading ("+200 bp parallel up", "Sensitivity to +100 bps") was read as the figure's unit | a unit right after a number that is not a year is ambiguous and abstains |
| Should fix: a corner "in %" with a basis-points footnote read Cost of risk 35 as 35% | the corner cell can now only disagree; it never sets the unit |
| Should fix: docs (caption with a number is not read; "rest of its line", not sentence; the "Revenue (per cent)" claim compared with an intermediate commit) | DESIGN 6.2.1 and README corrected; the claim removed |
| Results | 916 direct tests; 173/173 mutants (superseded by the fifth check below) |

A fifth independent check (another separate AI review agent) confirmed the steward's cases, the sync, the Studio hash, 173/173 mutants and that AMOUNT requests can only abstain more than before, never answer newly. It found one more way to a wrong number:

| Item | Change |
|---|---|
| 1 Must fix: "2026 BP" and "2026 (BP)" (business plan columns on European bank strategy tables) read as basis points, turning a CET1 target of 14.0% into 0.14% | an upper-case "BP" is never a unit; after a year only a lower-case "bps" is ("2026 bp" and "2026 BPS" abstain) |
| 2 Docs: README said a "BP" that may be a name is never read as the unit | now true; README and DESIGN state the rule as coded |
| Should fix: DESIGN's AMOUNT bullet ("as before") and "lines that hold no number" (a year does not count) | corrected |
| Results | 916 direct tests (the probes are assertions in `test_units_around_the_table_must_agree` and `test_has_percent`); 173/173 mutants caught (161 contract, 12 CovenantGate); Studio run of u01–u03 on the final contract (`examples/units-studio.json`, all match) |

## 5. Portal steward review and two independent checks, 16 December 2026

The portal steward rejected the resubmission with one case: "Spread | 1.00%" under a "2026" heading row and a second heading row "As of | 31/12/2026 (basis points)". The date made the parser take that row for a data row, so its unit was never read and 1% was stored as OK instead of abstaining.

A first fix taught the parser that numeric dates are not amounts. An independent check (a separate AI review agent) showed that this changed the column path for every table with a date row, which itself stored wrong-period figures as OK and hid a header unit behind a date row. That fix was withdrawn, and replaced by the rule in DESIGN 6.2.2: text a reader would take as covering the figure, but that is not one of the places that set its unit, scale or currency, can only disagree, and a disagreement makes the reading abstain. A second independent check found the same root cause for scale and currency and a few neighbouring layouts. Every case both checks raised is a test in `tests/direct/test_units_dated_header.py`:

| Finding | Change |
|---|---|
| Steward: a dated heading row's unit ignored | rows above the figure that read as headings (dates, years, period labels, heading rows, title rows, rows of dashes) are read for units, scale and currency; they can only disagree |
| A "£000" / "€'000" / "000s" / "(000)" units row was taken for data, so the figure was 1,000 times too small (in the 13 Dec version too) | thousands markers are never amounts; such a row is a heading row and its scale and currency apply |
| Scale or currency in a dated heading row or in the heading over the table ("Consolidated income statement (in € millions)") ignored, up to 10^6 off (in the 13 Dec version too) | a disagreeing scale → A_SCALE_CONFLICT; currency → A_CURRENCY_CONFLICT; "except per share data" in a heading applies |
| Units in a caption with a date, a units row with a dash, a title row over section rows, a note row under the table | read as statements; they can only disagree |
| AMOUNT request with "(in %)" only in a caption, heading or section row | abstains (A_KIND) |
| The first fix's false abstains (another figure's "35 (bps)", footnoted cells, sub-headings with their own scale, a percent figure under a heading with a scale) | another figure's value speaks only for itself; own headings with a unit, scale or currency end the check; heading scale is checked for AMOUNT only |
| Not changed | a short date without a year written like a number ("30.06") in a heading cell; two HTML tables with nothing between them are one table; a note row between two sections is read as a section row |

On the 83 trap pages and the units pages every reading is unchanged (1,658 readings compared with the 13 December version). Studio: `docs/units/u04`–`u06` with u01–u03 on the redeployed contract (`examples/units-studio-16dec.json`).

Results: 956 direct tests; 196 of 196 mutants caught (184 contract, 12 CovenantGate), 23 of them new for these rules.

## 6. Steward review of 17 December and steward simulation 1, 18 December 2026

The portal steward rejected the 16 December resubmission: "Acme revenue was .5 EUR." was stored as 500 cents, because the
leading decimal mark was split from its digits (fixed, DESIGN 6.2.3). Before filing again, an independent steward
simulation (a fresh AI review agent given every past steward finding and the portal rules) attacked the fixed contract
and confirmed 27 wrong figures through consensus, in about ten classes: narrative "millions" or "rounded to the nearest
thousand" setting the scale, a dash or bracket flipping a sign in a sentence, "EUR 5.2 m", crore, Millionen and MSEK
dropped, cents and pence ignored, short dates fixing the decimal mark, "in bp" over "1.00%" ignored, "below EUR 5
million" stored as 5 million, rowspan and stacked cells. The answer was strict mode (DESIGN 6.6): prose is not read,
value cells must be plain, scale statements must be clean. All 27 abstain.

## 7. Steward simulation 2, 18 December 2026

A second, fresh simulation (given the first report too) attacked strict mode and confirmed 30 more pages on which the
leader and a validator agreed on a wrong figure, nearly all about units FigureLock did not know or did not see:

| Finding | Change (DESIGN 6.7) |
|---|---|
| A units column ("Umsatz \| Mio. € \| 11.980,1 \| 12.450,3", "₹ crore", "p") | the figure's row holds only its label and figures (T2) |
| "Dividend per share (EUR) \| 0.65" and "Diluted \| 1.21" under a "EUR million" or "In millions of US dollars" table, per-ADS rows | per-share-like rows under a table scale abstain unless the exception is stated (T7) |
| A second panel inside one table ("Per share data (€)", "Financial position (€ million)") | section or heading rows between figures abstain when units are stated (T4) |
| "(in EUR 1,000)", "miles de euros", "NOK mill.", "x € 1 million", "단위: 백만원", "w tys. zł", "EURm" given as a currency, "Cdn$" | closed unit vocabulary: anything outside it abstains (T1) |
| A note under one table read for the next ("EUR million", "¹ in € thousands"), an introduction to the next table read for this one, a caption taken as page-wide | unit lines under a table or between tables abstain; page-wide notes must say so and come before every table (T5, T6) |
| "Jan–Sep 2026" taken for 2026 | the column heading must name the full period (T8) |
| "Basic EPS (c)" | a bracketed "c" or "p" is a sub-unit (T9) |

All 30 confirmed cases now abstain or store the true figure (`tests/direct/test_steward_sim2_18dec.py`). Liveness cost:
trap pages t25 and t46 now abstain (t58 already did). While reconciling the old tests, a bug in the new unit check was
found and fixed: "audit" was read as the currency code AUD ("AUD" + "it"); a currency code with a suffix now needs an
upper-case code and a scale suffix ("EURm", "USDbn").
