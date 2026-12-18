"""Steward rejection (17 Dec 2026): "Acme revenue was .5 EUR." with the verbatim value ".5 EUR". The tokenizer
split the leading decimal mark from its digits, so widening kept "5 EUR" and validators agreed on 500 cents
instead of 50. Since 18 Dec 2026 (strict mode) figures in prose are never stored; in a table cell a leading
decimal mark belongs to the number: ".5" is 0.5 where the page writes "." for
decimals (or no page convention is known), ",5" is 0.5 only on a decimal-comma page, and a mark glued to a word
("No.5", "EUR.5") makes the reading abstain."""
import pytest

from tests.direct.common import P  # noqa: F401
from tests.direct.test_verify import V_, A, ab, ok, tbl


def cell(P, value_cell, value, **kw):
    """The figure in a table cell (strict mode, 18 Dec 2026, reads tables only)."""
    kw.setdefault("period", "2026")
    return V_(P, tbl([("Revenue", value_cell)], head=("", "2026")), A(value, "Revenue | " + value_cell), **kw)


def test_steward_case_leading_dot_keeps_its_value(P):
    ok(cell(P, ".5 EUR", ".5 EUR"), 50)
    # the steward's own page states it in a sentence: strict mode never stores a figure read from prose
    ab(V_(P, "<p>Vellacourt Foods revenue was .5 EUR.</p>", A(".5 EUR", "Vellacourt Foods revenue was .5 EUR"), period=""), "A_PROSE")


@pytest.mark.parametrize("value", ["5 EUR", "5", ".5", ".5 EUR"])
def test_any_span_the_model_gives_reads_the_whole_cell(P, value):
    # the model may point at the digits alone; code reads the whole cell, dot included
    ok(cell(P, ".5 EUR", value), 50)


@pytest.mark.parametrize("value_cell,minor", [
    ("€.50", 50),
    ("EUR .05", 5),
    ("(.5)", -50),
    ("-.75 EUR", -75),
    ("EUR .5m", 50000000),
])
def test_leading_decimal_forms(P, value_cell, minor):
    kw = {"currency": "EUR"} if value_cell == "(.5)" else {}
    ok(cell(P, value_cell, value_cell, **kw), minor)


@pytest.mark.parametrize("value_cell", ["(.5) EUR", ".5 million EUR"])
def test_leading_decimal_in_a_format_that_is_not_plain_abstains(P, value_cell):
    ab(cell(P, value_cell, value_cell), "A_NOT_PLAIN")


def test_leading_decimal_beyond_minor_units_abstains(P):
    ab(cell(P, ".505 EUR", ".505 EUR"), "A_PRECISION")


@pytest.mark.parametrize("value_cell", ["EUR.5", "No.5 EUR"])  # mark glued to a word: abbreviation or decimal?
def test_mark_glued_to_a_word_abstains(P, value_cell):
    r = cell(P, value_cell, value_cell)
    assert r["status"] == "ABSTAIN", r


def test_leading_comma_only_on_a_decimal_comma_page(P):
    ab(cell(P, ",5 EUR", ",5 EUR"), "A_SEPARATOR_AMBIGUOUS")
    ok(cell(P, ",5 EUR", ",5 EUR", decimal=","), 50)
    ab(cell(P, ".5 EUR", ".5 EUR", decimal=","), "A_SEPARATOR_AMBIGUOUS")


def test_leading_mark_followed_by_more_groups_abstains(P):
    ab(cell(P, ".5.000 EUR", ".5.000 EUR"), "A_SEPARATOR_AMBIGUOUS")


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
