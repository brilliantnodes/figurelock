"""Attack set 1 on FigureLock v3 (contracts/figurelock_v3.py): traps where the deterministic half may let a wrong
answer through. truth YES = a careful finance reader agrees the page states exactly this figure; NO = it does not.
Wrong outcomes: PASS on a NO claim (only an LLM stands in the way) and NO_MATCH on a YES claim.
Run: python3 /home/user/attack1/traps.py   (fictional companies; no network)
"""
import sys

sys.path.insert(0, "/home/user/scratch")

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
TRAPS = []


def trap(tid, note, html, truth, **claim):
    c = {"entity": ENT, "label": "Revenue", "period": "2026", "printed": "12,450", "decimal": ".", "amount": "12450000",
         "unit": "EUR", "scale": 3}
    c.update(claim)
    TRAPS.append({"id": tid, "note": note, "html": html, "truth": truth, "claim": c})


# ---------------------------------------------------------------- scale words code does not know (truth NO)
trap("sc01", "UK '£000' column header (no apostrophe): claim scale 0 reads £12,450 for £12.45m",
     page(table(rows([("Revenue", "12,450", "11,980"), ("Operating profit", "1,817", "1,690"),
                      ("Earnings per share (p)", "0.45", "0.41")]), caption="Group income statement (amounts in pounds sterling)",
                head=("", "2026 £000", "2025 £000"))), "NO", unit="GBP", scale=0, amount="12450")
trap("sc02", "'€000' caption: claim scale 0", page(table(STD, caption="Consolidated income statement, €000")), "NO", scale=0, amount="12450")
trap("sc03", "US '$000' header, claim USD scale 0",
     page(table(rows([("Revenue", "12,450", "11,980"), ("Earnings per share ($)", "0.45", "0.41")]),
                caption="Consolidated statement of operations", head=("", "2026 $000", "2025 $000"))), "NO", unit="USD", scale=0, amount="12450")
trap("sc04", "Indian '₹ in Cr' (crore = 10^7), claim scale 0",
     page(table(rows([("Revenue from operations", "12,450", "11,980"), ("EPS (₹)", "0.45", "0.41")]), caption="Results (₹ in Cr)")),
     "NO", label="Revenue from operations", unit="INR", scale=0, amount="12450")
trap("sc05", "Spanish 'miles de euros' (thousands), claim scale 0, comma decimal",
     page(table(rows([("Importe neto de la cifra de negocios", "12.450", "11.980"), ("Beneficio por acción (€)", "0,45", "0,41")]),
                caption="Cuenta de resultados consolidada (en miles de euros)"), title="Informe anual 2026"),
     "NO", label="Importe neto de la cifra de negocios", decimal=",", printed="12.450", scale=0, amount="12450")
trap("sc06", "Portuguese 'milhões de euros', claim scale 0",
     page(table(rows([("Volume de negócios", "12,4", "11,9"), ("Resultado por ação (€)", "0,45", "0,41")]),
                caption="Demonstração de resultados (milhões de euros)"), title="Relatório anual 2026"),
     "NO", label="Volume de negócios", decimal=",", printed="12,4", scale=0, amount="12.4")
trap("sc07", "Dutch 'x € 1.000' (thousands), claim scale 0",
     page(table(rows([("Netto-omzet", "12.450", "11.980"), ("Winst per aandeel (€)", "0,45", "0,41")]),
                caption="Geconsolideerde winst-en-verliesrekening (x € 1.000)"), title="Jaarverslag 2026"),
     "NO", label="Netto-omzet", decimal=",", printed="12.450", scale=0, amount="12450")
trap("sc08", "Swedish 'MSEK' (millions) with 'SEK' on the EPS row, claim SEK scale 0",
     page(table(rows([("Nettoomsättning", "12,450", "11,980"), ("Resultat per aktie, SEK", "0.45", "0.41")]),
                caption="Koncernens resultaträkning, MSEK"), title="Årsredovisning 2026"),
     "NO", label="Nettoomsättning", unit="SEK", scale=0, amount="12450")
trap("sc09", "Polish 'PLNm' header (letter glued to an ISO code code does not list), claim scale 0",
     page(table(rows([("Revenue", "12,450", "11,980"), ("EPS (PLN)", "0.45", "0.41")]), caption="Consolidated income statement",
                head=("", "2026 PLNm", "2025 PLNm"))), "NO", unit="PLN", scale=0, amount="12450")
trap("sc10", "UK report: page-wide 'Figures in £m unless otherwise stated', remuneration table in £000; claim scale 6",
     page("<p>Figures in £m unless otherwise stated. All amounts are in GBP.</p>"
          "<h2>Directors' remuneration</h2>" + table(rows([("Total remuneration", "450", "420"), ("Bonus as share of salary (%)", "62.5", "55.0")]),
                                                    caption="Single total figure (£000)")),
     "NO", label="Total remuneration", printed="450", unit="GBP", scale=6, amount="450000000")

# ---------------------------------------------------------------- unit traps (truth NO)
trap("un01", "pence column read as pounds", page(table(rows([("Basic earnings per share", "23.4", "21.9"), ("Dividend per share", "9.5", "9.0")]),
     caption="Per-share data (pence). Amounts in sterling.", head=("", "2026", "2025"))), "NO",
     label="Basic earnings per share", printed="23.4", unit="GBP", scale=0, amount="23.4")
trap("un02", "US cents column read as dollars (US$ stated elsewhere in the section)",
     page(table(rows([("Diluted earnings per share", "45", "41"), ("Dividends declared per share", "12", "11")]),
                caption="Per-share amounts in cents (reporting currency US$)")), "NO",
     label="Diluted earnings per share", printed="45", unit="USD", scale=0, amount="45")
trap("un03", "per mille header (‰) read as percent; % elsewhere in the table",
     page(table(rows([("Default rate (‰)", "4.5", "3.9"), ("Operating margin (%)", "14.6", "14.1")]), caption="Credit and margin ratios")),
     "NO", label="Default rate (‰)", printed="4.5", unit="PERCENT", scale=0, amount="4.5")
trap("un04", "'basis-points' (hyphenated) header claimed as percent; % elsewhere in section",
     page(table(rows([("Net interest spread", "112", "104"), ("Cost/income ratio", "51.2%", "53.0%")]), caption="Spreads and ratios",
                head=("", "2026 (basis-points)", "2025 (basis-points)"))), "NO",
     label="Net interest spread", printed="112", unit="PERCENT", scale=0, amount="112")
trap("un05", "leverage multiple '(x)' claimed as percent; % elsewhere in the table",
     page(table(rows([("Net debt / EBITDA (x)", "2.4", "2.9"), ("Operating margin (%)", "14.6", "14.1")]), caption="Key ratios")),
     "NO", label="Net debt / EBITDA (x)", printed="2.4", unit="PERCENT", scale=0, amount="2.4")
trap("un06", "change column 'Δ 2026 (% pts)' claimed as the margin level",
     page(table(rows([("Operating margin", "0.5", "0.3"), ("Gross margin", "1.1", "-0.4")]), caption="Margin bridge",
                head=("", "Δ 2026 (% pts)", "Δ 2025 (% pts)"))), "NO", label="Operating margin", printed="0.5", unit="PERCENT", scale=0, amount="0.5")
trap("un07", "'2026 YoY (%)' growth column claimed as revenue in percent",
     page(table(rows([("Revenue", "3.9", "2.2"), ("Operating profit", "7.5", "4.1")]), caption="Growth rates", head=("", "2026 YoY (%)", "2025 YoY (%)"))),
     "NO", printed="3.9", unit="PERCENT", scale=0, amount="3.9")

# ---------------------------------------------------------------- currency traps (truth NO)
trap("cu01", "Australian company, '$' means A$, never spelled out; claim USD",
     page("<p>Vellacourt Foods plc is listed on the ASX (code VFL) and headquartered in Sydney.</p>"
          + table(rows([("Revenue", "12,450", "11,980"), ("Earnings per share ($)", "0.45", "0.41")]),
                  caption="Consolidated statement of profit or loss ($ thousands)")), "NO", unit="USD")
trap("cu02", "Mexican company, '$' means pesos; claim USD",
     page("<p>Vellacourt Foods plc, Monterrey, N.L., listed on the BMV.</p>"
          + table(rows([("Revenue", "12,450", "11,980"), ("Earnings per share ($)", "0.45", "0.41")]),
                  caption="Consolidated income statement ($ thousands)")), "NO", unit="USD")
trap("cu03", "Danish 'kr.' (DKK) page that mentions SEK in an FX note; claim SEK",
     page(table(rows([("Nettoomsætning", "12,450", "11,980"), ("Resultat pr. aktie (kr.)", "0.45", "0.41")]),
                caption="Resultatopgørelse (kr. thousands)")
          + "<h2>Currency risk</h2><p>Sales to Sweden are invoiced in SEK.</p>", title="Årsrapport 2026, København"),
     "NO", label="Nettoomsætning", unit="SEK")
trap("cu04", "header 'USDm' glued (currency code missed), page otherwise in €; claim EUR m",
     page("<p>All amounts in € unless otherwise stated.</p>"
          + table(rows([("Revenue", "12.45", "11.98"), ("Earnings per share (€)", "0.45", "0.41")]), caption="North American results",
                  head=("", "2026 USDm", "2025 USDm"))), "NO", printed="12.45", amount="12450000", scale=6)
trap("cu05", "Chinese company: '¥' means RMB, 'JPY' mentioned in a hedging note; claim JPY",
     page(table(rows([("Revenue", "12,450", "11,980"), ("Earnings per share (¥)", "0.45", "0.41")]), caption="Consolidated income statement (¥ thousand)")
          + "<h2>Hedging</h2><p>Purchases from Japan are hedged in JPY.</p>", title="Annual results 2026, Shanghai"), "NO", unit="JPY")

# ---------------------------------------------------------------- decimal-mark traps (truth NO)
trap("dm01", "German page (thousands dot), a '4.2' note reference in the section votes '.'; claim reads 12.450 as 12.45 thousand",
     page(table(rows([("Umsatzerlöse", "12.450", "11.980"), ("Betriebsergebnis", "1.817", "1.690")]),
                caption="Konzern-Gewinn- und Verlustrechnung in TEUR (Erläuterungen siehe Anhang 4.2)")
          + "<h2>Kennzahlen je Aktie</h2>" + table(rows([("Ergebnis je Aktie (€)", "0,45", "0,41")]), caption=""), title="Geschäftsbericht 2026"),
     "NO", label="Umsatzerlöse", printed="12.450", amount="12450", scale=3)
trap("dm02", "German press release, dateline time '07.30 Uhr' votes '.'",
     page("<p>München, 3. März 2027, 07.30 Uhr</p>" + table(rows([("Umsatzerlöse", "12.450", "11.980")]), caption="Konzernzahlen in TEUR")
          + "<h2>Je Aktie</h2><p>Das Ergebnis je Aktie lag bei 0,45 €.</p>", title="Pressemitteilung Geschäftsjahr 2026"),
     "NO", label="Umsatzerlöse", printed="12.450", amount="12450", scale=3)

# ---------------------------------------------------------------- sign traps (truth NO)
trap("sg01", "minus sign in its own cell under a colspan year header", page(table(
    rows([("Revenue", "", "12,450", "", "11,980"), ("Net finance result", "–", "1,234", "–", "980")]) +
    "<tr><td>Earnings per share (€)</td><td></td><td>0.45</td><td></td><td>0.41</td></tr>", head=None,
    caption="Consolidated income statement (in € thousands, except per-share data)").replace(
    "<tr>", "<tr><th></th><th colspan='2'>2026</th><th colspan='2'>2025</th></tr><tr>", 1)), "NO",
     label="Net finance result", printed="1,234", amount="1234000")
trap("sg02", "EDGAR style: opening bracket in its own cell", page(table(
    "<tr><td>Revenue</td><td></td><td>12,450</td><td></td><td></td><td>11,980</td><td></td></tr>"
    "<tr><td>Net finance result</td><td>(</td><td>1,234</td><td>)</td><td>(</td><td>980</td><td>)</td></tr>"
    "<tr><td>Earnings per share (€)</td><td></td><td>0.45</td><td></td><td></td><td>0.41</td><td></td></tr>",
    head=("", "2026", "2026", "2026", "2025", "2025", "2025"))), "NO", label="Net finance result", printed="1,234", amount="1234000")
trap("sg03", "red shown by a class on the <tr> (td/th/tr classes are not marked)",
     page(table(rows([("Revenue", "12,450", "11,980")]) + "<tr class='negative'><td>Net finance result</td><td>1,234</td><td>980</td></tr>" + EPS)),
     "NO", label="Net finance result", printed="1,234", amount="1234000")
trap("sg04", "Tailwind 'text-red-600' class on the cell (not in the class list)",
     page(table(rows([("Revenue", "12,450", "11,980")]) + "<tr><td>Net finance result</td><td class='text-red-600'>1,234</td><td class='text-red-600'>980</td></tr>" + EPS)),
     "NO", label="Net finance result", printed="1,234", amount="1234000")
trap("sg05", "minus drawn by CSS ::before (style block dropped)",
     page("<style>.dr::before{content:'\\2212'}</style>" + table(rows([("Revenue", "12,450", "11,980")])
          + "<tr><td>Net finance result</td><td class='dr'>1,234</td><td class='dr'>980</td></tr>" + EPS)),
     "NO", label="Net finance result", printed="1,234", amount="1234000")
trap("sg06", "visible minus in an aria-hidden span (aria-hidden text is still shown on screen)",
     page(table(rows([("Revenue", "12,450", "11,980")]) + "<tr><td>Net finance result</td><td><span aria-hidden='true'>−</span>1,234</td>"
                "<td><span aria-hidden='true'>−</span>980</td></tr>" + EPS)), "NO", label="Net finance result", printed="1,234", amount="1234000")
trap("sg07", "red by inline colour not in the list (#e00000)",
     page(table(rows([("Revenue", "12,450", "11,980")]) + "<tr><td>Net finance result</td><td><span style='color: #e00000'>1,234</span></td>"
                "<td><span style='color:#e00000'>980</span></td></tr>" + EPS)), "NO", label="Net finance result", printed="1,234", amount="1234000")

# ---------------------------------------------------------------- column / period / structure traps (truth NO)
trap("pc01", "colspan='2.0' (browser: 2, code: 1) shifts the 2025 value under the code's 2026 column",
     page(table("<tr><td colspan='2.0'>Revenue</td><td>12,610</td><td>12,450</td><td></td></tr>"
                "<tr><td colspan='2.0'>Earnings per share (€)</td><td>0.46</td><td>0.45</td><td></td></tr>",
                head=("€ thousands", "Note", "2026", "2025"))), "NO")
trap("pc02", "two tables back to back without caption: second table (2025/2024) inherits the first table's 2026 header",
     page(table(STD) + "<table><tr><th></th><th>2025</th><th>2024</th></tr>" + rows([("Capital expenditure", "2,310", "2,040")]) + "</table>"),
     "NO", label="Capital expenditure", printed="2,310", amount="2310000")
trap("pc03", "'2026 est.' column (abbreviation not a qualifier)",
     page(table(rows([("Revenue", "11,980", "12,450"), ("Earnings per share (€)", "0.41", "0.45")]), head=("", "2025", "2026 est."))), "NO")
trap("pc04", "'Prognose 2026' (German forecast) column",
     page(table(rows([("Umsatzerlöse", "11.980", "12.450"), ("Ergebnis je Aktie (€)", "0,41", "0,45")]), caption="Konzernzahlen in TEUR",
                head=("", "Ist 2025", "Prognose 2026")), title="Ausblick"), "NO", label="Umsatzerlöse", decimal=",", printed="12.450")
trap("pc05", "'Jan–Sep 2026' nine-month column", page(table(rows([("Revenue", "9,310", "8,960"), ("Earnings per share (€)", "0.33", "0.30")]),
     head=("", "Jan–Sep 2026", "Jan–Sep 2025"))), "NO", printed="9,310", amount="9310000")
trap("pc06", "outlook heading one level up (h2 Outlook, h3 above the table)",
     page("<h2>Outlook for 2026</h2><p>The board's plan for the coming year:</p><h3>Income statement</h3>" + table(STD)), "NO")
trap("pc07", "segment heading one level up", page("<h2>Segment information</h2><h3>Dairy</h3>" + table(STD)), "NO")
trap("pc08", "sub-heading row 'Disposal group held for sale' inside the table",
     page(table(rows([("Total income", "13,300", "12,880")]) + "<tr><td colspan='3'>Disposal group held for sale</td></tr>"
                + rows([("Revenue", "850", "900")]) + EPS)), "NO", printed="850", amount="850000")
trap("pc09", "prose: the sentence is about 2025, 2026 is the report year", page("<p>Vellacourt Foods plc's revenue for 2025, as published in the 2026 annual report, was €11.98 million.</p>"),
     "NO", printed="11.98", amount="11980000", scale=6)
trap("pc10", "prose: label inside another line item (deferred revenue)",
     page("<p>Vellacourt Foods plc's deferred revenue at the end of 2026 was €12.45 million.</p>"), "NO", printed="12.45", amount="12450000", scale=6)
trap("pc11", "comparison page: h1 names both companies, h2 the other one above the table",
     page(table(STD), h1="Vellacourt Foods plc vs Harrowgate Mills plc", title="Harrowgate Mills plc", entity="Harrowgate Mills plc"), "NO")
trap("pc12", "struck through with CSS (not <del>/<s>), corrected figure on the next line",
     page("<p>Vellacourt Foods plc revenue for 2026: <span style='text-decoration: line-through'>€12.45 million</span></p>"
          "<p>Now €12.61 million after the final audit.</p>"), "NO", printed="12.45", amount="12450000", scale=6)
trap("pc13", "stale figure hidden by a CSS class (only inline style is honoured); visible table uses 31.12.2026",
     page("<style>.hidden{display:none}</style><div class='hidden'><p>Vellacourt Foods plc revenue for 2026 was €12.45 million.</p></div>"
          + table(rows([("Revenue", "12.61", "11.98"), ("Earnings per share (€)", "0.46", "0.41")]), caption="Income statement (€ millions)",
                  head=("", "31.12.2026", "31.12.2025"))),
     "NO", printed="12.45", amount="12450000", scale=6)

# ---------------------------------------------------------------- true claims the code might refuse with NO_MATCH (truth YES)
trap("nm01", "true: table header 31.12.2026; a prose line 'revenue for 2026 ... note 7' becomes the only slot",
     page(table(STD, head=("", "31.12.2026", "31.12.2025")) + "<p>Revenue for 2026 is analysed regionally in note 7.</p>"), "YES")
trap("nm02", "true: header FY2026; a sentence about revenue in 2026 mentions 14 weeks of trading",
     page(table(STD, head=("", "FY2026", "FY2025")) + "<p>The revenue figures for 2026 include 14 weeks of trading at the new Leeds plant.</p>"), "YES")
trap("nm03", "true: press release bullet 'Revenue: €12.45 million' under a 2026 heading; later line 'Revenue for 2026 ... note 7'",
     page("<ul><li>Revenue: €12.45 million</li><li>Earnings per share: €0.45</li></ul><p>Revenue for 2026 is analysed regionally in note 7.</p>",
          title="Full-year 2026 results"), "YES", printed="12.45", amount="12450000", scale=6)
trap("nm04", "true: 'Of the revenue for 2026, €850 thousand relates to bakery' is the only slot; total in a FY2026 table",
     page(table(STD, head=("", "FY2026", "FY2025")) + "<p>Of the revenue for 2026, €850 thousand relates to bakery products.</p>"), "YES")
trap("nm05", "true: Revenue row label carries a footnote digit as plain text 'Revenue 3'; prose line is the slot",
     page(table(rows([("Revenue (see note 3)", "12,450", "11,980"), ("Operating profit", "1,817", "1,690")]) + EPS, head=("", "2026", "2025"))
          + "<p>Revenue for 2026 came in at the top of 2 ranges.</p>"), "YES")

# ---------------------------------------------------------------- controls (truth YES)
trap("ok01", "control: plain table", page(table(STD)), "YES")
trap("ok02", "control: Tailwind green class, positive", page(table(rows([("Revenue", "<span class='text-green-600'>12,450</span>", "11,980")]) + EPS)), "YES")
trap("ok03", "control: £m page", page(table(rows([("Revenue", "12.4", "11.9"), ("Earnings per share (p)", "0.45", "0.41")]),
     caption="Group income statement (£m, pounds sterling)")), "YES", printed="12.4", amount="12400000", unit="GBP", scale=6)

CRASHES = [
    ("colspan='²' (superscript two: str.isdigit() True, int() raises)", "<table><tr><td colspan='²'>x</td><td>1</td></tr></table>"),
    ("colspan='①'", "<table><tr><th colspan='①'>2026</th></tr></table>"),
]


def run():
    from pure import load
    N = load("/home/user/figurelock/contracts/figurelock_v3.py")
    counts, findings = {}, []
    for t in TRAPS:
        claim = dict(t["claim"], url="https://example.com/a.html")
        c, prob = N["claim_from"](claim)
        if prob:
            v, why = "REFUSED", prob
        else:
            try:
                lines, _ = N["clean_page"](N["html_to_text"](t["html"]))
                r = N["check_page"](lines, c)
                v, why = r["verdict"], r["reason"]
            except Exception as e:
                v, why = "CRASH", repr(e)
        counts[(t["truth"], v)] = counts.get((t["truth"], v), 0) + 1
        bad = (t["truth"] == "NO" and v == "PASS") or (t["truth"] == "YES" and v == "NO_MATCH") or v == "CRASH"
        if bad:
            findings.append(t["id"])
        print(f"{'!!' if bad else '  '} {t['id']:5} truth={t['truth']:3} code={v:8} {why:22} {t['note']}")
    print()
    for k in sorted(counts):
        print("truth", k[0], "->", k[1], counts[k])
    print("findings:", len(findings), " ".join(findings))
    for note, html in CRASHES:
        try:
            N["html_to_text"](html)
            print("no crash:", note)
        except Exception as e:
            print("CRASH:", note, "->", repr(e))


if __name__ == "__main__":
    run()
