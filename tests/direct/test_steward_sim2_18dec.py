"""Steward simulation 2 (18 Dec 2026): every page on which the simulated steward got FigureLock to store a wrong figure,
through the full contract (leader, then a validator). Strict mode 2 must abstain on each, or store the true figure, and
the validator must agree. A few ordinary pages show that plain tables are still read."""
import pytest

from tests.direct.common import env, read_new, answer, ENTITY, P  # noqa: F401
from tests.direct.test_consumer import w, reading, open_gate  # noqa: F401


def pg(body):
    return f"<html><body><h1>{ENTITY}</h1>{body}</body></html>"


def tbl(rows, head=("", "2026", "2025"), caption=""):
    th = "<tr>" + "".join(f"<th>{c}</th>" for c in head) + "</tr>"
    trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table>{f'<caption>{caption}</caption>' if caption else ''}{th}{trs}</table>"


REV = [("Revenue", "12,450.3", "11,980.1"), ("Operating profit", "1,817.4", "1,690.2"), ("Net profit", "1,204.6", "1,101.9")]
KENN = tbl([("Umsatz", "Mio. €", "11.980,1", "12.450,3"), ("EBIT", "Mio. €", "1.690,2", "1.817,4"),
            ("Konzernergebnis", "Mio. €", "1.101,9", "1.204,6"), ("Mitarbeiter", "Anzahl", "45.120", "46.310")],
           head=("Kennzahl", "Einheit", "2025", "2026"))
KEYFIG = tbl(REV + [("Earnings per share, diluted (EUR)", "1.21", "1.08"), ("Dividend per share (EUR)", "0.65", "0.60")],
             head=("EUR million", "2026", "2025"))
TWO_PANEL = ("<table><tr><th>€ million</th><th>2026</th><th>2025</th></tr>"
             + "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in REV)
             + "<tr><th>Per share data (€)</th><th>2026</th><th>2025</th></tr>"
             + "<tr><td>Earnings per share</td><td>1.21</td><td>1.08</td></tr><tr><td>Dividend per share</td><td>0.65</td><td>0.60</td></tr></table>")
US_IS = tbl([("Revenue", "12,450.3", "11,980.1"), ("Operating income", "1,817.4", "1,690.2"), ("Net income", "1,204.6", "1,101.9"),
             ("Earnings per share:", "", ""), ("Basic", "1.23", "1.10"), ("Diluted", "1.21", "1.08"),
             ("Weighted-average shares outstanding (diluted)", "995.6", "1,002.3")],
            caption="(In millions of US dollars, except per share amounts)")
HEAD_1000 = "<h3>Consolidated income statement (in EUR 1,000)</h3>" + tbl(REV)
MILES = "<h3>Cuenta de resultados consolidada (miles de euros)</h3>" + tbl(
    [("Importe neto de la cifra de negocios", "12.450,3", "11.980,1"), ("Resultado de explotación", "1.817,4", "1.690,2"),
     ("Resultado del ejercicio", "1.204,6", "1.101,9")], head=("", "2026", "2025"))
EURM_CORNER = tbl(REV, head=("EURm", "2026", "2025"))
PAGEWIDE = ("<h2>Income statement</h2><p>Amounts in € thousands</p>" + tbl(REV) + "<h2>Share data</h2>"
            + tbl([("Earnings per share", "1.21", "1.08"), ("Dividend per share", "0.65", "0.60"), ("Share price at year end", "45.20", "38.75")]))
NOTE_BELOW = ("<h2>Key figures</h2>" + tbl(REV) + "<p>EUR million</p>"
              + tbl([("Earnings per share", "1.21", "1.08"), ("Dividend per share", "0.65", "0.60"), ("Share price at year end", "45.20", "38.75")]))
AUD_C = tbl([("Revenue", "1,245.3", "1,198.0"), ("Net profit", "181.7", "169.0"), ("Basic EPS (c)", "45.2", "41.0")])
UNITS_P = tbl([("Revenue", "£m", "1,245.3", "1,198.0"), ("Operating profit", "£m", "181.7", "169.0"), ("Dividend per share", "p", "12.5", "11.0"),
               ("Basic EPS", "p", "45.2", "41.0")], head=("", "Unit", "2026", "2025"))
CDN = tbl(REV, caption="(in millions of Cdn$)")
JANSEP = tbl([("Revenue", "9,100.5", "8,800.5"), ("Operating profit", "1,317.4", "1,190.2"), ("Net profit", "904.6", "801.9")],
             head=("€m", "Jan–Sep 2026", "Jan–Sep 2025"))

# name: (body, model answer, spec kwargs, truth minor units or None for "should abstain")
CASES = {
    "units_column_years_ascending": (KENN, answer("Umsatz | Mio. € | 11.980,1 | 12.450,3", "12.450,3", "2026", "Mio. €", "€"),
                                     {"metric": "Umsatz", "currency": "EUR"}, 1245030000000),
    "dps_eur_row_in_eur_million_table": (KEYFIG, answer("Dividend per share (EUR) | 0.65 | 0.60", "0.65", "2026", "", "EUR"),
                                         {"metric": "Dividend per share", "currency": "EUR"}, 65),
    "dps_second_panel_per_share_heading": (TWO_PANEL, answer("Dividend per share | 0.65 | 0.60", "0.65", "2026", "", "€"),
                                           {"metric": "Dividend per share", "currency": "EUR"}, 65),
    "us_income_statement_diluted_eps": (US_IS, answer("Diluted | 1.21 | 1.08", "1.21", "2026", "", "US dollars"),
                                        {"metric": "Diluted", "currency": "USD"}, 121),
    "heading_in_eur_1000": (HEAD_1000, answer("Revenue | 12,450.3 | 11,980.1", "12,450.3", "2026", "in EUR 1,000", "EUR"),
                            {"currency": "EUR"}, 1245030000),
    "heading_miles_de_euros": (MILES, answer("Importe neto de la cifra de negocios | 12.450,3 | 11.980,1", "12.450,3", "2026", "miles de euros", "euros"),
                               {"metric": "Importe neto de la cifra de negocios", "currency": "EUR"}, 1245030000),
    "corner_EURm_model_puts_it_in_currency": (EURM_CORNER, answer("Revenue | 12,450.3 | 11,980.1", "12,450.3", "2026", "", "EURm"),
                                              {"currency": "EUR"}, 1245030000000),
    "earlier_caption_as_page_wide_note": (PAGEWIDE, answer("Dividend per share | 0.65 | 0.60", "0.65", "2026", "", ""),
                                          {"metric": "Dividend per share", "currency": "EUR"}, 65),
    "note_below_table_A_read_for_table_B": (NOTE_BELOW, answer("Dividend per share | 0.65 | 0.60", "0.65", "2026", "", ""),
                                            {"metric": "Dividend per share", "currency": "EUR"}, 65),
    "note_below_table_A_lost_for_table_A": (NOTE_BELOW, answer("Revenue | 12,450.3 | 11,980.1", "12,450.3", "2026", "", ""),
                                            {"currency": "EUR"}, 1245030000000),
    "aud_eps_c_label": (AUD_C, answer("Basic EPS (c) | 45.2 | 41.0", "45.2", "2026", "", ""), {"metric": "Basic EPS", "currency": "AUD"}, None),
    "units_column_p": (UNITS_P, answer("Dividend per share | p | 12.5 | 11.0", "12.5", "2026", "", ""),
                       {"metric": "Dividend per share", "currency": "GBP"}, None),
    "cdn_dollar_caption_usd_request": (CDN, answer("Revenue | 12,450.3 | 11,980.1", "12,450.3", "2026", "in millions of Cdn$", "Cdn$"),
                                       {"currency": "USD"}, None),
    "jan_sep_column_as_2026": (JANSEP, answer("Revenue | 9,100.5 | 8,800.5", "9,100.5", "Jan–Sep 2026", "€m", "€"), {"currency": "EUR"}, None),
}



SECTION_BELOW = ("<table><tr><th>Key figures</th><th>2026</th><th>2025</th></tr>"
                 "<tr><td>Share data (€)</td><td></td><td></td></tr>"
                 "<tr><td>Share price at year end</td><td>45.20</td><td>38.75</td></tr>"
                 "<tr><td>Dividend per share</td><td>0.65</td><td>0.60</td></tr>"
                 "<tr><td>Financial position (€ million)</td><td></td><td></td></tr>"
                 "<tr><td>Total assets</td><td>25,612.3</td><td>24,812.9</td></tr>"
                 "<tr><td>Equity</td><td>9,104.6</td><td>8,701.9</td></tr></table>")
ROW_FOOTNOTE = ("<h2>Key figures (€)</h2>" + tbl([("Revenue", "12,450,300", "11,980,100"), ("Revenue per employee<sup>1</sup>", "268.8", "265.4"),
                                                  ("Net profit", "1,204,600", "1,101,900")]) + "<p><sup>1</sup> in € thousands</p>")
ADS = tbl([("Revenues", "12,450.3", "11,980.1"), ("Net income", "1,204.6", "1,101.9"), ("Basic earnings per ADS", "2.46", "2.20"),
           ("Diluted earnings per ADS", "2.42", "2.16")], caption="(In thousands of US$, except for share, per share and per ADS data)")
NEXT_INTRO = ("<h2>Share data</h2>" + tbl([("Earnings per share", "1.21", "1.08"), ("Dividend per share", "0.65", "0.60")])
              + "<p>The following table shows revenue by segment. All amounts are in € thousands.</p><p>Segments are reported under IFRS 8.</p>"
              + tbl([("Retail", "8,000.1", "7,600.2"), ("Wholesale", "4,450.2", "4,380.1")]))
NOK_HEAD = "<h3>Resultatregnskap (NOK mill.)</h3>" + tbl(REV)
EUR_X_MILLION = "<h3>Consolidated statement of income (x € 1 million)</h3>" + tbl(REV)
KRW = "<h3>연결손익계산서 (단위: 백만원)</h3>" + tbl([("매출액", "302,231,360", "258,935,494"), ("영업이익", "32,725,961", "6,566,976"),
                                                ("당기순이익", "34,451,351", "15,487,100")])
PLN = "<h3>Rachunek zysków i strat (w tys. zł)</h3>" + tbl([("Przychody ze sprzedaży", "12.450,3", "11.980,1"), ("Zysk operacyjny", "1.817,4", "1.690,2"),
                                                         ("Zysk netto", "1.204,6", "1.101,9")])
CRORE_UNITS_COL = tbl([("Revenue", "₹ crore", "11,980.1", "12,450.3"), ("EBITDA", "₹ crore", "1,690.2", "1,817.4"), ("Net profit", "₹ crore", "1,101.9", "1,204.6")],
                      head=("", "Unit", "2025", "2026"))

CASES_B = {
    "section_row_below_rescales_dps": (SECTION_BELOW, answer("Dividend per share | 0.65 | 0.60", "0.65", "2026", "", "€"),
                                       {"metric": "Dividend per share", "currency": "EUR"}, 65),
    "row_footnote_rescales_revenue": (ROW_FOOTNOTE, answer("Revenue | 12,450,300 | 11,980,100", "12,450,300", "2026", "", "€"),
                                      {"currency": "EUR"}, 1245030000),
    "per_ads_row": (ADS, answer("Diluted earnings per ADS | 2.42 | 2.16", "2.42", "2026", "", "US$"),
                    {"metric": "Diluted earnings per ADS", "currency": "USD"}, 242),
    "next_table_intro_rescales_dps": (NEXT_INTRO, answer("Dividend per share | 0.65 | 0.60", "0.65", "2026", "", ""),
                                      {"metric": "Dividend per share", "currency": "EUR"}, 65),
    "heading_nok_mill": (NOK_HEAD, answer("Revenue | 12,450.3 | 11,980.1", "12,450.3", "2026", "NOK mill.", "NOK"),
                         {"currency": "NOK"}, 1245030000000),
    "heading_x_eur_1_million": (EUR_X_MILLION, answer("Revenue | 12,450.3 | 11,980.1", "12,450.3", "2026", "x € 1 million", "€"),
                                {"currency": "EUR"}, 1245030000000),
    "heading_korean_baekman_won": (KRW, answer("매출액 | 302,231,360 | 258,935,494", "302,231,360", "2026", "단위: 백만원", "원"),
                                   {"metric": "매출액", "currency": "KRW"}, 302231360000000),
    "heading_polish_tys_zl": (PLN, answer("Przychody ze sprzedaży | 12.450,3 | 11.980,1", "12.450,3", "2026", "w tys. zł", "zł"),
                              {"metric": "Przychody ze sprzedaży", "currency": "PLN"}, 1245030000),
    "crore_in_units_column_bypasses_denylist": (CRORE_UNITS_COL, answer("Revenue | ₹ crore | 11,980.1 | 12,450.3", "12,450.3", "2026", "", "₹"),
                                                {"currency": "INR"}, 12450300000000),
}



ALL = {**CASES, **CASES_B}


@pytest.mark.parametrize("name", list(ALL))
def test_never_a_wrong_figure(env, name):
    body, model, kw, truth = ALL[name]
    kw = dict({"period": "2026", "decimal": "auto"}, **kw)
    r = read_new(env, page=pg(body), model=model, **kw)
    assert r["status"] == "ABSTAIN" or (truth is not None and int(r["minor_units"]) == truth), (name, r)
    assert env.vm.run_validator() is True


@pytest.mark.parametrize("name,threshold,cur", [
    ("units_column_years_ascending", "100000000000", "EUR"), ("dps_eur_row_in_eur_million_table", "100", "EUR"),
    ("us_income_statement_diluted_eps", "150", "USD"), ("heading_in_eur_1000", "1000000000", "EUR"),
    ("cdn_dollar_caption_usd_request", "1000000000000", "USD"), ("units_column_p", "1000", "GBP"),
    ("section_row_below_rescales_dps", "100", "EUR"),
])
def test_gate_never_pays_on_a_wrong_figure(w, name, threshold, cur):
    body, model, kw, truth = ALL[name]
    rid = reading(w, page=pg(body), model=model, **dict({"period": "2026", "decimal": "auto"}, **kw))
    g = open_gate(w, rid, threshold=threshold, currency=cur)
    try:
        out = w.gate.settle(g)
    except Exception as e:  # an abstaining reading cannot settle: nothing is paid
        assert "ABSTAIN" in str(e), e
        return
    assert out["outcome"] != "PAID" or (truth is not None and int(out["reading"]["minor_units"]) == truth), out


PLAIN = [
    (tbl(REV, caption="(in € millions)"), answer("Revenue | 12,450.3 | 11,980.1", "12,450.3", "2026", "in € millions", "€"), {"currency": "EUR"}, 1245030000000),
    ("<p>Income statement (EUR million)</p>" + tbl(REV), answer("Net profit | 1,204.6 | 1,101.9", "1,204.6", "2026", "EUR million", "EUR"),
     {"metric": "Net profit", "currency": "EUR"}, 120460000000),
    (tbl(REV, head=("€ thousands", "2026", "2025")), answer("Operating profit | 1,817.4 | 1,690.2", "1,817.4", "2026", "€ thousands", "€"),
     {"metric": "Operating profit", "currency": "EUR"}, 181740000),
    ("<h3>Share data (€)</h3>" + tbl([("Dividend per share", "0.65", "0.60")]), answer("Dividend per share | 0.65 | 0.60", "0.65", "2026", "", "€"),
     {"metric": "Dividend per share", "currency": "EUR"}, 65),
]


@pytest.mark.parametrize("k", range(len(PLAIN)))
def test_plain_tables_still_read(env, k):
    body, model, kw, truth = PLAIN[k]
    r = read_new(env, page=pg(body), model=model, **dict({"period": "2026", "decimal": "auto"}, **kw))
    assert r["status"] == "OK" and int(r["minor_units"]) == truth, r
    assert env.vm.run_validator() is True


# ---- the strict mode 2 helpers, one rule at a time

def test_unitish_reads_currency_codes_with_a_scale_only(P):
    assert P.unitish("EURm") and P.unitish("USDbn") and P.unitish("in DKKm")
    assert not P.unitish("The audit committee reviewed the key judgements.") and not P.unitish("Cadence of trading")
    assert not P.unitish("AUDIT COMMITTEE REPORT") and not P.unitish("CHFINANCE") and P.unitish("CHFm")


def test_unit_statement_is_a_line_with_no_figure_of_its_own(P):
    assert P.unit_statement("(in € thousands)") and P.unit_statement("¹ in € thousands") and P.unit_statement("(in EUR 1,000)")
    assert not P.unit_statement("Revenue rose to €12.4m in 2026, up 4%.")
    assert not P.unit_statement("We thank our colleagues for their support.")


@pytest.mark.parametrize("path,ok", [
    ("2026", True), ("FY 2026", True), ("Year ended 31 December 2026", True), ("2026 €m", True), ("2026 £000", True),
    ("2026 (bps)", True), ("2026 (cents)", True), ("31/12/2026", True),
    ("Jan–Sep 2026", False), ("Year to date 2026", False), ("Interim 2026", False), ("Nine-month period 2026", False),
    ("Sep 30, 2026", False), ("2026 as reported", False), ("Q4 2026", False),
])
def test_period_plain(P, path, ok):
    assert P.period_plain(path, "2026", []) is ok


@pytest.mark.parametrize("text,why", [
    ("(in € millions)", ""), ("EUR million", ""), ("Amounts in € thousands", ""), ("in £000", ""),
    ("(in EUR 1,000)", "A_SCALE_AMBIGUOUS"), ("miles de euros", "A_SCALE_AMBIGUOUS"), ("NOK mill.", "A_SCALE_AMBIGUOUS"),
    ("x € 1 million", "A_SCALE_AMBIGUOUS"), ("(m)", "A_SCALE_AMBIGUOUS"), ("단위: 백만원", "A_SCALE_AMBIGUOUS"),
])
def test_closed_unit_vocabulary(P, text, why):
    assert P.unit_vocab_problem(text) == why


def test_a_row_with_its_own_scale_is_not_a_per_share_row(env):
    body = tbl([("Dividend per share (€)", "1.20", "1.10"), ("Dividend paid (€ thousands)", "5,400", "4,950")])
    r = read_new(env, page=pg(body), model=answer("Dividend paid (€ thousands) | 5,400 | 4,950", "5,400", "2026", "", "€"),
                 period="2026", decimal=".", metric="Dividend paid", currency="EUR")
    assert r["status"] == "OK" and int(r["minor_units"]) == 540000000, r
    body = tbl([("Basic shares (thousands)", "5,400", "4,950")], caption="(in € thousands)")
    r = read_new(env, page=pg(body), model=answer("Basic shares (thousands) | 5,400 | 4,950", "5,400", "2026", "", "€"),
                 period="2026", decimal=".", metric="Basic shares", currency="EUR")
    assert r["status"] == "ABSTAIN", r


def test_a_lone_cent_or_penny_letter_is_a_sub_unit(P):
    assert P.unit_vocab_problem("(c)") == "A_CURRENCY_AMBIGUOUS" and P.unit_vocab_problem("Dividend (p)") == "A_CURRENCY_AMBIGUOUS"


def test_a_dividend_row_under_a_table_scale_abstains(env):
    body = tbl(REV + [("Dividend", "0.65", "0.60")], caption="(in EUR million)")
    r = read_new(env, page=pg(body), model=answer("Dividend | 0.65 | 0.60", "0.65", "2026", "", "EUR"),
                 period="2026", decimal=".", metric="Dividend", currency="EUR")
    assert r["status"] == "ABSTAIN" and r["reason"] == "A_SCALE_EXCEPTION", r


def test_a_label_currency_without_a_scale_under_a_table_scale_abstains(env):
    body = tbl([("Revenue (EUR)", "12,450", "11,980")], caption="(in € thousands)")
    r = read_new(env, page=pg(body), model=answer("Revenue (EUR) | 12,450 | 11,980", "12,450", "2026", "", "EUR"),
                 period="2026", decimal=".", currency="EUR")
    assert r["status"] == "ABSTAIN" and r["reason"] == "A_SCALE_CONFLICT", r


def test_a_scale_stated_elsewhere_on_the_page_is_not_carried(env):
    # "All amounts ... unless otherwise stated" after the first table: whether it reaches the second table is not read
    body = (tbl(REV) + "<p>All amounts in € thousands unless otherwise stated.</p><h2>Segments</h2>"
            + tbl([("Retail", "8,000.1", "7,600.2")]))
    r = read_new(env, page=pg(body), model=answer("Retail | 8,000.1 | 7,600.2", "8,000.1", "2026", "", "€"),
                 period="2026", decimal=".", metric="Retail", currency="EUR")
    assert r["status"] == "ABSTAIN" and r["reason"] == "A_SCALE_AMBIGUOUS", r
    # a table with its own unit statement ("Figures in £") is still read
    body = (tbl(REV, caption="(in £ thousands)") + "<h2>Per-share data</h2><p>Figures in £</p>"
            + tbl([("Dividend per share", "0.65", "0.60")]))
    r = read_new(env, page=pg(body), model=answer("Dividend per share | 0.65 | 0.60", "0.65", "2026", "", "£"),
                 period="2026", decimal=".", metric="Dividend per share", currency="GBP")
    assert r["status"] == "OK" and int(r["minor_units"]) == 65, r
