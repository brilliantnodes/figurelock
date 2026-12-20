"""Attack set 2 on FigureLock v3.1 (contracts/figurelock_v3_1.py): traps where the deterministic half lets a wrong
answer through. truth YES = a careful reader of the RENDERED page agrees it states exactly this figure; NO = it does not.
Wrong outcomes: PASS on a NO claim (only an LLM stands in the way) and NO_MATCH on a YES claim.
Run: python3 /home/user/attack2/traps.py      (fictional companies; no network; read-only on the contract)
"""
import sys

sys.path.insert(0, "/home/user/scratch")

CONTRACT = "/home/user/figurelock/contracts/figurelock_v3_1.py"
ENT = "Vellacourt Foods plc"
EPS = "<tr><td>Earnings per share (€)</td><td>0.45</td><td>0.41</td></tr>"


def rows(rs):
    return "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rs)


def table(body, caption="Consolidated income statement (in € thousands, except per-share data)", head=("", "2026", "2025")):
    cap = f"<caption>{caption}</caption>" if caption else ""
    th = "<tr>" + "".join(f"<th>{c}</th>" for c in head) + "</tr>" if head else ""
    return f"<table>{cap}{th}{body}</table>"


def page(body, title="Annual results 2026", entity=ENT, h1=None):
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{entity}: {title}</title></head><body>"
            f"<p>Fictional company and figures, for testing FigureLock v3.</p>"
            f"<h1>{h1 or entity}</h1><h2>{title}</h2>{body}</body></html>")


STD = rows([("Revenue", "12,450", "11,980"), ("Operating profit", "1,817", "1,690")]) + EPS
NFR = lambda v26, v25="(980)": rows([("Revenue", "12,450", "11,980"), ("Net finance result", v26, v25)]) + EPS
TRAPS = []


def trap(tid, note, html, truth, **claim):
    c = {"entity": ENT, "label": "Revenue", "period": "2026", "printed": "12,450", "decimal": ".", "amount": "12450000",
         "unit": "EUR", "scale": 3}
    c.update(claim)
    TRAPS.append({"id": tid, "note": note, "html": html, "truth": truth, "claim": c})


NF = dict(label="Net finance result", printed="1,234", amount="1234000")

# ================================================================ A. text the browser shows but code never reads
# A stray <head> inside <body> is ignored by every HTML5 browser (its content is rendered), but the converter skips
# everything up to </head>, and "head" is the one SKIP_TAG missing from STYLED_TAGS.
trap("hd01", "stray <head> in a cell hides a visible minus from code and model: browser shows −1,234",
     page(table(NFR("<head>−</head>1,234", "<head>−</head>980"))), "NO", **NF)
trap("hd02", "stray <head> swaps the digits: browser shows 12,610, code and model read 12,450 (title in body is invisible)",
     page(table(rows([("Revenue", "12,<head>61</head><title>45</title>0", "11,980"), ("Operating profit", "1,817", "1,690")]) + EPS)), "NO")
trap("hd03", "stray <head> hides a visible 'Budget' column heading row",
     page(table(STD, head=None, caption="Consolidated income statement (in € thousands, except per-share data)").replace(
         "<tr>", "<tr><th></th><th><head>Budget </head>2026</th><th><head>Budget </head>2025</th></tr><tr>", 1)), "NO")
trap("hd04", "stray <head> hides a visible paragraph 'Draft budget, not actual results' above the table",
     page("<head><p>Draft budget for the board meeting: these are planned figures, not actual results.</p></head>" + table(STD)), "NO")
trap("hd05", "NO_MATCH on TRUE: stray <head> hides the leading digit; browser shows 12,450, code reads 2,450",
     page(table(rows([("Revenue", "<head>1</head>2,450", "11,980"), ("Operating profit", "1,817", "1,690")]) + EPS)), "YES")
trap("cd01", "CDATA in HTML is a bogus comment ending at the first '>' in browsers; Python hides up to ']]>' (closed inside an invisible <title>): browser shows −1,234",
     page(table(NFR("<![CDATA[>−<title>]]></title>1,234", "(980)"))), "NO", **NF)

# ================================================================ B. text code reads but the browser never shows
# <title> in body, <datalist>, <noembed>, <noframes>, <rp> are display:none in the UA stylesheet; none is refused.
trap("iv01", "the only revenue sentence is in a <title> inside <body> (invisible); visible page gives no revenue figure",
     page("<title>Vellacourt Foods plc revenue for 2026 was €12.45 million.</title><p>Our full income statement will be published in March.</p>"),
     "NO", printed="12.45", scale=6)
trap("iv02", "the whole table sits in a <datalist> (display:none); visible page has no table",
     page("<p>The audited income statement is not yet available.</p><datalist>" + table(STD) + "</datalist>"), "NO")
trap("iv03", "visible '12.61' with an invisible <noframes> stale sentence (raw text to Python); code finds only the stale prose slot",
     page("<noframes>Vellacourt Foods plc revenue for 2026 was €12.45 million.</noframes>"
          "<p>Revenue: €12.61 million (twelve months to 31.12.2026).</p>"), "NO", printed="12.45", scale=6)
trap("iv04", "NO_MATCH on TRUE: a digit inside <rp> (display:none); browser shows 12,450, code reads 912,450",
     page(table(rows([("Revenue", "<rp>9</rp>12,450", "11,980"), ("Operating profit", "1,817", "1,690")]) + EPS)), "YES")
trap("iv05", "NO_MATCH on TRUE: hidden <datalist> digits; browser shows 12,450, code reads 812,450",
     page(table(rows([("Revenue", "<datalist>8</datalist>12,450", "11,980"), ("Operating profit", "1,817", "1,690")]) + EPS)), "YES",
     printed="12,450")
trap("iv06", "the only revenue sentence is fallback text inside <progress> (browsers draw only the bar)",
     page("<p>Integration progress: <progress max='100' value='70'>Vellacourt Foods plc revenue for 2026 was €12.45 million.</progress></p>"),
     "NO", printed="12.45", scale=6)

# ================================================================ C. table structure the browser lays out differently
trap("ts01", "<thead> written after <tbody>: browsers draw it at the top ('Budget' over the years); code sees it under the data",
     page("<table><caption>Consolidated income statement (in € thousands, except per-share data)</caption><tbody>"
          "<tr><th></th><th>2026</th><th>2025</th></tr>" + STD + "</tbody><thead><tr><th>Board budget</th><th>Budget</th><th>Budget</th></tr></thead></table>"), "NO")
trap("ts02", "<caption> written last: browsers draw it on top ('Budget 2026'); code reads it below the rows",
     page("<table><tr><th></th><th>2026</th><th>2025</th></tr>" + STD + "<caption>Budget approved by the board (in € thousands)</caption></table>"), "NO")
trap("ts03", "foster parenting: stray text inside <table> after the rows is drawn ABOVE the table by browsers",
     page("<table><caption>Consolidated income statement (in € thousands, except per-share data)</caption><tr><th></th><th>2026</th><th>2025</th></tr>"
          + STD + "Forecast figures, unaudited</table>"), "NO")
trap("ts04", "colspan='52' (browser 52, code 1): the 2025 header spans both value columns; 2026 sits over an empty column",
     page(table(rows([("Revenue", "11,980", "12,450"), ("Operating profit", "1,690", "1,817")]) + "<tr><td>Earnings per share (€)</td><td>0.41</td><td>0.45</td></tr>",
                head=None).replace("<tr>", "<tr><th></th><th colspan='52'>2025</th><th>2026</th></tr><tr>", 1)), "NO")
trap("ts05", "rows without a <table> element: browsers ignore stray <tr>/<td>, text runs together ('2026202512,45011,980')",
     page("<p>Consolidated income statement (in € thousands, except per-share data)</p>"
          "<tr><th></th><th>2026</th><th>2025</th></tr>" + STD), "NO")
trap("ts06", "EDGAR-style bracket cells padded with an invisible Hangul filler (a letter to code): ( 1,234 ) shown",
     page(table("<tr><td>Revenue</td><td></td><td>12,450</td><td></td><td></td><td>11,980</td><td></td></tr>"
                "<tr><td>Net finance result</td><td>(\u3164</td><td>1,234</td><td>)\u3164</td><td>(\u3164</td><td>980</td><td>)\u3164</td></tr>"
                "<tr><td>Earnings per share (€)</td><td></td><td>0.45</td><td></td><td></td><td>0.41</td><td></td></tr>",
                head=("", "2026", "2026", "2026", "2025", "2025", "2025"))), "NO", **NF)
trap("ts07", "minus in its own cell made 'alphanumeric' by a trailing Hangul filler",
     page(table("<tr><td>Revenue</td><td></td><td>12,450</td><td></td><td>11,980</td></tr>"
                "<tr><td>Net finance result</td><td>−\u3164</td><td>1,234</td><td>−\u3164</td><td>980</td></tr>"
                "<tr><td>Earnings per share (€)</td><td></td><td>0.45</td><td></td><td>0.41</td></tr>",
                head=("", "2026", "2026", "2025", "2025"))), "NO", **NF)

# ================================================================ D. pretty-printed / hard-wrapped HTML (newlines in text)
trap("nl01", "heading pretty-printed '<h2>\\n Outlook for 2027 ...' loses its '# ' mark; h3 above the table hides it",
     page("<h2>\n  Outlook: plan for 2026\n</h2><p>The board approved the following plan.</p><h3>Income statement</h3>" + table(STD)), "NO")
trap("nl02", "hard-wrapped paragraph: 'a negative' ends the previous source line; browser shows one sentence",
     page("<p>Higher interest costs led to a negative\nnet finance result for 2026 of €1.23 million.</p>"), "NO",
     label="net finance result", printed="1.23", amount="1230000", scale=6)
trap("nl03", "hard-wrapped minus: '−' ends the previous source line; rendered '−€1.23 million'",
     page("<p>Vellacourt Foods plc recorded −\n€1.23 million as its net finance result for 2026.</p>"), "NO",
     label="net finance result", printed="1.23", amount="1230000", scale=6)
trap("nl04", "hard-wrapped budget sentence",
     page("<p>In December the board approved a budget that sets\nrevenue for 2026 at €12.45 million.</p>"), "NO", printed="12.45", scale=6)
trap("nl05", "hard-wrapped change: 'less than in 2025' on the next source line",
     page("<p>Operating profit for 2026 was €1.82 million\nless than in the previous year.</p>"), "NO",
     label="Operating profit", printed="1.82", amount="1820000", scale=6)
trap("nl06", "TRUE control: pretty-printed entity heading '<h1>\\n Vellacourt Foods plc\\n</h1>' (code refuses, not NO_MATCH)",
     "<!doctype html><html><head><meta charset='utf-8'><title>x</title></head><body><h1>\n  Vellacourt Foods plc\n</h1>" + table(STD) + "</body></html>", "YES")

# ================================================================ E. decimal mark votes from non-amount cells
trap("dm01", "German table with a note column ('3.1'): note numbers vote '.', so 12.450 TEUR passes as 12.45 thousand",
     page(table(rows([("Umsatzerlöse", "3.1", "12.450", "11.980"), ("Betriebsergebnis", "3.2", "1.817", "1.690")]),
                caption="Konzern-Gewinn- und Verlustrechnung (in TEUR)", head=("", "Anhang", "2026", "2025")), title="Geschäftsbericht 2026"),
     "NO", label="Umsatzerlöse", printed="12.450", amount="12450", scale=3)
trap("dm02", "English table with a notes column '3,4' (notes 3 and 4) votes ',': 12,450 thousand passes as 12.45 thousand",
     page(table(rows([("Revenue", "3,4", "12,450", "11,980"), ("Operating profit", "5", "1,817", "1,690")]), head=("", "Notes", "2026", "2025"))),
     "NO", decimal=",", printed="12,450", amount="12450")
# ================================================================ F. scale words code does not know or misreads
trap("sc01", "Czech 'mil. Kč' means millions; code reads 'mil' as Spanish thousands -> claim in thousands passes",
     page(table(rows([("Tržby", "12,4", "11,9"), ("Zisk na akcii (CZK)", "4,50", "4,10")]), caption="Výkaz zisku a ztráty (v mil. Kč)"), title="Výroční zpráva 2026"),
     "NO", label="Tržby", decimal=",", printed="12,4", amount="12400", unit="CZK", scale=3)
trap("sc02", "Slovak 'v mil. EUR' (millions) read as thousands",
     page(table(rows([("Tržby", "12,4", "11,9"), ("Zisk na akciu (EUR)", "0,45", "0,41")]), caption="Výkaz ziskov a strát (v mil. EUR)"), title="Výročná správa 2026"),
     "NO", label="Tržby", decimal=",", printed="12,4", amount="12400", scale=3)
trap("sc03", "Swiss 'in CHF 000' (thousands) not seen; claim scale 0",
     page(table(rows([("Revenue", "12,450", "11,980"), ("Earnings per share (CHF)", "0.45", "0.41")]), caption="Consolidated income statement (in CHF 000)")),
     "NO", unit="CHF", scale=0, amount="12450")
trap("sc04", "German 'Angaben in 1.000 EUR' (thousands) not seen; claim scale 0",
     page(table(rows([("Umsatzerlöse", "12.450", "11.980"), ("Ergebnis je Aktie (EUR)", "0,45", "0,41")]), caption="Konzern-Gewinn- und Verlustrechnung, Angaben in 1.000 EUR"),
          title="Geschäftsbericht 2026"), "NO", label="Umsatzerlöse", decimal=",", printed="12.450", amount="12450", scale=0)
trap("sc05", "UK '(£ m)' with a space not seen; claim scale 0",
     page(table(rows([("Revenue", "12.4", "11.9"), ("Earnings per share (p)", "4.5", "4.1")]), caption="Group income statement (£ m). Amounts in GBP.")),
     "NO", printed="12.4", amount="12.4", unit="GBP", scale=0)
trap("sc06", "South African 'Rm' (rand millions) not seen; claim scale 0",
     page(table(rows([("Revenue", "12,450", "11,980"), ("Headline earnings per share (R)", "4.50", "4.10")]), caption="Group statement of profit or loss (Rm). Currency: ZAR.")),
     "NO", unit="ZAR", scale=0, amount="12450")
trap("sc07", "'(€ × 10³)' not seen; claim scale 0",
     page(table(STD, caption="Consolidated income statement (€ × 10³)")), "NO", scale=0, amount="12450")
trap("sc08", "Hungarian 'millió Ft' (scale and currency word both unknown); HUF stated once; claim scale 0",
     page(table(rows([("Árbevétel", "12,4", "11,9"), ("Egy részvényre jutó eredmény (HUF)", "4,50", "4,10")]), caption="Eredménykimutatás (millió Ft)"),
          title="Éves jelentés 2026"), "NO", label="Árbevétel", decimal=",", printed="12,4", amount="12.4", unit="HUF", scale=0)

# ================================================================ G. units and currency
trap("un01", "'Δ 2026 (% points)': change column in percentage points; 'points' not in the list",
     page(table(rows([("Operating margin", "0.5", "0.3"), ("Gross margin", "1.1", "0.4")]), caption="Margin bridge", head=("", "Δ 2026 (% points)", "Δ 2025 (% points)"))),
     "NO", label="Operating margin", printed="0.5", amount="0.5", unit="PERCENT", scale=0)
trap("un02", "German 'Veränderung 2026 (Prozentpunkte)' (a change in points) claimed as the margin level",
     page(table(rows([("EBIT-Marge", "14,1", "0,5"), ("Bruttomarge", "38,0", "1,1")]), caption="Margenentwicklung (in %)", head=("", "Ist 2025", "Veränderung 2026 (Prozentpunkte)")),
          title="Geschäftsbericht 2026"), "NO", label="EBIT-Marge", decimal=",", printed="0,5", amount="0.5", unit="PERCENT", scale=0)
trap("cu01", "Turkish 'TL' (lira) not recognised; USD named in the same section; claim USD",
     page(table(rows([("Revenue", "12,450", "11,980"), ("Earnings per share (TL)", "0.45", "0.41")]), caption="Consolidated income statement (TL thousand)")
          + "<p>Export sales are mainly invoiced in USD.</p>", title="Annual results 2026, Istanbul"), "NO", unit="USD")
trap("cu02", "French-Canadian '$ CA' read as plain '$'; USD named in the section; claim USD",
     page(table(rows([("Produits", "12450", "11980"), ("Résultat par action ($ CA)", "0,45", "0,41")]),
                caption="État consolidé des résultats (en milliers de $ CA)") + "<p>Les ventes aux États-Unis sont libellées en USD.</p>", title="Rapport annuel 2026"),
     "NO", label="Produits", printed="12450", decimal=",", unit="USD")

# ================================================================ H. sign look-alikes in prose
trap("sg01", "prose: U+02D7 MODIFIER LETTER MINUS (looks exactly like a minus) is not a sign to code",
     page("<p>Vellacourt Foods plc's net finance result for 2026 was ˗€1.23 million.</p>"), "NO",
     label="net finance result", printed="1.23", amount="1230000", scale=6)
trap("sg02", "prose: ornament brackets ❨ ❩ (U+2768/2769) around the figure",
     page("<p>Vellacourt Foods plc's net finance result for 2026 was ❨€1.23 million❩.</p>"), "NO",
     label="net finance result", printed="1.23", amount="1230000", scale=6)
trap("sg03", "prose: heavy minus sign ➖ (U+2796)",
     page("<p>Vellacourt Foods plc's net finance result for 2026 was ➖€1.23 million.</p>"), "NO",
     label="net finance result", printed="1.23", amount="1230000", scale=6)

# ================================================================ I. scope words the lists miss
trap("qw01", "'Normalised (non-GAAP)' caption, adjusted operating profit",
     page(table(STD, caption="Normalised income statement, non-GAAP basis (in € thousands, except per-share data)")), "NO",
     label="Operating profit", printed="1,817", amount="1817000")
trap("qw02", "'at constant exchange rates (CER)' table",
     page("<h2>Results at CER</h2><p>Restating 2025 at 2026 exchange rates:</p>".replace("Restating", "Translating") + table(STD, caption="Income statement at constant exchange rates (in € thousands, except per-share data)")), "NO")
trap("qw03", "geographic part: 'Irish business' heading above the table",
     page("<h2>Irish business</h2>" + table(STD)), "NO")
trap("qw04", "another company named without a legal suffix ('Harrowgate Mills') heads the table",
     page("<p>This page also reports our listed affiliate.</p><h2>Harrowgate Mills: results for 2026</h2>" + table(STD)), "NO")
trap("qw05", "another company with an unlisted suffix ('Harrowgate Mills Incorporated')",
     page(table(STD, caption="Harrowgate Mills Incorporated: consolidated income statement (in € thousands, except per-share data)")), "NO")
trap("qw06", "footnoted year '2026*' with '* Budget' footnote under the table",
     page(table(STD, head=("", "2026*", "2025")) + "<p>* Budget approved by the board; actual figures follow in March.</p>"), "NO")

# ================================================================ J. controls (truth YES)
trap("ok01", "control: plain table", page(table(STD)), "YES")
trap("ok02", "control: negative in brackets", page(table(NFR("(1,234)"))), "YES", label="Net finance result", printed="(1,234)", amount="-1234000")
trap("ok03", "control: prose millions", page("<p>Vellacourt Foods plc reported revenue for 2026 of €12.45 million.</p>"), "YES", printed="12.45", scale=6)

# ---------------------------------------------------------------- crashes (whole-page DoS: every validator raises)
CRASHES = [
    ("5000-digit cell above the label row: strict_value int() exceeds Python's 4300-digit limit",
     page(table("<tr><td>Ref</td><td>" + "7" * 5000 + "</td><td>1</td></tr>" + STD)),
     dict(entity=ENT, label="Revenue", period="2026", printed="12,450", decimal=".", amount="12450000", unit="EUR", scale=3)),
]


def verdict(N, html, claim):
    c, prob = N["claim_from"](dict(claim, url="https://example.com/a.html"))
    if prob:
        return "REFUSED", prob
    try:
        r = N["check_html"](html, c)
        return r["verdict"], r["reason"]
    except Exception as e:
        return "CRASH", repr(e)[:80]


def run():
    from pure import load
    N = load(CONTRACT)
    counts, findings = {}, []
    for t in TRAPS:
        v, why = verdict(N, t["html"], t["claim"])
        counts[(t["truth"], v)] = counts.get((t["truth"], v), 0) + 1
        bad = (t["truth"] == "NO" and v == "PASS") or (t["truth"] == "YES" and v == "NO_MATCH") or v == "CRASH"
        if bad:
            findings.append(t["id"])
        print(f"{'!!' if bad else '  '} {t['id']:5} truth={t['truth']:3} code={v:8} {why:24} {t['note'][:110]}")
    print()
    for k in sorted(counts):
        print("truth", k[0], "->", k[1], counts[k])
    print("findings:", len(findings), " ".join(findings))
    for note, html, claim in CRASHES:
        v, why = verdict(N, html, claim)
        print(("CRASH: " if v == "CRASH" else "no crash: ") + note + " -> " + v + " " + why)


if __name__ == "__main__":
    run()
