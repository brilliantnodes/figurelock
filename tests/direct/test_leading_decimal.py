"""Steward rejection (17 Dec 2026): "Acme revenue was .5 EUR." with the verbatim value ".5 EUR". The tokenizer
split the leading decimal mark from its digits, so widening kept "5 EUR" and validators agreed on 500 cents
instead of 50. A leading decimal mark now belongs to the number: ".5" is 0.5 where the page writes "." for
decimals (or no page convention is known), ",5" is 0.5 only on a decimal-comma page, and a mark glued to a word
("No.5", "EUR.5") makes the reading abstain."""
import pytest

from tests.direct.common import P  # noqa: F401
from tests.direct.test_verify import V_, A, ab, ok, tbl


def prose(P, sentence, value, quote=None, **kw):
    kw.setdefault("period", "")
    return V_(P, f"<p>{sentence}</p>", A(value, quote or sentence.rstrip(".")), **kw)


def test_steward_case_leading_dot_keeps_its_value(P):
    ok(prose(P, "Vellacourt Foods revenue was .5 EUR.", ".5 EUR"), 50)


@pytest.mark.parametrize("value", ["5 EUR", "5", ".5", ".5 EUR"])
def test_any_span_the_model_gives_widens_to_the_whole_number(P, value):
    # the model may point at the digits alone; code widens to the figure written there, dot included
    ok(prose(P, "Vellacourt Foods revenue was .5 EUR.", value), 50)


@pytest.mark.parametrize("sentence,value,minor", [
    ("Vellacourt Foods revenue was €.50.", "€.50", 50),
    ("Vellacourt Foods revenue was EUR .05.", "EUR .05", 5),
    ("Vellacourt Foods revenue was (.5) EUR.", "(.5) EUR", -50),
    ("Vellacourt Foods revenue was -.75 EUR.", "-.75 EUR", -75),
    ("Vellacourt Foods revenue was .5 million EUR.", ".5 million EUR", 50000000),
    ("Vellacourt Foods revenue was EUR .5m.", "EUR .5m", 50000000),
])
def test_leading_decimal_forms(P, sentence, value, minor):
    ok(prose(P, sentence, value), minor)


def test_leading_decimal_beyond_minor_units_abstains(P):
    ab(prose(P, "Vellacourt Foods revenue was .505 EUR.", ".505 EUR"), "A_PRECISION")


@pytest.mark.parametrize("sentence,value", [
    ("Vellacourt Foods revenue was EUR.5.", "EUR.5"),      # mark glued to a word: abbreviation or decimal?
    ("Vellacourt Foods revenue was No.5 EUR.", "No.5 EUR"),
])
def test_mark_glued_to_a_word_abstains(P, sentence, value):
    r = prose(P, sentence, value)
    assert r["status"] == "ABSTAIN", r


def test_leading_comma_only_on_a_decimal_comma_page(P):
    ab(prose(P, "Vellacourt Foods revenue was ,5 EUR.", ",5 EUR"), "A_SEPARATOR_AMBIGUOUS")
    ok(prose(P, "Vellacourt Foods revenue was ,5 EUR.", ",5 EUR", decimal=","), 50)
    ab(prose(P, "Vellacourt Foods revenue was .5 EUR.", ".5 EUR", decimal=","), "A_SEPARATOR_AMBIGUOUS")


def test_leading_mark_followed_by_more_groups_abstains(P):
    ab(prose(P, "Vellacourt Foods revenue was .5.000 EUR.", ".5.000 EUR"), "A_SEPARATOR_AMBIGUOUS")


def test_table_cell_with_leading_dot(P):
    body = tbl([("Revenue", ".5", "0.4")], head=("EUR", "2026", "2025"))
    ok(V_(P, body, A(".5", "Revenue | .5 | 0.4"), period="2026"), 50)
    ok(V_(P, body, A("5", "Revenue | .5 | 0.4"), period="2026"), 50)


def test_tokens_keep_the_leading_mark(P):
    assert [t[1] for t in P.tokens("was .5 EUR") if t[0] == "NUM"] == [".5"]
    assert [t[1] for t in P.tokens("1.5 and 2,5") if t[0] == "NUM"] == ["1.5", "2,5"]
    assert P.parse_core(".5", "auto") == ("", 5, 1)
    assert P.parse_core(".5", ".") == ("", 5, 1)
    assert P.parse_core(".5", ",")[0] == "A_SEPARATOR_AMBIGUOUS"
    assert P.parse_core(",5", "auto")[0] == "A_SEPARATOR_AMBIGUOUS"
    assert P.parse_core(",5", ",") == ("", 5, 1)
