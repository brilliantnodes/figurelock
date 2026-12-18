"""Steward rejection (16 Dec 2026): a heading row that carries a date ("As of | 31/12/2026 (basis points)") was
taken for a data row, so its unit was never read and "1.00%" under it was stored as OK. Every row above the figure
in its table that reads as a heading is now checked: it never sets the unit, but a unit it states that disagrees
makes the reading abstain. The cases below are the steward's and those an independent review found after it
(dated, fiscal and footnoted headings, group headings, section rows, headings above the table)."""
import pytest

from tests.direct.common import P  # noqa: F401
from tests.direct.test_verify import V_, A, ab, ok


def table(rows, heads):
    th = "".join("<tr>" + "".join(f"<th>{c}</th>" for c in h) + "</tr>" for h in heads)
    trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table>{th}{trs}</table>"


def pct(P, body, value, metric="Spread", **kw):
    return V_(P, body, A(value), metric=metric, kind="PERCENT", **kw)


def test_steward_case_dated_bp_header_abstains(P):
    body = table([("Spread", "1.00%")], [("", "2026"), ("As of", "31/12/2026 (basis points)")])
    ab(pct(P, body, "1.00%"), "A_UNIT_CONFLICT")
    # a bare value under it: the dated row cannot set the unit, so the kind is unknown
    ab(pct(P, table([("Spread", "100")], [("", "2026"), ("As of", "31/12/2026 (basis points)")]), "100"), "A_KIND")


@pytest.mark.parametrize("heads,value", [
    ([("", "2026"), ("As of", f"{d} (bps)")], "1.00%") for d in ("2026-12-31", "31.12.2026", "12/31/26", "31-Dec-2026", "Dec. 31, 2026")
] + [
    ([("", "2026"), ("As of (basis points)", "31-Dec-2026")], "1.00%"),          # the unit in the row's own label
    ([("", "2026"), ("As of", "31-Dec-2026 basis points")], "1.00%"),           # not in brackets
    ([("", "2026"), ("As of", "Dec. 31, 2026, bps")], "1.00%"),
    ([("", "2026"), ("in %", "31-Dec-2026")], "100 bps"),                       # the other direction
    ([("", "2026"), ("", "31/12/2026 (%)")], "100 bp"),
])
def test_odd_heading_rows_with_a_disagreeing_unit_abstain(P, heads, value):
    ab(pct(P, table([("Spread", value)], heads), value), "A_UNIT_CONFLICT")


@pytest.mark.parametrize("head", ["9M 2026 (bps)", "1H26 (bps)", "2026 (1) (bps)", "FY 2026/27 (bps)", "Q4/26 (bps)"])
def test_fiscal_and_footnoted_headings_never_give_a_wrong_number(P, head):
    # such a heading row is taken for data, so it is not the column's period (A_PERIOD); without a period it is
    # still read for its unit
    r = pct(P, table([("Spread", "1.00%")], [("", head)]), "1.00%")
    assert r["status"] == "ABSTAIN", r
    r = pct(P, table([("Spread", "1.00%")], [("", head)]), "1.00%", period="")
    # "9M" reads as a scale letter after a number, which strict mode 2 does not read (A_SCALE_AMBIGUOUS)
    assert r["status"] == "ABSTAIN" and r["reason"] in (("A_UNIT_CONFLICT", "A_SCALE_AMBIGUOUS") if head.startswith("9M") else ("A_UNIT_CONFLICT",)), r


def test_group_heading_above_the_own_headings(P):
    body = ("<table><tr><th></th><th colspan=2>Spreads (bps)</th><th>CAGR 2021-26</th></tr>"
            "<tr><th></th><th>2026</th><th>2025</th><th>%</th></tr>"
            "<tr><td>Spread</td><td>1.00%</td><td>0.95%</td><td>3.1</td></tr></table>")
    ab(pct(P, body, "1.00%", period="2026"), "A_UNIT_CONFLICT")


def test_date_rows_between_the_heading_and_the_figure(P):
    rows = [("Credit spread", "120"), ("Next reset date", "31/03/2027"), ("Margin", "1.25%")]
    ab(pct(P, table(rows, [("", "2026 (bps)")]), "1.25%", metric="Margin"), "A_UNIT_CONFLICT")
    rows[2] = ("Margin", "125")
    r = pct(P, table(rows, [("", "2026 (bps)")]), "125", metric="Margin")
    assert r["status"] == "OK" and r["minor_units"] == 12500, r


def test_date_rows_do_not_become_headings_for_period_or_currency(P):
    rows = [("Dividend per share (€)", "1.20", "1.10"), ("Payment date", "15/05/2027", "15/05/2026"),
            ("Payout ratio", "45%", "44%"), ("Dividend paid (€ thousands)", "5,400", "4,950")]
    body = table(rows, [("", "2026", "2025")])
    ab(pct(P, body, "45%", metric="Payout ratio", period="2027"), "A_PERIOD")
    ab(V_(P, body, A("5,400"), metric="Dividend paid", period="2027"), "A_PERIOD")
    r = pct(P, body, "45%", metric="Payout ratio", period="2026")
    assert r["status"] == "OK" and r["minor_units"] == 450000, r
    ok(V_(P, body, A("5,400"), metric="Dividend paid", period="2026"), 540000000)


def test_section_and_text_rows_do_not_hide_the_column_heading(P):
    rows = [("Senior unsecured", "", ""), ("Spread", "1.00%", "0.95%")]
    ab(pct(P, table(rows, [("", "2026 (bps)", "2025 (bps)")]), "1.00%"), "A_UNIT_CONFLICT")
    rows = [("Spreads (in basis points)", "", ""), ("Senior", "", ""), ("Spread", "1.00%", "0.95%")]
    r = pct(P, table(rows, [("", "2026", "2025")]), "1.00%")
    assert r["status"] == "ABSTAIN" or r["minor_units"] == 10000, r  # the nearest section row is the one read
    rows = [("Credit spread", "120", "110"), ("Benchmark", "Euribor", "Euribor"), ("Spread", "1.00%", "0.95%")]
    r = pct(P, table(rows, [("", "2026 (bps)", "2025 (bps)")]), "1.00%")
    assert r["status"] == "ABSTAIN", r  # strict mode 2: a text row inside the table is not a plain table


def test_another_figures_own_unit_does_not_count(P):
    rows = [("Cost of risk", "35 (bps)", "30 (bps)"), ("CET1 ratio", "14.2%", "13.8%")]
    r = pct(P, table(rows, [("", "2026", "2025")]), "14.2%", metric="CET1 ratio")
    assert r["status"] == "OK" and r["minor_units"] == 142000, r
    rows = [("Net interest margin", "1.45%", "1.38%"), ("Spread", "120 bps", "110 bps")]
    r = pct(P, table(rows, [("", "2026", "2025")]), "120 bps")
    assert r["status"] == "OK" and r["minor_units"] == 12000, r


def test_amount_request_under_an_odd_percent_heading(P):
    body = table([("Revenue growth", "4.2")], [("", "2026"), ("in %", "31-Dec-2026")])
    r = V_(P, body, A("4.2"), metric="Revenue growth", currency="EUR")
    assert r["status"] == "ABSTAIN", r


def test_heading_above_the_table_must_agree(P):
    body = "<h2>Consolidated statement of income (in millions of euros)</h2>" + table([("Revenue", "€12,450")], [("", "2026")])
    ab(V_(P, body, A("€12,450"), metric="Revenue"), "A_SCALE_CONFLICT")
    body = "<h2>Key figures (€m)</h2>" + table([("Revenue", "12,450")], [("", "2026")])
    ab(V_(P, body, A("12,450"), metric="Revenue"), "A_SCALE_CONFLICT")
    # the same statement as the table's own: fine
    body = "<h2>Key figures (in € millions)</h2>" + table([("Revenue", "12,450")], [("", "2026 (€ millions)")])
    ok(V_(P, body, A("12,450"), metric="Revenue"), 1245000000000)
    body = "<h3>Credit spreads (in basis points)</h3>" + table([("Spread", "1.00%")], [("", "2026")])
    ab(pct(P, body, "1.00%"), "A_UNIT_CONFLICT")
    # a heading with no scale changes nothing
    ok(V_(P, "<h2>Results</h2>" + table([("Revenue", "€12,450")], [("", "2026")]), A("€12,450"), metric="Revenue"), 1245000)


def test_heading_covers_every_table_below_it(P):
    body = "<h2>Key figures (€m)</h2>" + table([("Employees", "4,200")], [("", "2026")]) + "<p>Some text.</p>" + \
        table([("Revenue", "€12,450")], [("", "2026")])
    ab(V_(P, body, A("€12,450"), metric="Revenue"), "A_SCALE_CONFLICT")
    body = "<h2>Credit spreads (in basis points)</h2><p>Below, our spreads.</p>" + table([("Spread", "1.00%")], [("", "2026")])
    ab(pct(P, body, "1.00%"), "A_UNIT_CONFLICT")


def test_an_ambiguous_mark_above_is_not_trusted(P):
    # "in bp" may be a unit or a name (BP): it never sets the unit, and above a figure it makes a reading abstain
    ab(pct(P, table([("Spread", "1.00%")], [("", "2026"), ("Stake in bp", "31-Dec-2026")]), "1.00%"), "A_UNIT_CONFLICT")
    ab(pct(P, table([("Spread", "1.00%")], [("", "2026"), ("As of", "31/12/2026 in bp")]), "1.00%"), "A_UNIT_CONFLICT")


# ---- second independent check (16 Dec 2026): the same root cause for scale and currency, and its neighbours


def test_thousands_units_row(P):
    for mark in ("£000", "£'000", "000s", "(000)", "in £000"):
        body = ("<table><tr><th></th><th>Note</th><th>2026</th><th>2025</th></tr>"
                f"<tr><th></th><th></th><th>{mark}</th><th>{mark}</th></tr>"
                "<tr><td>Revenue</td><td>3</td><td>12,450</td><td>11,980</td></tr></table>")
        r = V_(P, body, A("12,450"), metric="Revenue", currency="GBP")
        assert r["status"] == "ABSTAIN" or (r["minor_units"] == 1245000000 and r["currency"] == "GBP"), (mark, r)
    body = ("<table><tr><th></th><th>2026</th></tr><tr><th></th><th>£000</th></tr>"
            "<tr><td>Revenue</td><td>12,450</td></tr></table>")
    ok(V_(P, body, A("12,450"), metric="Revenue"), 1245000000, "GBP")
    assert P.amount_like("£000") == 0 and P.amount_like("1,000") == 1 and P.amount_like("€ 000") == 1


@pytest.mark.parametrize("heads", [
    [("", "2026"), ("As of", "31/12/2026 (€ millions)")],
    [("", "2026"), ("As of", "2026-12-31 (€m)")],
    [("", "2026"), ("As of", "Dec. 31, 2026 (€ millions)")],
    [("", "2026"), ("in € millions", "31/12/2026")],
])
def test_scale_in_an_odd_heading_row_is_never_ignored(P, heads):
    r = V_(P, table([("Revenue", "€12,450")], heads), A("€12,450"), metric="Revenue")
    assert r["status"] == "ABSTAIN" or r["minor_units"] == 1245000000000, r


def test_currency_in_an_odd_heading_row_or_heading(P):
    r = V_(P, table([("Revenue", "12,450")], [("", "2026"), ("As of", "31/12/2026 (in US$)")]), A("12,450"), metric="Revenue", currency="EUR")
    assert r["status"] == "ABSTAIN", r
    r = V_(P, "<h2>Key figures (in US$)</h2>" + table([("Revenue", "12,450")], [("", "2026")]), A("12,450"), metric="Revenue", currency="EUR")
    assert r["status"] == "ABSTAIN", r


def test_every_heading_over_the_block(P):
    body = "<h2>Consolidated income statement (in € millions)</h2><h3>Continuing operations</h3>" + table([("Revenue", "€12,450")], [("", "2026")])
    ab(V_(P, body, A("€12,450"), metric="Revenue"), "A_SCALE_CONFLICT")
    body = "<h2>Credit spreads (in basis points)</h2><h3>Senior unsecured</h3>" + table([("Spread", "1.00%")], [("", "2026")])
    ab(pct(P, body, "1.00%"), "A_UNIT_CONFLICT")


def test_except_per_share_in_the_heading(P):
    body = "<h2>Income statement (in € millions, except per share data)</h2>" + \
        table([("Revenue", "12,450"), ("Earnings per share (€)", "1.23")], [("€ millions", "2026")])
    r = V_(P, body, A("1.23"), metric="Earnings per share")
    assert r["status"] == "ABSTAIN" or r["minor_units"] == 123, r


def test_units_in_captions_units_rows_titles_and_notes(P):
    body = "<table><caption>Credit spreads at 31/12/2026 (in basis points)</caption><tr><th></th><th>2026</th></tr><tr><td>Spread</td><td>1.00%</td></tr></table>"
    ab(pct(P, body, "1.00%"), "A_UNIT_CONFLICT")
    ab(pct(P, table([("Spread", "1.00%", "0.95%", "3.1")], [("", "2026", "2025", "CAGR"), ("", "bps", "bps", "–")]), "1.00%"), "A_UNIT_CONFLICT")
    body = ("<table><tr><th colspan=3>Credit spreads (basis points)</th></tr><tr><th></th><th>2026</th><th>2025</th></tr>"
            "<tr><td>Senior unsecured</td><td></td><td></td></tr><tr><td>Spread</td><td>1.00%</td><td>0.95%</td></tr></table>")
    ab(pct(P, body, "1.00%"), "A_UNIT_CONFLICT")
    body = table([("Spread", "1.00%", "0.95%"), ("All spreads in basis points.", "", "")], [("", "2026", "2025")])
    ab(pct(P, body, "1.00%"), "A_UNIT_CONFLICT")


def test_amount_request_against_a_percent_context(P):
    for body in (table([("Revenue growth", "4.2")], [("", "2026")]).replace("<table>", "<table><caption>Growth (in %)</caption>"),
                 "<h2>Growth rates (in %)</h2>" + table([("Revenue growth", "4.2")], [("", "2026")])):
        r = V_(P, body, A("4.2"), metric="Revenue growth", currency="EUR")
        assert r["status"] == "ABSTAIN", r


def test_ordinary_tables_still_read(P):
    # footnoted or missing cells in another figure's row do not make it a heading
    rows = [("Revenue", "12,450", "11,900"), ("EBITDA margin (%)", "18.2<sup>1</sup>", "17.9"), ("Net income", "1,210", "1,100")]
    ok(V_(P, table(rows, [("in € millions", "2026", "2025")]), A("1,210"), metric="Net income"), 121000000000)
    rows = [("Cost of risk (bps)", "35", "n/a"), ("CET1 ratio (%)", "14.2", "13.8")]
    r = pct(P, table(rows, [("", "2026", "2025")]), "13.8", metric="CET1 ratio (%)", period="2025")
    assert r["status"] == "OK" and r["minor_units"] == 138000, r
    # a sub-heading with its own scale starts a new part of the table
    # (strict mode 2: a heading row between figures starts another panel of the table; when units are stated, abstain)
    rows = [("Operating margin", "14.6", "13.9"), ("in € millions", "2026", "2025"), ("Revenue", "12,450", "11,900")]
    ab(V_(P, table(rows, [("in %", "2026", "2025")]), A("12,450"), metric="Revenue"), "A_TABLE_SHAPE")
    # a percent figure under a heading with a scale
    r = pct(P, "<h2>Key figures (€ millions)</h2>" + table([("Operating margin", "14.6%")], [("", "2026")]), "14.6%", metric="Operating margin")
    assert r["status"] == "OK" and r["minor_units"] == 146000, r


@pytest.mark.parametrize("label,cell", [("As of (bps)", "31/12/26"), ("Restated (bps)", "2026 (2)"), ("As of (bps)", "31 Dec (1)")])
def test_heading_rows_with_a_short_date_a_year_or_a_month(P, label, cell):
    ab(pct(P, table([("Spread", "1.00%")], [("", "2026"), (label, cell)]), "1.00%"), "A_UNIT_CONFLICT")


def test_an_odd_value_cell_speaks_for_its_own_figure(P):
    rows = [("Cost of risk", "35 bp est."), ("CET1 ratio (%)", "14.2")]
    r = pct(P, table(rows, [("", "2026")]), "14.2", metric="CET1 ratio (%)")
    assert r["reason"] == "A_UNIT_CONFLICT", r  # strict mode (18 Dec 2026): a bp mark in a row read as a heading row
