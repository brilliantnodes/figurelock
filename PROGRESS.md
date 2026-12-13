# FigureLock progress (UTC)

- 2026-12-05 09:25 started; read build brief, MAC Desk code, research notes.
- 09:37 DESIGN.md v1 committed (milestone 1).
- 10:00 contract, parser, consumer, 40-page corpus, 721 direct tests; first Studio smoke run (t02: all designs ACCEPTED, FigureLock EUR 12,450,000.00 exact).
- 10:25 independent design review: READY WITH CHANGES (items 1-7). Pre-review Studio pilot stopped (15 runs kept in examples/pilot-pre-review-studio.json, not used).
- 10:46 review items 1-5 applied: code picks the cell (candidate enumeration), prose one-amount rule and code widening, scale scope, local decimal convention, currency sets with outside codes, struck/CSS/circled handling, non-OK agreement, one validator fetch, named readers, growing cooldown, gate pins spec hash. Corpus 75 pages (15 review traps, 20 long controls). Structured baseline D. labels.json frozen at b13ab91 (SHA-256 3aa7133a...5c1), pushed.
- 10:48 Studio evaluation started: 75 pages x 4 designs x 3 runs, fresh contract per run.
- 10:55 independent label check applied for scoring in labels-v2.json (labels.json kept as built). t50 page got its missing .neg CSS rule (visible text unchanged).
- 10:59 composition demo on Studio (request with readers, gate open, read, cross-contract settle PAID, withdraw): examples/compose-studio.json, verified on chain.
- DESIGN.md v2, README, results page, report and verify tools written; mutation: all survivors killed (full rerun at the end).

Next: finish Studio run, report, verify, results page, final mutation run, README numbers, push.
- 11:36 Studio evaluation done (900 runs); 11:55 92 runs that hit Studio's deploy rate limit redone. Report built (docs/results.json): FigureLock 0 wrong of 219 scored runs (95% CI 0-1.7%), baselines 10/14/13 wrong; coverage 78% vs ~95%.
- 12:00 final mutation run: 133/133 caught. 867 direct tests pass. README results filled. Sampled on-chain verification running (Studio rate limit 500 requests/hour).
- 12:10 sampled on-chain verification: 120 runs (30 per design), all match (examples/eval-studio-check.json). Pushed.
- 12:15 independent final audit: SUBMIT AFTER FIXES (critical: another data row's unit label rescaled the figure). Items 1-5 and most optional items applied; traps t56-t63; labels-v3 frozen at 7f24eb0 (SHA-256 7fb721e6...caa) and pushed before the post-audit runs.
- 12:25-12:54 post-audit Studio runs: FigureLock on all 83 pages x3, A/B/D on t56-t63 x3 (A/B/D code unchanged); 2 UNDETERMINED resent. Report (docs/results.json, labels-v3): C 186 correct, 0 wrong (95% CI 0-1.6%), 57 abstained (27 unwarranted, all on the nine "v1 abstains" pages), coverage 76.5%; A/B/D 17/21/20 wrong. First evaluation kept as the superseded record (docs/results-superseded.json).
- 12:58 CovenantGate composition re-run on the final code (examples/compose-studio.json), all 7 transactions verified on chain; pre-audit run kept as compose-studio-superseded.json.
- 13:01 on-chain check of the post-audit record: 40 runs per design (112 transactions), all match (examples/eval-studio-v3-check.json).
- 13:04 final mutation run: 151/151 caught (139 contract, 12 CovenantGate). 913 direct tests pass. FigureQuorum (phu1271997/quorum-oracles) credited as closest prior work; QuoteCheck identified as Senjueth/genlayer-quotecheck. README filled; pushed.
- 2026-12-13 19:10 portal steward asked for a units fix (100 under a basis-points header read as 100%). 19:15 first fix (eaca06f): percent units kept as a set, A_UNIT_CONFLICT, tests, pages docs/units/u01-u03. Independent units check: 2 must-fix, 6 should-fix; all applied except the merged-header heuristic (stated as a limit). 916 direct tests, 157/157 mutants. Studio run of u01-u03 on the final contract: examples/units-studio.json.
- 2026-12-13 19:35 second independent units check: RESUBMIT AFTER FIXES (section-row walk and notes could set a wrong unit). Fixed: units around the table only reveal a conflict, the walk stops at the nearest section row, corner cell read directly, ambiguous BP/BPS abstain, AMOUNT label brackets unchanged. 916 direct tests, 166/166 mutants caught (154 contract, 12 CovenantGate). Studio u01-u03 re-run on the final contract, all match.
- 2026-12-13 19:55 third independent units check: RESUBMIT AFTER FIXES (first-row corner past sub-headings, model span as unit, column "BP"). Fixed: nearest heading-row corner stopped by section rows, span conflict-only, stricter abbreviations. 916 direct tests, 170/170 mutants; Studio u01-u03 re-run on the final contract, all match.
- 2026-12-13 20:10 fourth independent units check: RESUBMIT AFTER FIXES (column heading past a sub-heading, "+200 bp" labels). Rule made strict: only value, row label and the figure's own heading cells set a percent unit; corner, section row, caption, notes and model span only disagree; unit after a non-year number is ambiguous. 916 direct tests, 173/173 mutants; Studio u01-u03 re-run on the final contract, all match.
