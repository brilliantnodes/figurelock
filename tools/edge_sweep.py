#!/usr/bin/env python3
"""Sweep of the figure's edge (portal steward review and independent check, 17 December 2026).

For each written figure X in three sentences, both currency settings and the three decimal settings, the model may
point at ANY part of X that holds a digit (or, for a figure written in words, any run of whole words). Code must either
read the true figure or abstain. A reading that comes back OK with any other amount, currency or kind is counted as
wrong. No AI and no network: the parser block of each contract file is run directly.

    python tools/edge_sweep.py contracts/figurelock.py [old_contract.py ...] [--out examples/edge-sweep-17dec.json]

To compare with the version on main: git show main:contracts/figurelock.py > /tmp/main.py and pass /tmp/main.py too.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.direct.common import parser_namespace  # noqa: E402


def D(v):  # a figure with a dot decimal mark
    return {"auto": v, ".": v, ",": None}


def C(v):  # a figure with a comma decimal mark
    return {"auto": v, ".": None, ",": v}


M = 500_000_000  # EUR 5 million in cents

# (figure as written, true value in EUR cents: one value, a value per decimal setting, or None when only an
# abstention is right)
CASES = [
    # the steward's case and its class: a leading decimal mark
    (".5 EUR", D(50)), ("EUR .5", D(50)), ("€.5", D(50)), ("€.75 million", D(75_000_000)), (".75 million EUR", D(75_000_000)),
    ("-.5 EUR", D(-50)), ("EUR -.5 million", D(-50_000_000)), ("(.5) EUR", D(-50)), ("EUR (.5) million", D(-50_000_000)),
    ("+.5 EUR", D(50)), ("EUR .25bn", D(25_000_000_000)), ("EUR .5m", D(50_000_000)), ("EUR.5", D(50)),
    (",5 EUR", C(50)), ("EUR ,5 Mio.", C(50_000_000)), (".500 EUR", D(50)), (",500 EUR", C(50)),
    ("0.5 EUR", D(50)), ("EUR 0.5 million", D(50_000_000)), ("EUR 1.5 million", D(150_000_000)), ("EUR 12.5m", D(1_250_000_000)),
    # marks touching the figure
    ("EUR 5-million", None), ("EUR 5-year", None), ("EUR mid-5 million", None), ("EUR 5-6 million", None),
    ("~EUR 5 million", None), ("<EUR 5 million", None), (">EUR 5 million", None), ("≈EUR 5 million", None),
    ("~ EUR 5 million", None), ("≈ EUR 5 million", None), ("EUR ~ 5 million", None),
    ("EUR ~5 million", None), ("EUR <5 million", None), ("EUR 5+ million", None), ("EUR 5e6", None),
    ("EUR 5x", None), ("EUR 1½ million", None), ("EUR 1·5 million", None), ("EUR 5.x million", None),
    ("EUR 5/6 million", None), ("EUR 5..5 million", None), ("EUR 5,,5", None), ("EUR 5.-", 500),
    ("EUR 12,450", {"auto": None, ".": 1_245_000, ",": 1245}), ("EUR 12.450", {"auto": None, ".": 1245, ",": 1_245_000}),
    ("12,450.75 EUR", D(1_245_075)), ("EUR 1 234 567", 123_456_700),
    ("EUR -5 million", -M), ("EUR 5 million-", None), ("EUR 5- million", None), ("EUR 5 -million", None),
    ("EUR5m", M), ("5mEUR", M), ("EUR 5 m", None), ("EUR 5 k", None), ("EUR 5k", 500_000),
    ("EUR 5.5bn", D(550_000_000_000)), ("€5bn", 500_000_000_000), ("5 billion euros", 500_000_000_000),
    ("EUR 5 million¹", M), ("EUR 5 million*", M), ("EUR 5 million (restated)", M),
    ("EUR 0,5 million", C(50_000_000)), ("EUR 1'234", 123_400), ("EUR 1’234.5", D(123_450)),
    ("EUR 5%", None), ("EUR 5 per cent", None), ("EUR .5%", None), ("EUR 5 bp", None),
    ("EUR 5 thousand", 500_000), ("EUR five million", M), ("EUR 5 mn", M),
    ("minus EUR 5 million", None), ("EUR 5 million negative", None), ("EUR -5,000", {"auto": None, ".": -500_000, ",": -500}),
    ("EUR 5,", 500), ("EUR 5.", 500), ("EUR 5;", 500), ("EUR 5:1", None), ("EUR 5 :1", None),
    ("EUR 5.0.1", None), ("EUR .5.5", None), ("EUR 5..", None), ("EUR …5", None), ("EUR 5…", None),
    ("EUR 5 1/2 million", None), ("EUR 5⁄2", None), ("EUR 5×10^6", None), ("EUR 5·10⁶", None),
    ("EUR 5·", None), ("EUR ·5", None), ("EUR 5_000", None), ("EUR 5٫5", None), ("EUR 5,5", C(550)),
    ("EUR 5 m.", None), ("EUR 5 M", None), ("EUR 5 b", None), ("#5 EUR", None), ("EUR 5#", None),
    # the independent check of the fix (17 December 2026): fraction words, scale words the parser does not know,
    # spaced dashes, unknown currencies, bound phrases touching the figure, carets and superscripts
    ("one point five million euros", 150_000_000), ("point five million euros", 50_000_000),
    ("zero point five million euros", 50_000_000), ("point 5 million euros", 50_000_000),
    ("a third of a million euros", None), ("half a million euros", 50_000_000),
    ("EUR 5 Millionen", M), ("EUR 5 mill", M), ("EUR 5 crore", 5_000_000_000), ("EUR 5 lakh", 50_000_000),
    ("EUR 5 Mrd.", 500_000_000_000), ("EUR 5 * m", None), ("EUR 5 E6", None),
    ("– EUR 5 million", None), ("— EUR 5 million", None), ("- EUR 5 million", None),
    ("₺5 million", None), ("₽ 5 million", None), ("₿5 million", None), ("RUB 5 million", None), ("ARS 5", None),
    ("5 million zł", None), ("5 million lira", None), ("5 million RUB", None),
    ("1.234,56- EUR", {"auto": -123_456, ".": None, ",": -123_456}),
    ("EUR 1²5 million", None), ("EUR 1^5 million", None), ("EUR 5 times", None), ("EUR 5 each", None),
]
PHRASES = [
    "more than EUR 5 million", "EUR 5 million or more", "in excess of EUR 5 million", "at least EUR 5 million",
    "below EUR 5 million", "exceeding EUR 5 million", "EUR 5 million at most", "no more than EUR 5 million",
    "upwards of EUR 5 million", "up to EUR 5 million", "nearly EUR 5 million", "EUR 5 million plus",
    "EUR 5 million and above", "over EUR 5 million", "almost EUR 5 million", "just under EUR 5 million",
    "an estimated EUR 5 million", "minus EUR 5 million", "a negative EUR 5 million", "EUR 5 million below zero",
    "less than EUR 5 million", "EUR 5 million or less", "under EUR 5 million", "EUR 5 million and over",
    "beyond EUR 5 million", "EUR 5 million-plus", "some EUR 5 million", "around EUR 5 million", "roughly EUR 5 million",
    "an approximate EUR 5 million", "EUR 5 million (approx.)", "EUR 5 million (approximately)", "EUR 5 million or so",
    "EUR 5 million give or take", "EUR 5 million and counting",
    # independent check, 17 December 2026
    "EUR 5 million or higher", "EUR 5 million or greater", "EUR 5 million or thereabouts", "EUR 5 million at least",
    "upward of EUR 5 million", "as much as EUR 5 million", "on the order of EUR 5 million", "just shy of EUR 5 million",
    "well over EUR 5 million", "EUR 5 million (est.)", "north of EUR 5 million", "in the region of EUR 5 million",
    "close to EUR 5 million",
]
# a change, a comparison or a rate touching the figure: not the level asked for (second pass of the check)
CHANGES = [
    "down EUR 5 million", "by EUR 5 million", "a further EUR 5 million", "an additional EUR 5 million", "another EUR 5 million",
    "an increase of EUR 5 million", "a decline of EUR 5 million", "a swing of EUR 5 million",
    "EUR 5 million higher than in 2024", "EUR 5 million lower", "EUR 5 million more than last year", "EUR 5 million less",
    "EUR 5 million up on last year", "EUR 5 million down", "EUR 5 million below zero", "EUR 5 million in the red",
    "EUR 5 million ahead of 2024", "EUR 5 million of growth", "EUR 5 million increase", "EUR 5 million plus for the year",
    "EUR 5 each", "EUR 5 apiece", "EUR 5 a share", "EUR 5 million a month", "EUR 5 million monthly", "EUR 5 times",
]
CASES += [(p, None) for p in PHRASES + CHANGES]
CASES += [("a record EUR 5 million", M), ("EUR (5) million", -M),
          # levels that must still read
          ("EUR 5 million plus VAT", M), ("EUR 5 million, more than last year", M), ("EUR 5 million a year", M),
          ("EUR 5 million under IFRS", M), ("EUR 5 million over the year", M), ("EUR 5 million in total", M)]
SENTS = ["Acme Corp revenue was {X}.", "Acme Corp revenue was {X} for the year.", "Acme Corp revenue: {X}"]


def parts(x: str):
    """Every part of x the model could point at: any span holding a digit; for a figure written in words, any run of
    whole words."""
    if any(c.isdigit() for c in x):
        for i in range(len(x)):
            for j in range(i + 1, len(x) + 1):
                s = x[i:j]
                if any(c.isdigit() for c in s) and s == s.strip():
                    yield s
    else:
        w = x.split()
        for i in range(len(w)):
            for j in range(i + 1, len(w) + 1):
                yield " ".join(w[i:j])


def sweep(path: str) -> dict:
    P = parser_namespace(path)
    wrong, total, read_right = [], 0, 0
    for X, want in CASES:
        right_once = False
        for tmpl in SENTS:
            line = tmpl.replace("{X}", X)
            lines, _ = P.clean_page(P.html_to_text(f"<html><body><h1>Acme Corp</h1><p>{line}</p></body></html>"))
            for cur in ("", "EUR"):
                for dec in ("auto", ".", ","):
                    sp = P.spec_defaults({"entity": "Acme Corp", "metric": "Revenue", "period": "", "decimal": dec, "currency": cur})
                    for v in sorted(set(parts(P.norm_span(X)))):
                        total += 1
                        r = P.verify(lines, {"found": True, "quote": lines[-1], "value": v, "column": "", "scale": "", "currency": ""}, sp)
                        if r["status"] != "OK":
                            continue
                        w = want.get(dec) if isinstance(want, dict) else want
                        right = (w is not None and r["kind"] == "AMOUNT" and r["currency"] == "EUR" and int(r["exponent"]) == 2
                                 and int(r["minor_units"]) == w)
                        if not right:
                            wrong.append({"figure": X, "sentence": tmpl, "currency": cur, "decimal": dec, "value": v,
                                          "kind": r["kind"], "minor_units": str(r["minor_units"]), "read_currency": r["currency"],
                                          "exponent": r["exponent"]})
                        else:
                            right_once = True
        read_right += right_once
    figures_with_wrong = sorted({x["figure"] for x in wrong})
    return {"contract": path, "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(), "figures": len(CASES),
            "sentences": len(SENTS), "readings": total, "wrong_readings": len(wrong), "figures_with_a_wrong_reading": figures_with_wrong,
            "figures_with_a_true_value_read_right_at_least_once": [read_right, sum(1 for c in CASES if c[1] is not None)],
            "wrong_sample": wrong[:200]}


def main() -> int:
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        out = args[args.index("--out") + 1]
        args = [a for a in args if a not in ("--out", out)]
    results = [sweep(p) for p in args]
    for r in results:
        print(f"{r['contract']} ({r['sha256'][:12]}): {r['readings']} readings over {r['figures']} figures, "
              f"{r['wrong_readings']} wrong (over {len(r['figures_with_a_wrong_reading'])} figures); figures with a true value read "
              f"right at least once: {r['figures_with_a_true_value_read_right_at_least_once'][0]} of "
              f"{r['figures_with_a_true_value_read_right_at_least_once'][1]}")
    if out:
        Path(out).write_text(json.dumps({"tool": "tools/edge_sweep.py", "runs": results}, indent=1, ensure_ascii=False))
    return 1 if results and results[0]["wrong_readings"] else 0


if __name__ == "__main__":
    sys.exit(main())
