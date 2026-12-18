"""Strict mode (18 Dec 2026). A steward simulation of the 17 Dec fix found ordinary pages on which FigureLock stored a wrong
number. FigureLock now reads only a table row labelled with the metric, whose value cell is one number in a plain format,
under scale statements that are stated as such; everything else abstains. Every case below is one of that simulation's
findings (or the same shape in a table) and must never give a wrong number."""
import pytest

from tests.direct.common import P  # noqa: F401
from tests.direct.test_verify import V_, A, ab, ok, tbl

ROWS = [("Revenue (€)", "12,450,000", "11,980,000")]


# ---- 1. narrative text never sets the scale


@pytest.mark.parametrize("around", [
    "<p>Amounts are rounded to the nearest thousand euros.</p>",
    "<h2>Results 2026</h2><p>Vellacourt Foods now serves millions of households across Europe.</p>",
    "<p>Thousands of new customers joined Vellacourt Foods in 2026.</p>",
    "<p>All amounts are rounded to the nearest million.</p>",
])
def test_a_narrative_scale_word_makes_it_abstain(P, around):
    ab(V_(P, around + tbl(ROWS) if "<h2>" in around or "Thousands" in around else tbl(ROWS) + around, A("12,450,000")), "A_SCALE_AMBIGUOUS")


def test_dividend_under_a_rounding_note(P):
    body = tbl([("Dividend per share (€)", "1.20", "1.10")]) + "<p>Amounts are rounded to the nearest thousand euros.</p>"
    ab(V_(P, body, A("1.20"), metric="Dividend per share"), "A_SCALE_AMBIGUOUS")


@pytest.mark.parametrize("statement,minor", [
    ("(in € thousands)", 1245000000), ("(€000)", 1245000000), ("in € millions", 1245000000000), ("(€m)", 1245000000000),
    ("Amounts in thousands of euros", 1245000000), ("(en milliers d'euros)", 1245000000), ("EUR thousand", 1245000000),
    ("TEUR", 1245000000),
])
def test_clean_scale_statements_still_apply(P, statement, minor):
    ok(V_(P, tbl([("Revenue", "12,450", "11,980")], caption=statement), A("12,450"), period="2026"), minor)


# ---- 3. scale words FigureLock does not apply


@pytest.mark.parametrize("caption", ["(₹ in crore)", "(₹ in lakh)", "Angaben in Millionen Euro", "Bedragen x € 1.000", "Amounts in EUR x 1,000",
                                     "Bedragen in miljoenen euro", "Valores em milhões de reais", "(MSEK)", "Montants en Md EUR", "(単位：百万円)"])
def test_unsupported_scale_words_abstain(P, caption):
    ab(V_(P, tbl([("Revenue", "1,234.50", "1,180.00")], caption=caption), A("1,234.50"), period="2026"), "A_SCALE_AMBIGUOUS")


def test_unsupported_scale_in_the_corner(P):
    ab(V_(P, tbl([("Revenue", "5,200", "4,900")], head=("MSEK", "2026", "2025")), A("5,200"), period="2026", currency="SEK"), "A_SCALE_AMBIGUOUS")


# ---- 4. sub-units of a currency


@pytest.mark.parametrize("label,head", [
    ("Dividend per share (pence)", ("", "2026", "2025")), ("Dividend per share (p)", ("", "2026", "2025")),
    ("Dividend per share", ("US cents", "2026", "2025")), ("Dividend per share", ("", "2026 (cents)", "2025 (cents)")),
    ("Dividend per share (Rappen)", ("", "2026", "2025")), ("Dividend per share (¢)", ("", "2026", "2025")),
])
def test_sub_units_abstain(P, label, head):
    ab(V_(P, tbl([(label, "12.5", "11.0")], head=head), A("12.5"), metric=label, period="2026", currency="GBP"), "A_CURRENCY_AMBIGUOUS")


def test_per_cent_is_not_a_cent(P):
    r = V_(P, tbl([("Operating margin (per cent)", "14.6", "13.9")]), A("14.6"), metric="Operating margin", period="2026", kind="PERCENT")
    assert r["status"] == "OK" and r["minor_units"] == 146000, r


@pytest.mark.parametrize("value_cell", ["12.5p", "45¢", "45 cents"])
def test_sub_unit_in_the_value_cell(P, value_cell):
    r = V_(P, tbl([("Dividend per share", value_cell, "1")]), A(value_cell), metric="Dividend per share", period="2026", currency="GBP")
    assert r["status"] == "ABSTAIN", r


# ---- 5. dates and times never fix the decimal mark


def test_german_short_dates_in_the_table(P):
    rows = [("Berichtszeitraum", "1.1.–31.12.", "1.1.–31.12."), ("Umsatzerlöse", "1.234", "1.180")]
    ab(V_(P, tbl(rows, head=("in Mio. EUR", "2026", "2025")), A("1.234"), metric="Umsatzerlöse", period="2026", decimal="auto"),
       "A_SEPARATOR_AMBIGUOUS")


def test_german_date_and_time_in_the_section(P):
    body = ("<h2>Konzern</h2><p>Telefonkonferenz am 15.03. um 10.30 Uhr; Stichtag 31.12.</p>" +
            tbl([("Umsatz", "1.234", "1.180")], head=("in Mio. EUR", "2026", "2025")))
    ab(V_(P, body, A("1.234"), metric="Umsatz", period="2026", decimal="auto"), "A_SEPARATOR_AMBIGUOUS")


# ---- 6. a basis-point mark anywhere around a % figure


@pytest.mark.parametrize("head,caption", [(("in bp", "2026", "2025"), ""), (("bp", "2026", "2025"), ""), (("", "2026", "2025"), "Spreads (in bp)"),
                                          (("", "2026", "2025"), "Spreads in bp"), (("BPS", "2026", "2025"), "")])
def test_bp_near_a_percent_cell_abstains(P, head, caption):
    ab(V_(P, tbl([("Spread", "1.00%", "0.90%")], head=head, caption=caption), A("1.00%"), metric="Spread", period="2026", kind="PERCENT"),
       "A_UNIT_CONFLICT")


def test_bp_plc_is_not_a_unit(P):
    r = V_(P, tbl([("Spread", "1.00%", "0.90%")], caption="Spreads against BP plc bonds"), A("1.00%"), metric="Spread", period="2026",
           kind="PERCENT")
    assert r["status"] == "OK" and r["minor_units"] == 10000, r


# ---- 10. table shapes the text does not show


def test_rowspan_header_abstains(P):
    body = ("<table><tr><th rowspan=2>€ millions</th><th colspan=2>2026</th><th colspan=2>2025</th></tr>"
            "<tr><th>Q4</th><th>Full year</th><th>Q4</th><th>Full year</th></tr>"
            "<tr><td>Revenue</td><td>3,100.5</td><td>12,450.5</td><td>2,900.5</td><td>11,980.5</td></tr></table>")
    for v in ("3,100.5", "12,450.5"):
        ab(V_(P, body, A(v), period="2026", must_include=["Full year"]), "A_TABLE_SHAPE")


def test_stacked_values_in_one_cell_abstain(P):
    body = "<table><tr><th></th><th>2026</th></tr><tr><td>Revenue</td><td>450<br>380</td></tr></table>"
    for v in ("450 380", "450", "450380"):
        r = V_(P, body, A(v), period="2026", currency="EUR")
        assert r["status"] == "ABSTAIN", (v, r)


def test_a_line_break_in_a_label_is_harmless(P):
    body = "<table><tr><th></th><th>2026</th></tr><tr><td>Revenue<br>(€ thousands)</td><td>12,450</td></tr></table>"
    ok(V_(P, body, A("12,450"), period="2026"), 1245000000)


@pytest.mark.parametrize("col", ["YTD 2026", "2026E", "FY2026e", "LTM 2026", "9M 2026", "2026F", "Projected 2026"])
def test_part_period_and_estimate_columns(P, col):
    body = tbl([("Revenue", "12,450", "11,980")], head=("in € thousands", col, "2025"))
    r = V_(P, body, A("12,450"), period="2026")
    assert r["status"] == "ABSTAIN", (col, r)


# ---- the value cell must be plain


@pytest.mark.parametrize("value_cell", ["12.4 m", "€40-million", "5-6", "1.2e6", "EUR 5.2 m", "approx. 12,450", "< 12,450", "12,450 or more",
                                        "below 12,450", "minus 12,450", "1½", "12,450 (2025: 11,980)", "12,450/11,980", "~12,450", "- 12,450",
                                        "(−12,450)", "€12,450 EUR"])
def test_value_cells_that_are_not_plain_never_give_a_number(P, value_cell):
    r = V_(P, tbl([("Revenue", value_cell, "1")], caption="(in € thousands)"), A(value_cell), period="2026")
    assert r["status"] == "ABSTAIN", (value_cell, r)


@pytest.mark.parametrize("value_cell,minor", [
    ("12,450", 1245000000), ("€12,450", 1245000000), ("(12,450)", -1245000000), ("−12,450", -1245000000), ("12,450-", -1245000000),
    ("12,450 €", 1245000000), ("EUR 12,450", 1245000000), ("12,450^1", 1245000000), ("12,450 (a)", 1245000000), ("12,450*", 1245000000),
])
def test_plain_value_cells(P, value_cell, minor):
    ok(V_(P, tbl([("Revenue", value_cell, "1")], caption="(in € thousands)"), A("12,450"), period="2026"), minor)


def test_plain_value_helper(P):
    for c in ("12,450", "(12,450)", "€12.4m", "−EUR 5", "1.00%", "100 bp", "12,450 EUR", ".5", "12,345-", "12,345 (a)"):
        assert P.plain_value(c), c
    for c in ("12.4 m", "5-6", "12p", "450 [br] 380", "1.2e6", "- 5", "(−5)", "EUR.5", "€ € 5", "5 5", "", "(5", "5)"):
        assert not P.plain_value(c), c


def test_strict_problem_helper(P):
    for t in ("(in € thousands)", "€m", "EUR million", "TEUR", "Revenue", "(€000)", "Thousands", "in millions of euros", "per cent", ""):
        assert P.strict_problem(t) == "", t
    for t, why in (("millions of households", "A_SCALE_AMBIGUOUS"), ("rounded to the nearest thousand", "A_SCALE_AMBIGUOUS"),
                   ("₹ in crore", "A_SCALE_AMBIGUOUS"), ("x 1,000", "A_SCALE_AMBIGUOUS"), ("百万円", "A_SCALE_AMBIGUOUS"),
                   ("US cents", "A_CURRENCY_AMBIGUOUS"), ("(p)", "A_CURRENCY_AMBIGUOUS")):
        assert P.strict_problem(t) == why, t


# ---- mutation check (18 Dec 2026): cases that tell the remaining rules apart


def test_a_percent_note_without_the_unit_stated_does_not_touch_an_amount(P):
    body = tbl([("Revenue", "12,450", "11,980")], caption="(in € thousands)") + "<p>% change is calculated on unrounded figures.</p>"
    ok(V_(P, body, A("12,450"), period="2026"), 1245000000)


def test_a_unit_note_with_a_figure_of_its_own_does_not_touch_an_amount(P):
    body = tbl([("Revenue", "12,450", "11,980")], caption="(in € thousands)") + "<p>Margin (in %) was 14.6 in 2026.</p>"
    ok(V_(P, body, A("12,450"), period="2026"), 1245000000)


def test_a_unit_note_with_only_a_date_makes_an_amount_abstain(P):
    body = tbl([("Revenue", "12,450", "11,980")], caption="(in € thousands)") + "<p>Ratios (in %) as at 31/12/2026.</p>"
    ab(V_(P, body, A("12,450"), period="2026"), "A_KIND")


def test_the_decimal_convention_is_the_tables_own(P):
    rows = [("Umsatzerlöse", "12.450", "11.980"), ("Personal", "(2.104,5)", "(2.011,2)"), ("Abschreibungen", "(412,8)", "(398,1)")]
    body = "<p>Website version 452.5</p>" + tbl(rows, caption="GuV (in TEUR)")
    ok(V_(P, body, A("12.450"), metric="Umsatzerlöse", period="2026", decimal="auto"), 1245000000)


def test_an_amount_reads_only_the_nearest_section_row(P):
    # strict mode 2: section rows between figures of a table with a stated scale make the table one FigureLock does not
    # read (which panel's units govern is not read), so both readings abstain
    rows = [("Ratios (%)", "", ""), ("Margin", "14.6", "13.9"), ("Amounts", "", ""), ("Revenue", "12,450", "11,980")]
    ab(V_(P, tbl(rows, caption="(in € thousands)"), A("12,450"), period="2026"), "A_TABLE_SHAPE")
    rows[2] = ("Other", "–", "–")
    r = V_(P, tbl(rows, caption="(in € thousands)"), A("12,450"), period="2026")
    assert r["status"] == "ABSTAIN", r
