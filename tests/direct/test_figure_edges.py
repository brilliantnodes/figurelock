"""Steward rejection (17 Dec 2026): in "Acme revenue was .5 EUR." the leading decimal mark was a separate symbol,
so widening the model's ".5 EUR" kept only "5 EUR" and validators agreed on 500 cents instead of 50; a gate with a
100-cent threshold paid instead of refunding. A leading "." or "," followed by digits is now part of the number.

The same root cause (code dropping something written right against the figure) was then swept for the whole
figure edge: whatever part of the written figure the model points at, code reads the whole figure or abstains.
Hyphens are not signs ("5-million", "mid-5 million"), a scale letter after a space is not dropped ("EUR 5 m"),
approximation and comparison marks and words make the reading abstain ("~EUR 5 million", "EUR 5 million or more"),
letters, digits or separators glued to the figure ("5e6", "5x", "…5", "1·5") make it abstain, and so do brackets
around a figure in a sentence ("Acme revenue (EUR 5 million) was flat" is an aside, not a negative)."""
import json

import pytest

from tests.direct.common import P, URL, sj, serve  # noqa: F401
from tests.direct.test_consumer import w, open_gate, at  # noqa: F401
from tests.direct.test_verify import ab

ACME = "Acme"


def prose(P, sentence, value, decimal="auto", currency="", entity=ACME, **kw):
    html = f"<html><body><h1>{entity}</h1><p>{sentence}</p></body></html>"
    lines, _ = P.clean_page(P.html_to_text(html))
    spec = {"entity": entity, "metric": "Revenue", "period": "", "decimal": decimal, "currency": currency}
    spec.update(kw)
    ans = {"found": True, "quote": lines[-1], "value": value, "column": "", "scale": "", "currency": ""}
    return P.verify(lines, ans, P.spec_defaults(spec))


def eur(r, cents):
    assert r["status"] == "OK" and r["kind"] == "AMOUNT" and r["currency"] == "EUR" and r["exponent"] == 2 \
        and int(r["minor_units"]) == cents, r


# ---- the steward's case, first through the parser, then through the contract and CovenantGate


@pytest.mark.parametrize("value", [".5 EUR", ".5", "5", "5 EUR"])
@pytest.mark.parametrize("decimal", ["auto", "."])
def test_steward_case_leading_decimal_is_kept(P, value, decimal):
    eur(prose(P, "Acme revenue was .5 EUR.", value, decimal=decimal), 50)


def test_steward_case_comma_decimal_page_abstains(P):
    ab(prose(P, "Acme revenue was .5 EUR.", ".5 EUR", decimal=","), "A_BAD_GROUPING")


def test_steward_case_gate_refunds_at_100_cents(w):
    page = "<html><body><h1>Acme</h1><p>Acme revenue was .5 EUR.</p></body></html>"
    model = {"found": True, "quote": "Acme revenue was .5 EUR.", "value": ".5 EUR", "column": "", "scale": "", "currency": ""}
    serve(w, page, model)
    rid = w.fl.request_and_read(URL, sj(entity=ACME, period="", max_age_minutes=600))["id"]
    v = w.fl.get_value(rid)
    assert v["status"] == "OK" and v["minor_units"] == "50" and v["currency"] == "EUR" and v["exponent"] == 2, v
    g = open_gate(w, rid, threshold="100", minutes=180)
    at(w, 3600 * 11)  # past max age: the gate needs a fresh reading made after it opened
    serve(w, page, model)
    w.fl.read(rid)
    out = w.gate.settle(g)
    assert out["outcome"] == "BELOW_THRESHOLD" and out["to"] == w.funder_hex, out
    assert out["reading"]["minor_units"] == "50", out


# ---- leading decimal marks


@pytest.mark.parametrize("sentence,value,decimal,cents", [
    ("Acme revenue was EUR .5.", "EUR .5", "auto", 50),
    ("Acme revenue was €.75 million.", "€.75 million", ".", 75_000_000),
    ("Acme revenue was .75 million EUR.", ".75", "auto", 75_000_000),
    ("Acme revenue was EUR -.5 million.", "5", "auto", -50_000_000),
    ("Acme revenue was EUR .25bn.", "25", "auto", 25_000_000_000),
    ("Acme revenue was ,5 EUR.", ",5", ",", 50),
    ("Acme revenue was EUR ,5 Mio.", "5", "auto", 50_000_000),
    ("Acme revenue was .500 EUR.", ".500", "auto", 50),
])
def test_leading_decimal_forms(P, sentence, value, decimal, cents):
    eur(prose(P, sentence, value, decimal=decimal), cents)


@pytest.mark.parametrize("sentence,value", [
    ("Acme revenue was ,5 EUR.", ",5"),                  # comma decimal on a request fixed to "."
    ("Acme revenue was .500,5 EUR.", ".500,5"),
    ("Acme revenue was EUR .5.5.", "5"),
    ("Acme revenue was EUR …5.", "5"),                   # an ellipsis: digits left out
    ("Acme revenue was EUR 5….", "5"),
])
def test_leading_or_repeated_separators_that_are_not_a_number_abstain(P, sentence, value):
    r = prose(P, sentence, value, decimal=".")
    assert r["status"] == "ABSTAIN", r


def test_leading_decimal_in_a_table_cell(P):
    html = ("<html><body><h1>Acme</h1><table><tr><th></th><th>2026</th></tr>"
            "<tr><td>Revenue (EUR)</td><td>.5</td></tr></table></body></html>")
    lines, _ = P.clean_page(P.html_to_text(html))
    ans = {"found": True, "quote": "Revenue (EUR) | .5", "value": ".5", "column": "2026", "scale": "", "currency": ""}
    eur(P.verify(lines, ans, P.spec_defaults({"entity": ACME, "metric": "Revenue", "period": "2026", "decimal": "."})), 50)


def test_tokens_keep_a_leading_decimal_mark(P):
    assert [t[1] for t in P.tokens(".5 EUR")] == [".5", "EUR"]
    assert [t[1] for t in P.tokens("€.75m")] == ["€", ".75", "m"]
    assert [t[1] for t in P.tokens("1.5")] == ["1.5"]
    assert [t[1] for t in P.tokens("5..5")] == ["5", ".", ".", "5"]   # not a decimal after another separator
    assert [t[1] for t in P.tokens("...5")] == [".", ".", ".", "5"]   # an ellipsis is not a decimal mark
    assert [t[1] for t in P.tokens("€'000")] == ["€", "'", "000"]     # the thousands marker is unchanged


# ---- the rest of the figure's edge


@pytest.mark.parametrize("sentence,value,code", [
    ("Acme revenue was EUR 5-million.", "5", "A_UNPARSEABLE"),        # hyphen, not a trailing minus
    ("Acme revenue was a EUR 5-year high.", "EUR 5", "A_UNPARSEABLE"),
    ("Acme revenue was EUR mid-5 million.", "5 million", "A_UNPARSEABLE"),  # hyphen, not a minus sign
    ("Acme revenue was EUR-5 million.", "5 million", "A_UNPARSEABLE"),     # a hyphen glued to the currency: not "EUR -5"
    ("Acme revenue was EUR 5- million.", "5", "A_BAD_SIGN"),           # a trailing minus ends the figure
    ("Acme revenue was EUR 5 m.", "EUR 5", "A_SCALE_AMBIGUOUS"),       # never read as EUR 5
    ("Acme revenue was EUR 5 k.", "5", "A_SCALE_AMBIGUOUS"),
    ("Acme revenue was ~EUR 5 million.", "EUR 5 million", "A_APPROXIMATE"),
    ("Acme revenue was ~ EUR 5 million.", "5", "A_APPROXIMATE"),
    ("Acme revenue was ≈EUR 5 million.", "5", "A_APPROXIMATE"),
    ("Acme revenue was EUR <5 million.", "5", "A_APPROXIMATE"),
    ("Acme revenue was EUR 5+ million.", "5", "A_UNPARSEABLE"),
    ("Acme revenue was EUR 5e6.", "5", "A_UNPARSEABLE"),
    ("Acme revenue was EUR 5x.", "EUR 5", "A_UNPARSEABLE"),
    ("Acme revenue was EUR 1·5 million.", "5 million", "A_UNPARSEABLE"),
    ("Acme revenue was EUR 1½ million.", "1", "A_UNPARSEABLE"),
    ("Acme revenue was EUR 5/6 million.", "5", "A_UNPARSEABLE"),
    ("Acme revenue was #5 EUR.", "5 EUR", "A_UNPARSEABLE"),
    ("Acme revenue was minus EUR 5 million.", "EUR 5 million", "A_SIGN_WORD"),
    ("Acme revenue (EUR 5 million) was flat.", "EUR 5 million", "A_BAD_SIGN"),  # an aside, not a negative
    ("Acme revenue was EUR (.5) million.", ".5", "A_BAD_SIGN"),
    ("Acme revenue was (EUR 5 million).", "5", "A_BAD_SIGN"),
])
def test_figure_edges_abstain(P, sentence, value, code):
    ab(prose(P, sentence, value), code)


@pytest.mark.parametrize("phrase", [
    "EUR 5 million or more", "in excess of EUR 5 million", "below EUR 5 million", "exceeding EUR 5 million",
    "EUR 5 million at most", "upwards of EUR 5 million", "EUR 5 million plus", "EUR 5 million and above",
    "EUR 5 million or less", "beyond EUR 5 million", "an approximate EUR 5 million", "EUR 5 million (approx.)",
    "EUR 5 million or so", "EUR 5 million give or take", "close to EUR 5 million", "a minimum of EUR 5 million",
])
def test_bounds_and_estimates_in_the_sentence_abstain(P, phrase):
    ab(prose(P, f"Acme revenue was {phrase}.", "5"), "A_APPROXIMATE")


def test_bound_word_asked_for_by_must_include_is_allowed(P):
    eur(prose(P, "Acme revenue was EUR 5 million plus.", "5", must_include=["plus"]), 500_000_000)


@pytest.mark.parametrize("sentence,value,cents", [
    ("Acme revenue was EUR 5 million.", "5", 500_000_000),
    ("Acme revenue was EUR 5 million (restated).", "EUR 5 million", 500_000_000),
    ("Acme revenue was EUR 1.5 million.", "1.5", 150_000_000),
    ("Acme revenue was €5bn.", "5", 500_000_000_000),
    ("Acme revenue was 5 billion euros.", "5 billion", 500_000_000_000),
    ("Acme revenue was EUR 5k.", "5k", 500_000),
    ("Acme revenue was EUR5m.", "5", 500_000_000),
    ("Acme revenue was EUR 5 mn.", "5", 500_000_000),
    ("Acme revenue was EUR -5 million.", "5", -500_000_000),
    ("Acme revenue was EUR 5 million, a record.", "5", 500_000_000),
    ("Acme revenue was EUR 5 million¹.", "5", 500_000_000),
])
def test_plain_figures_are_still_read(P, sentence, value, cents):
    eur(prose(P, sentence, value), cents)


# ---- the whole class: any sub-span of the written figure gives the true value or an abstention


FIGURES = [
    (".5 EUR", {"auto": 50, ".": 50}), ("EUR .5", {"auto": 50, ".": 50}), ("€.75 million", {"auto": 75_000_000, ".": 75_000_000}),
    ("-.5 EUR", {"auto": -50, ".": -50}), ("EUR (.5) million", {}), ("(EUR 5 million)", {}),
    (",5 EUR", {"auto": 50, ",": 50}), ("EUR 1.5 million", {"auto": 150_000_000, ".": 150_000_000}),
    ("EUR 5 m", {}), ("EUR 5-million", {}), ("EUR mid-5 million", {}), ("~EUR 5 million", {}), ("EUR 5e6", {}),
    ("EUR …5", {}), ("EUR 1·5 million", {}), ("EUR 5- million", {}), ("EUR 5 million or more", {}),
]


@pytest.mark.parametrize("figure,truth", FIGURES)
def test_every_sub_span_gives_the_figure_or_abstains(P, figure, truth):
    sentence = f"Acme revenue was {figure}."
    x = P.norm_span(figure)
    spans = {x[i:j] for i in range(len(x)) for j in range(i + 1, len(x) + 1) if any(c.isdigit() for c in x[i:j]) and x[i:j] == x[i:j].strip()}
    for decimal in ("auto", ".", ","):
        for currency in ("", "EUR"):
            for v in spans:
                r = prose(P, sentence, v, decimal=decimal, currency=currency)
                if r["status"] == "OK":
                    assert decimal in truth, (v, decimal, currency, r)
                    eur(r, truth[decimal])


# ---- the Studio pages (docs/edges/) give the expected result with a careful answer


@pytest.mark.parametrize("file,entity,value,status,reason,cents", [
    ("e01-leading-decimal.html", "Acme", ".5 EUR", "OK", "", 50),
    ("e02-spaced-scale-letter.html", "Fenwick Lowe Holdings plc", "EUR 5 m", "ABSTAIN", "A_SCALE_AMBIGUOUS", 0),
    ("e03-bracketed-aside.html", "Tallis Reach Foods AG", "EUR 5 million", "ABSTAIN", "A_BAD_SIGN", 0),
    ("e04-bound.html", "Corrin Vale Energy SE", "EUR 5 million", "ABSTAIN", "A_APPROXIMATE", 0),
])
def test_edge_pages(P, file, entity, value, status, reason, cents):
    from tests.direct.common import ROOT
    lines, _ = P.clean_page(P.html_to_text((ROOT / "docs" / "edges" / file).read_text()))
    ans = {"found": True, "quote": lines[-1], "value": value, "column": "", "scale": "", "currency": ""}
    r = P.verify(lines, ans, P.spec_defaults({"entity": entity, "metric": "Revenue", "period": ""}))
    assert r["status"] == status and r["reason"] == reason, r
    if status == "OK":
        eur(r, cents)
