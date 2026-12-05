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
