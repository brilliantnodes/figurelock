"""Independent check of the 17 Dec fix (a separate Artificial Intelligence Agent, given the code and the steward's text):
the edge test was a list of forbidden characters, so other marks touching a prose figure were dropped, and other parts
of the written figure could still be left out. Every case below read a wrong exact figure before this change (in main
too). The rules now:

* what may touch a prose figure is an allowlist (an opening bracket or quote on the left; a closing mark, or sentence
  punctuation followed by a space or the end, on the right); anything else abstains;
* across a space, the left neighbour must be a word or a listed punctuation mark; a dash is punctuation, never a sign;
* a fraction or multiplier word right before the figure ("point five million", "a third of a million") abstains;
* a scale word right after the figure that the figure did not take ("Millionen", "crore", "mil", a footnote then
  "m", "E6") abstains, and code must cover at least what the model pointed at;
* an unknown currency sign, code or name next to the figure abstains instead of taking the requested currency;
* bound phrases count when they touch the figure ("upward of", "or higher"), not anywhere in the sentence ("under
  IFRS", "plus VAT", "more than last year" read as before);
* "1.234,56- EUR" (a trailing minus before a currency) reads negative, as before the first fix;
* a literal caret is never a footnote mark, and a superscript glued to a following digit ("1²5") is not one either."""
import pytest

from tests.direct.common import P, URL, sj, serve  # noqa: F401
from tests.direct.test_consumer import w, open_gate, at  # noqa: F401
from tests.direct.test_figure_edges import prose, eur

M = 500_000_000  # EUR 5 million in cents


def abstains(r):
    assert r["status"] == "ABSTAIN", r


@pytest.mark.parametrize("sentence,value", [
    ("Acme revenue was point five million euros.", "five million euros"),
    ("Acme revenue was one point five million euros.", "five million euros"),
    ("Acme revenue was zero point five million euros.", "five million euros"),
    ("Acme revenue was one point five EUR.", "five EUR"),
    ("Acme revenue was a third of a million euros.", "a million euros"),
    ("Acme revenue was one-tenth of a million euros.", "a million euros"),
    ("Acme revenue was a fraction of a million euros.", "a million euros"),
    ("Acme revenue was one hundredth of five million euros.", "five million euros"),
    ("Acme revenue was twice EUR 5 million.", "EUR 5 million"),
])
def test_h1_parts_and_multiples_abstain(P, sentence, value):
    abstains(prose(P, sentence, value))


@pytest.mark.parametrize("sentence,value", [
    ("Acme revenue – EUR 5 million.", "EUR 5 million"),
    ("Acme revenue – EUR 5 million.", "5"),
    ("Acme revenue - EUR 5 million.", "EUR 5 million"),
    ("Acme revenue (2026) - EUR 5 million.", "EUR 5 million"),
    ("Acme revenue: – EUR 5 million.", "EUR 5 million"),
    ("Acme revenue − EUR 5 million.", "EUR 5 million"),
    ("Acme revenue ‒ EUR 5 million.", "EUR 5 million"),
    ("Acme revenue – 5 million euros.", "5 million euros"),
    ("Acme revenue – five million euros.", "five million euros"),
    ("Acme revenue was EUR 2000 – 2500 thousand.", "2500"),
])
@pytest.mark.parametrize("currency", ["", "EUR"])
def test_h2_a_spaced_dash_is_never_a_sign(P, sentence, value, currency):
    r = prose(P, sentence, value, currency=currency)
    abstains(r)
    assert r["reason"] == "A_BAD_SIGN" or sentence.endswith("thousand.") or "five" in sentence, r


@pytest.mark.parametrize("sentence,value,currency", [
    ("Acme revenue was EUR 5 Millionen.", "EUR 5 Millionen", ""),
    ("Acme revenue was EUR 5 Milliarden.", "EUR 5", ""),
    ("Acme revenue was ₹450 crore.", "₹450 crore", ""),
    ("Acme revenue was Rs 450 crore.", "Rs 450 crore", "INR"),
    ("Acme revenue was $5 mil.", "$5 mil", "USD"),
    ("Acme revenue was USD 5 mill.", "USD 5", ""),
    ("Acme revenue was EUR 5 lakh.", "EUR 5", ""),
    ("Acme revenue was EUR 5 grand.", "EUR 5", ""),
    ("Acme revenue was EUR 5 MMM.", "EUR 5", ""),
    ("Acme revenue was EUR 5 Mds.", "EUR 5", ""),
    ("Acme revenue was EUR 5 ¹m.", "EUR 5", ""),
    ("Acme revenue was EUR 5¹ m.", "EUR 5", ""),
    ("Acme revenue was EUR 5 * m.", "EUR 5", ""),
    ("Acme revenue was EUR 5 E6.", "EUR 5", ""),
    ("Acme revenue was EUR 5 hundred.", "EUR 5", ""),
])
def test_h3_a_scale_word_the_figure_did_not_take_abstains(P, sentence, value, currency):
    abstains(prose(P, sentence, value, currency=currency))


@pytest.mark.parametrize("sentence,value", [
    ("Acme revenue was ∼EUR 5 million.", "EUR 5 million"),
    ("Acme revenue was ≃ EUR 5 million.", "EUR 5 million"),
    ("Acme revenue was 〜EUR 5 million.", "EUR 5 million"),
    ("Acme revenue was EUR ⩾5 million.", "5 million"),
    ("Acme revenue was EUR ≦5 million.", "5 million"),
    ("Acme revenue was ⁒5 EUR.", "5 EUR"),
    ("Acme revenue was ˗5 EUR.", "5 EUR"),
    ("Acme revenue was ∓5 EUR.", "5 EUR"),
    ("Acme revenue was ٫5 EUR.", "5 EUR"),
    ("Acme revenue was ‰5 EUR.", "5 EUR"),
    ("Acme revenue was = EUR 5 million.", "EUR 5 million"),
    ("Acme revenue was → EUR 5 million.", "EUR 5 million"),
    ("Acme revenue was EUR 5 million ∼", "EUR 5 million"),
    ("Acme revenue was EUR 5 million…", "EUR 5 million"),
    ("Acme revenue was EUR 5 million/year.", "EUR 5 million"),
])
def test_h4_anything_not_allowed_next_to_the_figure_abstains(P, sentence, value):
    abstains(prose(P, sentence, value))


@pytest.mark.parametrize("c", [chr(x) for x in (0x2248, 0x223C, 0x2243, 0x2A7E, 0x2052, 0x02D7, 0x2213, 0x066B, 0x2030, 0x00B1,
                                                 0x0024 + 0x20A4 - 0x24, 0x20BA, 0x20BD, 0x20A6, 0x20AA, 0x0E3F, 0x20B4, 0x20AB,
                                                 0x20B1, 0x00A4, 0x2116, 0x00B7, 0x2022, 0x00D7, 0x00F7, 0x2215, 0x2044, 0x0023,
                                                 0x0026, 0x0040, 0x003D, 0x007C, 0x005C, 0x2192, 0x25B2, 0x25BC, 0x2191, 0x2193)])
@pytest.mark.parametrize("template,value", [("Acme revenue was {c}5 million euros.", "5 million euros"),
                                            ("Acme revenue was EUR {c}5 million.", "5 million"),
                                            ("Acme revenue was EUR 5 million{c} in total.", "EUR 5 million")])
def test_h4_allowlist_sample(P, c, template, value):
    """A sample of symbols that are neither brackets, quotes nor sentence punctuation: none may touch a prose figure."""
    r = prose(P, template.format(c=c), value)
    if r["status"] == "OK":  # only a currency sign the parser knows may stand on the left of the number
        assert c in ("£",) and r["currency"] == "GBP", (c, r)


@pytest.mark.parametrize("sentence,value", [
    ("Acme revenue was ₺5 million.", "₺5 million"),
    ("Acme revenue was ₽5 million.", "₽5 million"),
    ("Acme revenue was ₦5 million.", "₦5 million"),
    ("Acme revenue was RUB 5 million.", "RUB 5 million"),
    ("Acme revenue was ARS 5 million.", "ARS 5 million"),
    ("Acme revenue was 5 million zł.", "5 million"),
    ("Acme revenue was 5 million lira.", "5 million"),
    ("Acme revenue was 5 million RUB.", "5 million"),
])
def test_h5_an_unknown_currency_never_takes_the_requested_one(P, sentence, value):
    r = prose(P, sentence, value, currency="EUR")
    abstains(r)
    assert r["reason"] in ("A_CURRENCY_AMBIGUOUS", "A_CURRENCY_MISMATCH", "A_UNPARSEABLE"), r


@pytest.mark.parametrize("currency", ["", "EUR"])
@pytest.mark.parametrize("sentence,value", [
    ("Acme revenue was ₺5 million.", "5 million"),
    ("Acme revenue was ₽ 5 million.", "5 million"),
    ("Acme revenue was ₿5 million.", "₿5 million"),
    ("Acme revenue was RUB 5 million.", "5 million"),
    ("Acme revenue was ARS 5.", "5"),
])
def test_h5_the_reason_names_the_unknown_currency(P, sentence, value, currency):
    """The model points only at the number: the unknown sign or code beside it still stops the reading, with a reason
    that says why (with the code check removed, "RUB 5 million" read as EUR 5 million under a EUR request)."""
    r = prose(P, sentence, value, currency=currency)
    abstains(r)
    assert r["reason"] == "A_CURRENCY_AMBIGUOUS", r


@pytest.mark.parametrize("sentence", [
    "Acme revenue was EUR 5 million or higher.",
    "Acme revenue was EUR 5 million or greater.",
    "Acme revenue was EUR 5 million or thereabouts.",
    "Acme revenue was EUR 5 million and counting.",
    "Acme revenue was EUR 5 million at least.",
    "Acme revenue was EUR 5 million plus.",
    "Acme revenue was upward of EUR 5 million.",
    "Acme revenue was as much as EUR 5 million.",
    "Acme revenue topped EUR 5 million.",
    "Acme revenue was on the order of EUR 5 million.",
    "Acme revenue was just shy of EUR 5 million.",
    "Acme revenue was more than EUR 5 million.",
    "Acme revenue was well over EUR 5 million.",
    "Acme revenue was EUR 5 million (est.).",
    "Acme revenue was roughly EUR 5 million, a record.",
    "Acme revenue, which grew, was approximately EUR 5 million.",
])
def test_h6_bounds_touching_the_figure_abstain(P, sentence):
    r = prose(P, sentence, "EUR 5 million")
    abstains(r)
    assert r["reason"] == "A_APPROXIMATE", r


@pytest.mark.parametrize("sentence", ["Acme revenue was EUR 5 million plus", "Acme revenue EUR 5 million plus"])
def test_h6_plus_at_the_end_of_the_line_is_a_bound(P, sentence):
    r = prose(P, sentence, "EUR 5 million")
    abstains(r)
    assert r["reason"] == "A_APPROXIMATE", r


@pytest.mark.parametrize("sentence", [
    "Acme revenue under IFRS was EUR 5 million.",
    "Acme revenue over the year was EUR 5 million.",
    "Acme revenue was EUR 5 million, most of it in Europe.",
    "Acme revenue was EUR 5 million plus VAT.",
    "Acme revenue was EUR 5 million, more than last year.",
    "Acme revenue was 'EUR 5 million'.",
    'Acme revenue was "EUR 5 million".',
    "Acme revenue was EUR 5 million (restated).",
    "Acme revenue: EUR 5 million",
    "Acme revenue was EUR 5 million<sup>1</sup>.",
    "Acme revenue was EUR 5 million!",
    "Acme revenue was [EUR 5 million].",
])
def test_m2_m3_plain_figures_still_read(P, sentence):
    eur(prose(P, sentence, "EUR 5 million"), M)


@pytest.mark.parametrize("sentence,value,decimal,cents,cur", [
    ("Acme revenue was 1.234,56- EUR.", "1.234,56- EUR", ",", -123456, "EUR"),
    ("Acme revenue was 1.234,56- EUR.", "1.234,56-", ",", -123456, "EUR"),
    ("Acme revenue was 1,234.56- USD.", "1,234.56- USD", ".", -123456, "USD"),
    ("Acme revenue was 5- EUR.", "5-", "auto", -500, "EUR"),
])
def test_m1_a_trailing_minus_before_a_currency_is_a_sign(P, sentence, value, decimal, cents, cur):
    r = prose(P, sentence, value, decimal=decimal)
    assert r["status"] == "OK" and int(r["minor_units"]) == cents and r["currency"] == cur, r


def test_m1_a_trailing_minus_before_a_scale_still_abstains(P):
    abstains(prose(P, "Acme revenue was EUR 5- million.", "EUR 5"))
    abstains(prose(P, "Acme revenue was 5- EUR million.", "5- EUR"))


@pytest.mark.parametrize("html,value", [
    ("Acme revenue was EUR 1<sup>2</sup>5 million.", "EUR 1"),
    ("Acme revenue was EUR 1^5 million.", "EUR 1"),
    ("Acme revenue was EUR 1²5 million.", "EUR 1"),
    ("Acme revenue was EUR 1²5 million.", "5 million"),
    ("Acme revenue was EUR 5 million^1.", "EUR 5 million"),
])
def test_carets_and_superscripts_inside_a_number_abstain(P, html, value):
    abstains(prose(P, html, value))


def test_code_reads_at_least_what_the_model_pointed_at(P):
    # the model's value runs past the figure the code would read: never read less than the model pointed at
    abstains(prose(P, "Acme revenue was EUR 5 Millionen.", "EUR 5 Millionen"))
    abstains(prose(P, "Acme revenue was EUR 5 mill.", "EUR 5 mill"))
    # words no other rule knows: without this check each one read EUR 5 (or EUR 5 million)
    abstains(prose(P, "Acme revenue was EUR 5 times.", "EUR 5 times"))
    abstains(prose(P, "Acme revenue was EUR 5 each.", "EUR 5 each"))
    abstains(prose(P, "Acme revenue was EUR 5 million net.", "EUR 5 million net"))
    # sentence punctuation and quote marks in the model's value may stay outside
    eur(prose(P, "Acme revenue was EUR 5 million.", "EUR 5 million."), M)
    eur(prose(P, 'Acme revenue was "EUR 5 million".', '"EUR 5 million"'), M)


def test_review_case_gate_end_to_end_spaced_dash(w):
    """The reviewer's end-to-end case: "Acme revenue – EUR 5 million." read -5 million and a 1,000,000.00 gate
    refunded although the true 5 million should pay. Now the reading abstains, so the gate cannot settle on it."""
    page = "<html><body><h1>Acme</h1><p>Acme revenue – EUR 5 million.</p></body></html>"
    model = {"found": True, "quote": "Acme revenue – EUR 5 million.", "value": "EUR 5 million", "column": "", "scale": "", "currency": ""}
    serve(w, page, model)
    rid = w.fl.request_and_read(URL, sj(entity="Acme", period="", max_age_minutes=600))["id"]
    v = w.fl.get_value(rid)
    assert v["status"] == "ABSTAIN" and v["minor_units"] in ("0", 0), v


# ---- second pass of the check (17 Dec 2026, on this branch): words touching a prose figure that make it a change, a
# comparison or a rate. Each of these read as revenue of EUR 5 million (or EUR 5) on main and on the first fix.

@pytest.mark.parametrize("sentence", [
    "Acme revenue was down EUR 5 million.",
    "Acme revenue rose by EUR 5 million.",
    "Acme revenue grew EUR 5 million.",
    "Acme revenue was a further EUR 5 million.",
    "Acme revenue was an additional EUR 5 million.",
    "Acme revenue showed an increase of EUR 5 million.",
    "Acme revenue was EUR 5 million higher than in 2024.",
    "Acme revenue was EUR 5 million more than last year.",
    "Acme revenue was EUR 5 million lower.",
    "Acme revenue was EUR 5 million up on last year.",
    "Acme revenue was EUR 5 million below zero.",
    "Acme revenue was EUR 5 million in the red.",
    "Acme revenue was EUR 5 million of growth.",
    "Acme revenue was EUR 5 million a month.",
    "Acme revenue was EUR 5 million monthly.",
])
def test_change_comparison_or_rate_touching_the_figure_abstains(P, sentence):
    r = prose(P, sentence, "EUR 5 million")
    abstains(r)
    assert r["reason"] == "A_PROSE_QUALIFIER", r


@pytest.mark.parametrize("sentence,value", [
    ("Acme revenue was EUR 5 each.", "EUR 5"),
    ("Acme revenue was EUR 5 apiece.", "EUR 5"),
    ("Acme revenue was EUR 5 a share.", "EUR 5"),
    ("Acme revenue was EUR 5 times.", "EUR 5"),
])
def test_a_rate_or_multiple_abstains(P, sentence, value):
    r = prose(P, sentence, value)
    abstains(r)
    assert r["reason"] == "A_PROSE_QUALIFIER", r


@pytest.mark.parametrize("sentence", [
    "Acme revenue was EUR 5 million plus for the year.",
    "Acme revenue was EUR 5 million plus in 2025.",
])
def test_plus_before_a_function_word_is_a_bound(P, sentence):
    r = prose(P, sentence, "EUR 5 million")
    abstains(r)
    assert r["reason"] == "A_APPROXIMATE", r


@pytest.mark.parametrize("sentence", [
    "Acme revenue was EUR 5 million, more than last year.",
    "Acme revenue was EUR 5 million, higher than in 2024.",
    "Acme revenue was EUR 5 million a year.",
    "Acme revenue was EUR 5 million over the year.",
    "Acme revenue was EUR 5 million under IFRS.",
    "Acme revenue was EUR 5 million plus VAT.",
    "Acme revenue was EUR 5 million in total.",
    "Acme revenue, down on a weak 2024, was EUR 5 million.",
    "Acme revenue grew in Europe and was EUR 5 million.",
    "Acme revenue was EUR 5 million upon review.",
    "Acme revenue was EUR 5 million lessened by nothing.",
])
def test_levels_with_change_words_elsewhere_still_read(P, sentence):
    eur(prose(P, sentence, "EUR 5 million"), M)


def test_must_include_lets_a_requested_change_word_through(P):
    # a request that asks for the change itself ("higher") gets it; without the request the reading abstains
    eur(prose(P, "Acme revenue was EUR 5 million higher.", "EUR 5 million", must_include=["higher"]), M)
    abstains(prose(P, "Acme revenue was EUR 5 million higher.", "EUR 5 million"))


# ---- the Studio pages of this check (docs/edges/e05-e08) abstain with a careful answer and with the pitfall answers

@pytest.mark.parametrize("file,entity,values,currency,reasons", [
    ("e05-spaced-dash.html", "Harrow Pell Logistics AG", ["EUR 5 million", "– EUR 5 million", "5 million"], "", {"A_BAD_SIGN"}),
    ("e06-unknown-scale-word.html", "Brisk Antler Mobility SE", ["EUR 5 Millionen", "EUR 5", "5"], "", {"A_SCALE_AMBIGUOUS"}),
    ("e07-change-not-level.html", "Quayle Marsh Foods plc", ["EUR 5 million", "5 million"], "", {"A_PROSE_QUALIFIER"}),
    ("e08-unknown-currency-sign.html", "Ostrel Vane Retail SE", ["₺5 million", "5 million", "5"], "EUR", {"A_CURRENCY_AMBIGUOUS"}),
])
def test_review_edge_pages(P, file, entity, values, currency, reasons):
    from tests.direct.common import ROOT
    lines, _ = P.clean_page(P.html_to_text((ROOT / "docs" / "edges" / file).read_text()))
    for value in values:
        ans = {"found": True, "quote": lines[-1], "value": value, "column": "", "scale": "", "currency": ""}
        r = P.verify(lines, ans, P.spec_defaults({"entity": entity, "metric": "Revenue", "period": "", "currency": currency}))
        assert r["status"] == "ABSTAIN" and r["reason"] in reasons, (value, r)
