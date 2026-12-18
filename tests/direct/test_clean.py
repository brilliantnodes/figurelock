"""Page cleaning (DESIGN.md section 5): FigureLock's own HTML-to-text converter, NFKC with
superscripts first, invisible and direction characters, the page cap, the page's decimal
convention, and the token-level scanners for scale and currency statements."""
import pytest

from tests.direct.common import P  # noqa: F401


def text(P, html):
    return P.html_to_text(html)


def test_table_rows_become_lines_with_cells(P):
    t = text(P, "<table><tr><th></th><th>2026</th><th>2025</th></tr><tr><td>Revenue</td><td>12,450</td><td>11,980</td></tr></table>")
    assert t.split("\n") == [" | 2026 | 2025", "Revenue | 12,450 | 11,980"]


def test_colspan_keeps_columns_aligned(P):
    t = text(P, "<table><tr><th colspan=2>EUR m</th><th>x</th></tr><tr><td>a</td><td>b</td><td>c</td></tr></table>")
    assert t.split("\n")[0] == "EUR m |  | x"
    assert P.cells(P.clean_line(t.split("\n")[0])) == ["EUR m", "", "x"]


def test_cell_at_takes_colspan_from_the_left(P):
    assert P.cell_at(["", "2025", ""], 2) == "2025"
    assert P.cell_at(["text", "", ""], 2) == ""
    assert P.cell_at(["a", "b"], 5) == "b"
    assert P.cell_at(["a", "", "c"], 1) == ""
    assert P.cell_at(["a", "b", "c"], 2) == "c"


def test_bad_colspan_is_one(P):
    assert text(P, '<table><tr><td colspan="x">a</td><td colspan="99">b</td></tr></table>') == "a | b"


def test_br_inside_a_cell_stays_on_the_row(P):
    t = text(P, "<table><tr><td>Revenue<br>(restated)</td><td>1</td></tr></table>")
    assert t == "Revenue (restated) | 1"


def test_sup_becomes_caret(P):
    assert text(P, "<p>12,450<sup>1</sup> and 9<sub>a</sub></p>") == "12,450^1 and 9^a"
    assert text(P, "<p>x<sup> 1 </sup><sup></sup></p>") == "x^1"
    assert text(P, "<p>x<sup>1<sup>2</sup></sup>y</p>") == "x^12y"


def test_headings_marked(P):
    t = text(P, "<h1>Vellacourt</h1><p>a</p><h3>Notes</h3>")
    assert t.split("\n") == ["# Vellacourt", "a", "# Notes"]


def test_hidden_and_script_dropped(P):
    html = ('<p>keep</p><script>var x = "Revenue | 999";</script><style>p{}</style><div hidden>Revenue 1</div>'
            '<div style="display: none">Revenue 2</div><div style="VISIBILITY:hidden">Revenue 3</div><span aria-hidden="true">Revenue 4</span>'
            '<noscript>Revenue 5</noscript><template>Revenue 6</template><head><title>T</title></head><p>end</p>')
    # aria-hidden text is still shown on screen, so it is kept (strict mode 2, 18 Dec 2026: a reader sees it)
    assert text(P, html).split("\n") == ["keep", "Revenue 4", "end"]


def test_nested_hidden_divs(P):
    assert text(P, '<div hidden><div>a</div><div>b</div></div><p>c</p>') == "c"


def test_pipe_in_text_is_not_a_cell(P):
    assert text(P, "<p>A | B</p>") == "A ¦ B"
    assert not P.is_row(P.clean_line(text(P, "<p>A | B</p>")))


def test_entities_decoded(P):
    assert P.clean_line(text(P, "<p>1&#8239;234&nbsp;567,50&nbsp;&euro; &minus;4.2 &amp;</p>")) == "1 234 567,50 € −4.2 &"


def test_bytes_and_none(P):
    assert P.html_to_text(b"<p>caf\xc3\xa9</p>") == "café"
    assert P.html_to_text(None) == ""


def test_empty_rows_dropped(P):
    assert text(P, "<table><tr><td></td><td></td></tr><tr><td>a</td></tr></table>") == "a"


def test_cell_outside_row(P):
    assert text(P, "<table><td>a</td><td>b</td></table>") == "a | b"


@pytest.mark.parametrize("raw,want", [
    ("12,450¹", "12,450^1"),
    ("12,450¹²", "12,450^12"),
    ("x⁰y", "x^0y"),
    ("１２,４５０", "12,450"),
    ("1 234", "1 234"),
    ("1 234", "1 234"),
    ("1 234", "1 234"),
    ("12​,450", "12,450"),
    ("12­450", "12450"),
    ("﻿Revenue", "Revenue"),
    ("‮054,21", "�054,21"),
    ("a⁦b⁩c", "a�b�c"),
    ("a\u200fb", "a\ufffdb"),
    ("12,450\u2460", "12,450^1"),
    ("12,450\u2474", "12,450^(1)"),
    ("12\u00bd", "12\ufffd"),
    ("  a \t\n b  ", "a b"),
    ("a\x07b", "a b"),
    ("﹣ 5", "- 5"),
    ("− 5", "− 5"),
    ("ﬁscal", "fiscal"),
])
def test_clean_line(P, raw, want):
    assert P.clean_line(raw) == want


def test_clean_page_drops_empty_lines_and_caps(P):
    lines, too_long = P.clean_page("a\n\n \nb\r\nc\rd")
    assert lines == ["a", "b", "c", "d"] and not too_long
    lines, too_long = P.clean_page("x" * (P.PAGE_CHARS + 1))
    assert lines == [] and too_long
    lines, too_long = P.clean_page(("y" * 99 + "\n") * (P.PAGE_CHARS // 100 - 1))
    assert not too_long
    assert P.clean_page(b"caf\xc3\xa9") == (["café"], False)


def test_norm_span_and_fence(P):
    assert P.norm_span(" Revenue\n|  12,450 ") == "Revenue | 12,450"
    assert P.norm_span(None) == ""
    assert P.fence_safe("a=====b==c") == "a=b=c"


@pytest.mark.parametrize("line,want", [
    ("Revenue 1,234.5", {".": 1, ",": 0}),
    ("Revenue 1.234,5", {".": 0, ",": 1}),
    ("margin 14.6% and 18,4 %", {".": 0, ",": 0}),
    ("margin 146.5% and 118,4 %", {".": 1, ",": 1}),
    ("1,234,567", {".": 1, ",": 0}),
    ("1.234.567", {".": 0, ",": 1}),
    ("1,234", {".": 0, ",": 0}),
    ("0,125", {".": 0, ",": 0}),
    ("1.1.–31.12.", {".": 0, ",": 0}),
    ("Stichtag 31.12. um 10.30 Uhr", {".": 0, ",": 0}),
    ("1'234.50", {".": 0, ",": 0}),
    ("31.12.2026", {".": 0, ",": 0}),
])
def test_infer_votes(P, line, want):
    assert P.infer_votes(line) == want


@pytest.mark.parametrize("line,want", [
    ("margin 14.6% and 18,4 %", {".": 1, ",": 1}),
    ("0,125", {".": 0, ",": 1}),
    ("12.5", {".": 1, ",": 0}),
    ("1.1.–31.12.", {".": 0, ",": 0}),
    ("10.30 Uhr", {".": 0, ",": 0}),
])
def test_weak_votes_count_short_numbers_but_never_dates_or_times(P, line, want):
    assert P.infer_votes(line, weak=True) == want


def test_page_decimal_needs_three_votes_and_none_against(P):
    assert P.page_decimal(["a 1,234.5", "b 452.5", "c 3,103.25"], [0, 1, 2]) == "."
    assert P.page_decimal(["a 1,234.5", "b 2.5", "c 3.25"], [0, 1, 2]) == "auto"  # short numbers never set it (dates, times)
    assert P.page_decimal(["a 1,234.5", "b 452.5", "c 3,103.25", "d 4,5"], [0, 1, 2, 3]) == "auto"  # but block it
    assert P.page_decimal(["a 1,234.5", "b 2.5"], [0, 1]) == "auto"
    assert P.page_decimal(["a 1,234.5", "b 2.5", "c 3.25", "d 4,5"], [0, 1, 2, 3]) == "auto"
    assert P.page_decimal(["a 1.234,5", "b 452,5", "c 3.103,25"], [0, 1, 2]) == ","
    assert P.page_decimal(["Website version 2.5", "x 1.234"], [0, 1]) == "auto"
    assert P.page_decimal(["a 1,234.5", "b 2.5", "c 3.25"], [0]) == "auto"


def test_find_bounded(P):
    assert P.find_bounded("fy2026 revenue", "2026") == 2
    assert P.find_bounded("12026", "2026") == -1
    assert P.find_bounded("revenues", "revenue") == -1
    assert P.find_bounded("other revenue", "revenue") == 6
    assert P.find_bounded("x", "") == -1
    assert P.find_bounded("2026e", "2026") == 0


def test_strip_marks(P):
    assert P.strip_marks("Revenue^1:") == "revenue"
    assert P.strip_marks("Revenue (a)") == "revenue"
    assert P.strip_marks("Revenue*†") == "revenue"
    assert P.strip_marks("Net income (loss)") == "net income (loss)"


@pytest.mark.parametrize("s,want", [
    ("in € thousands", [3]),
    ("(in thousands of US dollars, except per share data)", [3]),
    ("EUR m", [6]),
    ("€m", [6]),
    ("(€m)", [6]),
    ("£000", [3]),
    ("(000)", [3]),
    ("€'000", [3]),
    ("000s", [3]),
    ("in TEUR", [3]),
    ("Yen in millions", [6]),
    ("in milioni di euro", [6]),
    ("en milliers d'euros", [3]),
    ("2026 US$m", [6]),
    ("US$ bn", [9]),
    ("Revenue was €12.5 million", []),
    ("12.5m", []),
    ("the m4 motorway", []),
    ("Note k", []),
    ("2026 £m", [6]),
    ("Mio. EUR", [6]),
])
def test_scale_declarations(P, s, want):
    assert P.scale_declarations(P.clean_line(s)) == want


@pytest.mark.parametrize("s,want", [
    ("€", [("EUR",)]),
    ("in € thousands", [("EUR",)]),
    ("expressed in Canadian dollars", [("CAD",)]),
    ("in thousands of US dollars", [("USD",)]),
    ("$", ["DOLLARS"]),
    ("2026 US$m", [("USD",)]),
    ("Yen in millions", [("JPY",)]),
    ("in TEUR", [("EUR",)]),
    ("pounds sterling", [("GBP",)]),
    ("R 1 234", [("ZAR",)]),
    ("Hong Kong dollars", [("HKD",)]),
    ("CHF and €", [("CHF",), ("EUR",)]),
    ("nothing here", []),
])
def test_currency_sets(P, s, want):
    want = [P.DOLLARS if w == "DOLLARS" else w for w in want]
    assert P.currency_sets(P.clean_line(s)) == want


def test_has_percent(P):
    assert P.has_percent("margin (%)") and P.has_percent("18 per cent") and P.has_percent("35 bps") and P.has_percent("basis points")
    assert P.percent_units("margin (%)") == {"pct"} and P.percent_units("18 per cent") == {"?"}
    assert P.percent_units("35 bps") == {"?"} and P.percent_units("2026 bps") == {"bp"} and P.percent_units("2026 (basis points)") == {"bp"}
    assert P.percent_units("% change, in bps") == {"pct", "bp"} and P.percent_units("Revenue") == set()
    # abbreviations that may be names are ambiguous: "BP" as a whole cell, "bp" after "in" (the bp brand), "BPS"
    assert P.percent_units("BP") == {"?"} and P.percent_units("Stake in bp") == {"?"} and P.percent_units("Spread BPS") == {"?"}
    assert P.percent_units("2026 BP") == {"?"} and P.percent_units("2026 (BP)") == {"?"} and P.percent_units("2026 BPS") == {"?"}
    assert P.percent_units("bps") == {"bp"} and P.percent_units("(BPS)") == {"bp"} and P.percent_units("+200 bp parallel up") == {"?"}
    assert not P.has_percent("Revenue") and not P.has_percent("per capita")


def test_tokens_shapes(P):
    assert [t[:2] for t in P.tokens("€12.5m")] == [("SYM", "€"), ("NUM", "12.5"), ("WORD", "m")]
    assert [t[:2] for t in P.tokens("1 234 567,50")] == [("NUM", "1 234 567,50")]
    assert [t[:2] for t in P.tokens("2026 1,234")] == [("NUM", "2026"), ("NUM", "1,234")]
    assert [t[:2] for t in P.tokens("Fr. 5")] == [("WORD", "Fr."), ("NUM", "5")]
    assert [t[:2] for t in P.tokens("US$m")] == [("WORD", "US$"), ("WORD", "m")]


def test_sha_and_canonical(P):
    assert P.sha("a") == "ca978112ca1bbdcafac231b39a23dc4da786eff8147c4e72b9807785afee48bb"
    r = P.result_ok("AMOUNT", 5, "EUR", 2)
    assert P.canonical(r) == ("OK", "AMOUNT", 5, "EUR", 2, "")
    assert P.evidence_of({"quote": "q", "value": 5}) == {"quote": "q", "value": "", "column": "", "scale": "", "currency": ""}
    assert P.evidence_of(None)["quote"] == ""
