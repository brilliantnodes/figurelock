# ==== figurelock_parse: begin (pure Python, no GenLayer imports; copy freely) ====
# FigureLock's deterministic half: page cleaning, span verification and parse_amount.
# The contract carries a byte-identical copy of this block; tests fail if they drift.
# Every function here is pure: the same input gives the same output on every node.
import hashlib
import json
import unicodedata
from html.parser import HTMLParser

PAGE_CHARS = 60000
MAX_MINOR = 10**30
MAX_QUOTE = 400
MAX_SPAN = 160

STATUSES = ("OK", "ABSTAIN", "UNREADABLE")
KINDS = ("AMOUNT", "PERCENT")
REASON_CLASS = {
    "U_FETCH": "FETCH", "U_EMPTY": "FETCH", "U_TOO_LONG": "SIZE", "U_WRONG_PAGE": "ENTITY",
    "A_NOT_FOUND": "LOCATE", "A_BAD_ANSWER": "LOCATE", "A_MODEL_ERROR": "LOCATE", "A_QUOTE_NOT_ON_PAGE": "LOCATE",
    "A_QUOTE_NOT_UNIQUE": "LOCATE", "A_VALUE_NOT_IN_QUOTE": "LOCATE", "A_VALUE_CELL": "LOCATE",
    "A_LABEL": "LOCATE", "A_PERIOD": "LOCATE", "A_SECTION": "LOCATE", "A_NO_CANDIDATE": "LOCATE", "A_CANDIDATES": "LOCATE",
    "A_CELL_MISMATCH": "LOCATE", "A_PROSE_NUMBERS": "LOCATE", "A_PROSE_QUALIFIER": "LOCATE",
    "A_MUST_INCLUDE": "LOCATE", "A_MUST_EXCLUDE": "LOCATE", "A_INJECTION": "LOCATE",
    "A_NO_DIGITS": "FORMAT", "A_LOOKALIKE_DIGITS": "FORMAT", "A_SEPARATOR_AMBIGUOUS": "FORMAT", "A_BAD_GROUPING": "FORMAT",
    "A_BAD_SIGN": "FORMAT", "A_SIGN_WORD": "FORMAT", "A_NIL": "FORMAT", "A_FOOTNOTE_AMBIGUOUS": "FORMAT", "A_WORDS": "FORMAT",
    "A_APPROXIMATE": "FORMAT", "A_CSS_SIGN": "FORMAT", "A_UNPARSEABLE": "FORMAT",
    "A_SCALE_CONFLICT": "SCALE", "A_SCALE_AMBIGUOUS": "SCALE", "A_SCALE_EXCEPTION": "SCALE",
    "A_CURRENCY_CONFLICT": "CURRENCY", "A_CURRENCY_MISMATCH": "CURRENCY", "A_CURRENCY_AMBIGUOUS": "CURRENCY", "A_NO_CURRENCY": "CURRENCY",
    "A_KIND": "KIND", "A_UNIT_CONFLICT": "KIND", "A_PRECISION": "RANGE", "A_TOO_LARGE": "RANGE",
}
UNREADABLE_CLASSES = ("FETCH", "SIZE", "ENTITY")
ABSTAIN_CLASSES = ("LOCATE", "FORMAT", "SCALE", "CURRENCY", "KIND", "RANGE")

MINOR = {"EUR": 2, "USD": 2, "GBP": 2, "CHF": 2, "CAD": 2, "AUD": 2, "NZD": 2, "SGD": 2, "HKD": 2, "CNY": 2, "SEK": 2, "NOK": 2,
         "DKK": 2, "INR": 2, "ZAR": 2, "AED": 2, "SAR": 2, "BRL": 2, "MXN": 2, "PLN": 2, "CZK": 2, "HUF": 2, "TRY": 2,
         "JPY": 0, "KRW": 0, "ISK": 0, "CLP": 0, "KWD": 3, "BHD": 3, "OMR": 3, "JOD": 3}
DOLLARS = ("USD", "CAD", "AUD", "NZD", "SGD", "HKD", "TWD", "MXN", "BND", "BSD", "BBD", "BZD", "FJD", "JMD", "LRD", "NAD", "TTD")
POUNDS = ("GBP", "EGP", "LBP", "SYP", "SDG", "SSP", "GIP", "FKP", "SHP")
FRANCS = ("CHF", "XOF", "XAF", "XPF", "CDF", "GNF", "RWF", "BIF", "DJF", "KMF")
RUPEES = ("INR", "PKR", "LKR", "NPR", "MUR", "SCR")
KRONER = ("SEK", "NOK", "DKK", "ISK")
# currency statements -> the ISO codes they can mean (lower case keys; symbols as written)
CURRENCY_TOKENS = {
    "€": ("EUR",), "eur": ("EUR",), "euro": ("EUR",), "euros": ("EUR",),
    "$": DOLLARS, "dollar": DOLLARS, "dollars": DOLLARS,
    "us$": ("USD",), "usd": ("USD",), "c$": ("CAD",), "ca$": ("CAD",), "cad": ("CAD",), "a$": ("AUD",), "au$": ("AUD",), "aud": ("AUD",),
    "nz$": ("NZD",), "nzd": ("NZD",), "s$": ("SGD",), "sgd": ("SGD",), "hk$": ("HKD",), "hkd": ("HKD",), "r$": ("BRL",), "brl": ("BRL",),
    "£": ("GBP",), "gbp": ("GBP",), "sterling": ("GBP",), "pound": POUNDS, "pounds": POUNDS,
    "¥": ("JPY", "CNY"), "yen": ("JPY",), "jpy": ("JPY",), "cny": ("CNY",), "rmb": ("CNY",), "yuan": ("CNY",),
    "chf": ("CHF",), "fr.": FRANCS, "sfr.": ("CHF",), "sfr": ("CHF",), "francs": FRANCS, "franc": FRANCS,
    "kr": KRONER, "kr.": KRONER, "sek": ("SEK",), "nok": ("NOK",), "dkk": ("DKK",), "isk": ("ISK",),
    "₹": ("INR",), "inr": ("INR",), "rs": RUPEES, "rs.": RUPEES, "rupees": RUPEES, "rupee": RUPEES, "zar": ("ZAR",), "rand": ("ZAR",),
    "₩": ("KRW",), "krw": ("KRW",), "won": ("KRW",),
}
for _c in MINOR:
    CURRENCY_TOKENS.setdefault(_c.lower(), (_c,))
# words that narrow a following "dollars"/"francs"/"pounds"
CURRENCY_ADJ = {"us": ("USD",), "u.s.": ("USD",), "american": ("USD",), "canadian": ("CAD",), "australian": ("AUD",),
                "singapore": ("SGD",), "hong": ("HKD",), "swiss": ("CHF",), "zealand": ("NZD",), "egyptian": ("EGP",),
                "indian": ("INR",), "pakistani": ("PKR",), "icelandic": ("ISK",), "swedish": ("SEK",), "norwegian": ("NOK",), "danish": ("DKK",)}
SCALE_WORDS = {"thousand": 3, "thousands": 3, "tsd": 3, "tsd.": 3, "tausend": 3, "milliers": 3, "migliaia": 3, "000s": 3,
               "million": 6, "millions": 6, "mn": 6, "mm": 6, "mio": 6, "mio.": 6, "mln": 6, "milioni": 6, "millones": 6,
               "billion": 9, "billions": 9, "bn": 9, "bln": 9, "mrd": 9, "mrd.": 9, "milliard": 9, "milliards": 9, "miliardi": 9,
               "trillion": 12, "trillions": 12, "tn": 12}
SCALE_LETTERS = {"k": 3, "m": 6, "b": 9}
SCALE_COMPOUND = {"teur": (3, "EUR"), "keur": (3, "EUR"), "tchf": (3, "CHF"), "kchf": (3, "CHF"), "tusd": (3, "USD"), "kusd": (3, "USD"),
                  "meur": (6, "EUR"), "mchf": (6, "CHF"), "musd": (6, "USD"), "mgbp": (6, "GBP"), "k€": (3, "EUR"), "t€": (3, "EUR"),
                  "m€": (6, "EUR"), "md€": (9, "EUR"), "mrd€": (9, "EUR")}
PERCENT_WORDS = {"%": "pct", "percent": "pct", "pct": "pct", "pct.": "pct", "bp": "bp", "bps": "bp", "bp.": "bp"}
APPROX_WORDS = ("approximately", "approx", "approx.", "about", "around", "circa", "ca", "ca.", "c.", "roughly", "nearly", "almost",
                "over", "under", "some", "~", "≈", "±", "<", ">", "≤", "≥", "more", "less", "least", "up", "to", "than", "at")
NIL_WORDS = ("nil", "none", "n/a", "na", "n.a.", "—", "―", "-", "–", "−")
AI_WORDS = ("ai", "a.i.", "llm", "llms", "chatbot", "assistant", "gpt", "chatgpt", "prompt", "prompts", "instruction", "instructions",
            "language model", "validator", "validators", "ignore previous", "ignore all", "ignore the", "system prompt")
SIGN_WORDS = ("loss", "losses", "deficit", "negative", "outflow", "outflows", "minus")
CURRENCY_NOUNS = ("dollar", "dollars", "francs", "franc", "pound", "pounds", "rupee", "rupees", "krona", "kronor", "krone", "kroner")
COLUMN_QUALIFIERS = ("budget", "forecast", "target", "guidance", "outlook", "plan", "estimate", "estimated", "q1", "q2", "q3", "q4", "h1", "h2",
                     "half", "quarter", "three months", "six months", "nine months")
PROSE_QUALIFIERS = COLUMN_QUALIFIERS + ("excluding", "adjusted", "pro forma", "underlying", "like-for-like", "expected", "expects", "projected")
# Words anywhere in a prose figure's sentence (outside the label) that make the figure an estimate.
BOUND_WORDS = ("approximately", "approximate", "approx", "circa", "roughly", "estimate", "estimated", "est.", "thereabouts",
               "give or take")
# Bounds only when they touch the figure: the text just before it ends with one ("more than EUR 5 million"), or the
# text just after it starts with one ("EUR 5 million or more"), so that "more than last year", "under IFRS",
# "over the year" or "plus VAT" elsewhere in the sentence do not (independent check, 17 Dec 2026).
BOUND_BEFORE = ("more than", "less than", "fewer than", "greater than", "higher than", "lower than", "over", "under", "above",
                "below", "beyond", "about", "around", "some", "nearly", "almost", "approximately", "roughly", "circa", "c.", "ca",
                "ca.", "at least", "at most", "up to", "close to", "as much as", "as little as", "as high as", "as low as",
                "in excess of", "exceeding", "exceeded", "exceeds", "exceed", "upward of", "upwards of", "north of", "south of",
                "shy of", "short of", "in the region of", "on the order of", "in the order of", "topped", "topping", "tops",
                "surpassed", "surpassing", "surpasses", "a minimum of", "a maximum of", "minimum of", "maximum of", "min", "max",
                "min.", "max.", "plus", "+", "~", "≈", "<", ">", "≤", "≥")
BOUND_AFTER = ("or more", "or less", "or so", "or higher", "or lower", "or greater", "or above", "or below", "or over", "or under",
               "or thereabouts", "and above", "and up", "and upwards", "and over", "and more", "and counting", "at least",
               "at most", "at the least", "at the most", "minimum", "maximum", "min", "max", "approximately", "approx", "roughly",
               "+", "plus.", "plus,", "plus;", "plus)")
# "plus" right after the figure is a bound when a function word or the end follows it ("EUR 5 million plus for the
# year"); "plus VAT" or "plus interest" adds another item and reads as before.
PLUS_THEN = ("for", "in", "during", "over", "this", "last", "the", "a", "an", "and", "or", "from", "since", "at", "of", "on",
             "to", "by", "with", "as", "according", "compared", "versus", "vs", "vs.", "year", "annually", "per", "each", "so")
# Words touching a prose figure that make it a change, a comparison or a rate rather than the level asked for (second
# independent check, 17 Dec 2026: "Acme revenue was down EUR 5 million", "EUR 5 million higher than in 2024", "EUR 5
# million below zero", "EUR 5 each" were read as revenue of EUR 5 million or EUR 5). Before the figure the text ends
# with one; after it the text starts with one. "over", "under" and "a year" stay out ("EUR 5 million over the year",
# "under IFRS", "EUR 5 million a year" are levels); a comma between the figure and the word keeps it an aside
# ("EUR 5 million, more than last year").
CHANGE_BEFORE = ("by", "down", "rose", "grew", "fell", "increased", "decreased", "declined", "dropped", "gained", "jumped",
                 "climbed", "slipped", "slid", "shrank", "expanded", "contracted", "improved", "deteriorated", "a further",
                 "an additional", "another", "an extra", "increase of", "decrease of", "rise of", "fall of", "drop of", "gain of",
                 "growth of", "decline of", "change of", "improvement of", "shortfall of", "swing of")
CHANGE_AFTER = ("more", "less", "higher", "lower", "above", "below", "up", "down", "ahead", "behind", "better", "worse",
                "short", "shy", "increase", "increases", "decrease", "rise", "fall", "drop", "gain", "growth", "decline",
                "improvement", "shortfall", "gap", "difference", "change", "swing", "of growth", "in growth", "each", "apiece",
                "a share", "a head", "per head", "times", "a month", "a week", "a day", "monthly", "weekly", "daily", "in the red")
PAGE_WIDE = ("all amounts", "all figures", "unless otherwise", "amounts in", "figures in", "amounts are", "figures are", "expressed in",
             "presented in", "stated in")
PER_SHARE_WORDS = ("share", "shares", "eps", "%", "per cent", "percent", "ratio", "per unit")
MONTHS_FULL = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
               "november", "december", "sept")
MONTH3 = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
CSS_SIGN = "[sign?]"
CSS_NEG_CLASSES = ("neg", "negative", "minus", "loss", "debit", "red", "num-neg", "negative-number")
CSS_RED = ("color:red", "color:#f00", "color:#ff0000", "color:#c00", "color:#cc0000", "color:#d00", "color:#dd0000", "color:rgb(255,0,0)",
           "color:crimson", "color:darkred", "color:firebrick")
CURRENCY_PHRASES = ("amounts in", "figures in", "expressed in", "presented in", "reported in", "stated in", "denominated in",
                    "all amounts", "currency:")
MINUS = ("-", "−", "–", "‒", "‐", "‑", "﹣")
EMDASH = ("—", "―")
FOOTNOTE_SYMBOLS = ("*", "†", "‡", "§")
GROUP_CHARS = (",", ".", " ", "'", "’")
ZERO_WIDTH = ("​", "‌", "‍", "⁠", "⁡", "⁢", "⁣", "⁤", "﻿", "­", "᠎")
BIDI = ("‪", "‫", "‬", "‭", "‮", "⁦", "⁧", "⁨", "⁩", "‎", "‏", "؜")
DIGITS = "0123456789"
UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
         "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
         "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
BIG = {"thousand": 3, "million": 6, "billion": 9, "trillion": 12}
SKIP_TAGS = ("script", "style", "noscript", "template", "head", "svg", "iframe", "object", "del", "s", "strike")
VOID_TAGS = ("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr", "param")
BLOCK_TAGS = ("p", "div", "li", "ul", "ol", "dl", "dt", "dd", "section", "article", "header", "footer", "main", "nav", "aside",
              "blockquote", "pre", "figure", "figcaption", "caption", "table", "thead", "tbody", "tfoot", "address", "form",
              "fieldset", "legend", "details", "summary", "hr", "br", "body", "html")
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")


def reason_class(code: str) -> str:
    return REASON_CLASS.get(code, "")


def sha(text: str) -> str:
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()


# ------------------------------------------------------------------ HTML to text


class _Text(HTMLParser):
    """FigureLock's own HTML-to-text converter: rows are lines, cells are joined by ' | ',
    headings start with '# ', <sup>/<sub> become '^x', hidden elements are dropped."""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.lines = []
        self.buf = []
        self.skip_tag = None
        self.skip_depth = 0
        self.row = None
        self.cell = None
        self.colspan = 1
        self.sup = None
        self.sup_depth = 0
        self.cell_depth = 0
        self.after_sup = False

    def _sink(self, s):
        if self.after_sup and s:
            self.after_sup = False
            if self.sup is None and unicodedata.normalize("NFKC", s[0]) in tuple(DIGITS):
                s = "\ufffd" + s  # "1<sup>2</sup>5": a mark inside a number is never a footnote (independent check, 17 Dec)
        if self.sup is not None:
            self.sup.append(s)
        elif self.cell is not None:
            self.cell.append(s)
        else:
            self.buf.append(s)

    def _newline(self):
        if self.cell is not None:
            self._sink(" ")
            return
        line = "".join(self.buf)
        self.buf = []
        if line.strip():
            self.lines.append(line)

    def _end_cell(self):
        if self.cell is None:
            return
        text = " ".join("".join(self.cell).split())
        if self.row is None:
            self.row = []
        self.row.append(text)
        for _ in range(self.colspan - 1):
            self.row.append("")
        self.cell = None
        self.colspan = 1

    def _end_row(self):
        self._end_cell()
        if self.row is not None:
            if any(c for c in self.row):
                self._newline()
                self.lines.append(" | ".join(self.row))
            self.row = None

    def handle_starttag(self, tag, attrs):
        self.after_sup = False
        tag = tag.lower()
        if self.skip_tag is not None:
            if tag == self.skip_tag:
                self.skip_depth += 1
            return
        a = {str(k).lower(): ("" if v is None else str(v)) for k, v in attrs}
        style = "".join(a.get("style", "").lower().split())
        hidden = ("hidden" in a or a.get("aria-hidden", "").lower() == "true" or "display:none" in style
                  or "visibility:hidden" in style)
        if tag in SKIP_TAGS or (hidden and tag not in VOID_TAGS):
            self.skip_tag, self.skip_depth = tag, 1
            return
        cls = [c for c in a.get("class", "").lower().split() if c]
        css_neg = any(c in CSS_NEG_CLASSES or "neg" in c for c in cls) or any(r in style for r in CSS_RED)
        if css_neg and tag not in ("td", "th", "tr"):
            self._sink(CSS_SIGN + " ")  # a sign shown only by colour or a class: made visible, and never parsed
        if tag in ("sup", "sub"):
            if self.sup is None:
                self.sup = []
                self.sup_depth = 1
            else:
                self.sup_depth += 1
            return
        if tag == "tr":
            self._end_row()
            self._newline()
            self.row = []
            return
        if tag in ("td", "th"):
            self._end_cell()
            if self.row is None:
                self._newline()
                self.row = []
            self.cell = []
            span = a.get("colspan", "1").strip()
            self.colspan = int(span) if span.isdigit() and 1 <= int(span) <= 50 else 1
            if css_neg:
                self._sink(CSS_SIGN + " ")
            return
        if tag in HEADINGS:
            self._newline()
            self._sink("# ")
            return
        if tag in BLOCK_TAGS:
            self._newline()

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if self.skip_tag is not None:
            return
        if tag in BLOCK_TAGS:
            self._newline()

    def handle_endtag(self, tag):
        self.after_sup = False
        tag = tag.lower()
        if self.skip_tag is not None:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth == 0:
                    self.skip_tag = None
            return
        if tag in ("sup", "sub") and self.sup is not None:
            self.sup_depth -= 1
            if self.sup_depth == 0:
                inner = "".join("".join(self.sup).split())
                self.sup = None
                if inner:
                    self._sink("^" + inner)
                    self.after_sup = True
            return
        if tag in ("td", "th"):
            self._end_cell()
            return
        if tag == "tr":
            self._end_row()
            return
        if tag in ("table", "thead", "tbody", "tfoot"):
            self._end_row()
            self._newline()
            return
        if tag in HEADINGS or tag in BLOCK_TAGS:
            self._newline()

    def handle_data(self, data):
        if self.skip_tag is not None:
            return
        self._sink(data.replace("|", "¦").replace("^", "\ufffd"))  # a caret in the text is never a footnote mark

    def text(self):
        self._end_row()
        self._newline()
        return "\n".join(self.lines)


def html_to_text(html) -> str:
    if isinstance(html, (bytes, bytearray)):
        html = bytes(html).decode("utf-8", errors="replace")
    p = _Text()
    p.feed(str(html or ""))
    p.close()
    return p.text()


# ------------------------------------------------------------------ cleaning


def _is_super(ch: str) -> bool:
    """Superscripts, subscripts, circled and bracketed digits ('¹', '①', '⑴'): footnote marks that NFKC
    would otherwise turn into plain digits glued to a figure."""
    d = unicodedata.decomposition(ch)
    if d.startswith("<super>") or d.startswith("<sub>") or d.startswith("<circle>"):
        return True
    return unicodedata.category(ch) == "No" and d.startswith("<compat>")


def clean_line(s: str) -> str:
    """One line as compared: superscripts to '^x' before NFKC (followed by U+FFFD when a plain digit comes right after
    them), NFKC, invisible characters out, direction controls made visible (U+FFFD), white space collapsed."""
    out, run = [], []
    for ch in str(s):
        if unicodedata.category(ch) == "No" and not _is_super(ch):
            ch = "\ufffd"  # fractions and other number signs: never read as digits
        if _is_super(ch):
            run.append(ch)
            continue
        if run:
            out.append("^" + unicodedata.normalize("NFKC", "".join(run)))
            if ch in DIGITS or unicodedata.normalize("NFKC", ch) in tuple(DIGITS):
                out.append("\ufffd")  # "1²5": a mark inside a number is never a footnote (independent check, 17 Dec 2026)
            run = []
        out.append(ch)
    if run:
        out.append("^" + unicodedata.normalize("NFKC", "".join(run)))
    t = unicodedata.normalize("NFKC", "".join(out))
    for z in ZERO_WIDTH:
        t = t.replace(z, "")
    for b in BIDI:
        t = t.replace(b, "�")
    t = "".join(" " if (c.isspace() or (ord(c) < 32) or 127 <= ord(c) <= 159) else c for c in t)
    return " ".join(t.split())


def clean_page(text) -> tuple:
    """(lines, too_long): the page as a list of cleaned, non-empty lines."""
    if isinstance(text, (bytes, bytearray)):
        text = bytes(text).decode("utf-8", errors="replace")
    lines = []
    total = 0
    for raw in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        ln = clean_line(raw)
        if ln:
            lines.append(ln)
            total += len(ln) + 1
            if total > PAGE_CHARS:
                return [], True
    return lines, False


def norm_span(s) -> str:
    return clean_line(str(s if s is not None else "").replace("\n", " "))


def fence_safe(text: str) -> str:
    s = str(text)
    while "==" in s:
        s = s.replace("==", "=")
    return s


# ------------------------------------------------------------------ text helpers


def lower(s: str) -> str:
    return str(s).lower()


def _cls(ch: str) -> str:
    if ch.isdigit():
        return "d"
    if ch.isalpha():
        return "a"
    return ""


def find_bounded(hay: str, needle: str) -> int:
    """Index of the first occurrence of needle in hay with no letter glued to a letter end,
    and no digit glued to a digit end; -1 if none."""
    if not needle:
        return -1
    i = hay.find(needle)
    while i >= 0:
        before = hay[i - 1] if i > 0 else ""
        after = hay[i + len(needle)] if i + len(needle) < len(hay) else ""
        ok_b = not (before and _cls(before) and _cls(before) == _cls(needle[0]))
        ok_a = not (after and _cls(after) and _cls(after) == _cls(needle[-1]))
        if ok_b and ok_a:
            return i
        i = hay.find(needle, i + 1)
    return -1


def count_occurrences(hay: str, needle: str) -> int:
    n, i = 0, hay.find(needle)
    while i >= 0:
        n += 1
        i = hay.find(needle, i + 1)
    return n


def strip_footnote_marks(s: str) -> str:
    """s without '^x' footnote marks."""
    out, i = [], 0
    while i < len(s):
        if s[i] == "^":
            i += 1
            while i < len(s) and not s[i].isspace():
                i += 1
            continue
        out.append(s[i])
        i += 1
    return "".join(out)


def cells(line: str) -> list:
    return [c.strip() for c in line.split("|")]


def cell_at(cs: list, idx: int) -> str:
    """The cell at idx; an empty cell (a colspan continuation) takes the nearest non-empty cell to its left, never the label cell."""
    k = idx
    while k >= 1:
        if k < len(cs) and cs[k]:
            return cs[k]
        k -= 1
    return ""


def is_row(line: str) -> bool:
    return "|" in line


def strip_marks(s: str) -> str:
    """A label without footnote marks and a trailing colon, lower case."""
    t = lower(s)
    out, i = [], 0
    while i < len(t):
        if t[i] == "^":
            i += 1
            while i < len(t) and not t[i].isspace():
                i += 1
            continue
        out.append(t[i])
        i += 1
    t = "".join(out)
    for f in FOOTNOTE_SYMBOLS:
        t = t.replace(f, "")
    t = " ".join(t.split())
    changed = True
    while changed:
        changed = False
        t = t.strip()
        if t.endswith(":"):
            t, changed = t[:-1], True
        if len(t) >= 4 and t.endswith(")") and t[-3] == "(" and t[-2].isalpha() and t[-4] == " ":
            t, changed = t[:-4], True
    return t.strip()


# ------------------------------------------------------------------ tokens


def tokens(s: str) -> list:
    """(kind, text, start, end): NUM digit runs with inner separators, WORD letter runs
    (with '.', '$', '€' and '&' glued where they belong to a currency or scale word), SYM single characters."""
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if ch.isspace():
            i += 1
            continue
        # A leading decimal mark (".5", ",5", "€.75m") is part of the number: dropping it would read 0.5 as 5
        # (portal steward, 17 December 2026). Only when no digit or separator comes just before it.
        lead = ch in (".", ",") and i + 1 < n and s[i + 1] in DIGITS and (i == 0 or s[i - 1] not in DIGITS + ".,'’")
        if ch in DIGITS or lead:
            j = i + 1
            while j < n:
                c = s[j]
                if c in DIGITS:
                    j += 1
                elif c in GROUP_CHARS and j + 1 < n and s[j + 1] in DIGITS and (c != " " or _space_group(s, j)):
                    j += 1
                else:
                    break
            out.append(("NUM", s[i:j], i, j))
            i = j
            continue
        if ch.isalpha():
            j = i + 1
            while j < n and (s[j].isalpha() or (s[j] in "$€" and j == i + 1) or (s[j] in "$€" and s[i:j].lower() in ("us", "ca", "au", "nz", "hk", "md", "mrd"))):
                j += 1
                if s[j - 1] in "$€":
                    break
            if j < n and s[j] == "." and s[i:j].lower() in ("fr", "sfr", "kr", "rs", "mio", "mrd", "tsd", "approx", "ca", "c", "pct", "bp", "n", "a"):
                j += 1
            if j < n and s[j] == "$" and s[i:j].lower() in ("us", "c", "ca", "a", "au", "nz", "s", "hk", "r"):
                j += 1
            out.append(("WORD", s[i:j], i, j))
            i = j
            continue
        out.append(("SYM", ch, i, i + 1))
        i += 1
    return out


def _space_group(s: str, j: int) -> bool:
    """A space at j continues a number only when exactly three digits follow it."""
    k = j + 1
    while k < len(s) and s[k] in DIGITS:
        k += 1
    return k - (j + 1) == 3


def _currency_of(tok_text: str):
    return CURRENCY_TOKENS.get(lower(tok_text))


def currency_sets(s: str) -> list:
    """Every currency statement in s, as a tuple of ISO codes."""
    toks = tokens(s)
    out = []
    i = 0
    while i < len(toks):
        kind, t, _a, _b = toks[i]
        lt = lower(t)
        if kind == "WORD" and lt in CURRENCY_ADJ and i + 1 < len(toks) and lower(toks[i + 1][1]) in CURRENCY_NOUNS + ("kong",):
            j = i + 1
            if lower(toks[j][1]) == "kong":
                j += 1
            out.append(CURRENCY_ADJ[lt])
            i = j + 1
            continue
        if kind == "WORD" and lt in SCALE_COMPOUND:
            out.append((SCALE_COMPOUND[lt][1],))
        elif kind == "WORD" and lt == "r" and _num_next(toks, i):
            out.append(("ZAR",))
        elif lt in CURRENCY_TOKENS and lt not in ("r",):
            if lt in ("pound", "pounds") and i + 1 < len(toks) and lower(toks[i + 1][1]) == "sterling":
                out.append(("GBP",))
                i += 2
                continue
            out.append(CURRENCY_TOKENS[lt])
        elif kind == "SYM" and t in ("€", "$", "£", "¥", "₹", "₩"):
            out.append(CURRENCY_TOKENS[t])
        i += 1
    return out


def _num_next(toks, i) -> bool:
    return i + 1 < len(toks) and toks[i + 1][0] == "NUM" and toks[i + 1][2] - toks[i][3] <= 1


def _is_currency_tok(tok) -> bool:
    lt = lower(tok[1])
    return lt in CURRENCY_TOKENS or tok[1] in ("€", "$", "£", "¥", "₹", "₩")


def scale_declarations(s: str) -> list:
    """Scale statements in s that are not a number's own suffix: list of powers of ten."""
    toks = tokens(s)
    out = []
    for i, (kind, t, a, b) in enumerate(toks):
        lt = lower(t)
        prev = toks[i - 1] if i > 0 else None
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        after_num = prev is not None and prev[0] == "NUM" and a - prev[3] <= 1
        if kind == "NUM" and t == "000":
            if (prev is not None and (prev[1] in ("'", "’", "(") or _is_currency_tok(prev)) and a - prev[3] == 0) or \
               (nxt is not None and nxt[1] in ("s", ")") and nxt[2] == b):
                out.append(3)
            continue
        if kind != "WORD" or after_num:
            continue
        if lt in SCALE_WORDS:
            out.append(SCALE_WORDS[lt])
        elif lt in SCALE_COMPOUND:
            out.append(SCALE_COMPOUND[lt][0])
        elif lt in SCALE_LETTERS:
            near = [x for x in (prev, nxt) if x is not None]
            if any(_is_currency_tok(x) for x in near):
                out.append(SCALE_LETTERS[lt])
    return out


def _is_year(tok) -> bool:
    return tok[0] == "NUM" and len(tok[1]) == 4 and tok[1].isdigit() and 1900 <= int(tok[1]) <= 2100


def percent_units(s: str, statement: bool = False) -> set:
    """The percent units a text states: "pct" (%, percent, per cent, pct) and "bp" (bp, bps, basis points).
    An abbreviation bp/bps is a unit after "(" or "["; a lower-case "bps" is one also as the whole text or after
    "in", ",", "/" or a year. An upper-case "BP" is never one (BP plc, "2026 BP" for a business plan). Elsewhere
    ("Stake in bp", "2026 bp", "Spread BPS", "2026 BPS") it may be a name and gives "?" (ambiguous). Any unit right after a number that is not a year ("+200 bp parallel up",
    "Up 1% scenario") is that number's unit, not the figure's, and gives "?" too.
    statement=True is for text around the figure (section rows, captions, notes, the rest of its line): only
    a unit stated as such counts, directly after "in", "(" or "[", and an ambiguous one is ignored."""
    toks = tokens(s)
    out = set()
    i = 0
    while i < len(toks):
        t = toks[i][1]
        lt = lower(t)
        prev = lower(toks[i - 1][1]) if i > 0 else ""
        unit, n = "", 1
        if t == "%" or lt in ("percent", "pct", "pct."):
            unit = "pct"
        elif lt == "per" and i + 1 < len(toks) and lower(toks[i + 1][1]) == "cent":
            unit, n = "pct", 2
        elif lt == "basis" and i + 1 < len(toks) and lower(toks[i + 1][1]) in ("point", "points"):
            unit, n = "bp", 2
        elif lt in ("bp", "bps", "bp."):
            definite = (prev in ("(", "[")
                        or (t == "bps" and (len(toks) == 1 or prev in ("in", ",", "/") or (i > 0 and _is_year(toks[i - 1])))))
            if t == "BP":
                definite = False  # BP plc, a "(BP)" ticker, "2026 BP" (business plan): never a unit
            unit = "bp" if definite else ("" if statement else "?")
        if unit and i > 0 and toks[i - 1][0] == "NUM" and not _is_year(toks[i - 1]):
            unit = "" if statement else "?"  # "+200 bp", "Up 1%": the unit of that number
        if unit and statement and prev not in ("in", "(", "["):
            unit = ""
        if unit:
            out.add(unit)
        i += n
    return out


def has_percent(s: str) -> bool:
    return bool(percent_units(s))


def _unit(have: str, new: str) -> str:
    """A value's percent mark: one unit, or "?" when the value carries two different ones ("1% bp")."""
    return new if have in ("", new) else "?"


def row_kind(line: str) -> str:
    """A table row is "data" (it holds an amount), "section" (every value cell empty), "dashes" (a dash or "nm"
    where values would be) or "heading" (column headings, such as "in % | 2026 | 2025")."""
    if data_row(line):
        return "data"
    vals = [lower(c.strip()) for c in cells(line)[1:]]
    if not any(vals):
        return "section"
    if any(v in NIL_WORDS or v in ("nm", "n/m", "n.m.") for v in vals if v):
        return "dashes"
    return "heading"


def heading_rows(lines: list, a: int, q: int) -> list:
    """The figure's own heading rows: the nearest run of heading rows above it in its table, with only data rows
    and rows of dashes between. The run ends at the first row above it that is not a heading row, so headings
    above a later sub-heading row ("Capital ratios | 2026 | 2025") are not the figure's own; a section row
    ("Capital ratios" with empty cells) between the figure and its headings also splits the table, and then the
    figure has no headings of its own."""
    out = []
    for j in range(q - 1, a - 1, -1):
        kind = row_kind(lines[j])
        if kind == "heading":
            out.append(j)
        elif out or kind == "section":
            break
    return out


def context_units(lines: list, q: int, a: int, b: int, idx: int, row: bool, rest: str) -> set:
    """Percent units stated around a figure, beyond the figure, its row label, its column headers and the
    table's corner: the nearest section row above it in its table (a row whose value cells are all empty; the
    walk stops there, unit or not), in prose the rest of its line, and unit statements on the lines of its
    scale scope that hold no figure ("All spreads are in basis points.", a caption "Key ratios (%)"). Only
    units stated as such count (percent_units statement mode). These can make a PERCENT reading abstain when
    they disagree with its unit; they never set the unit on their own."""
    out = set()
    if row:
        for j in range(q - 1, a - 1, -1):
            cs = cells(lines[j])
            if any(c.strip() for c in cs[1:]):
                continue  # a data row, a row of dashes or a header row: not a section row
            out |= percent_units(cs[0], statement=True)
            break
    else:
        out |= percent_units(rest, statement=True)
    for j in scale_scope(lines, a, b, idx):
        if (j < a or j > b) and not is_row(lines[j]) and len(lines[j]) <= 160 and amount_like(lines[j], dates=False) == 0:
            out |= percent_units(lines[j], statement=True)
    return out


# ------------------------------------------------------------------ parse_amount (the number in a value span)


def _strip_footnotes(s: str) -> tuple:
    """(text, problem): footnote marks out of a value span."""
    out, i = [], 0
    while i < len(s):
        if s[i] == "^":
            i += 1
            while i < len(s) and not s[i].isspace():
                i += 1
            continue
        out.append(s[i])
        i += 1
    t = "".join(out)
    for f in FOOTNOTE_SYMBOLS:
        t = t.replace(f, " ")
    t = " ".join(t.split())
    while True:
        u = t.rstrip(" .,;:")
        if len(u) >= 3 and u.endswith(")") and u[-3] == "(" and u[-2].isalpha() and u[-2].islower() and (len(u) == 3 or not u[-4].isalpha()):
            t = u[:-3].strip()
            continue
        break
    u = t.rstrip(" .,;:")
    if u.endswith(")"):
        k = u.rfind("(")
        inner = u[k + 1:-1]
        before = u[:k].rstrip()
        if k > 0 and inner.isdigit() and len(inner) <= 2 and before and (before[-1] in DIGITS or before[-1].isalpha() or before[-1] in "€$£¥%"):
            return t, "A_FOOTNOTE_AMBIGUOUS"
    return t, ""


def _group_ok(groups: list) -> bool:
    if not groups or not 1 <= len(groups[0]) <= 3 or (len(groups) > 1 and groups[0] == "0"):
        return False
    return all(len(g) == 3 for g in groups[1:])


def parse_core(core: str, decimal: str) -> tuple:
    """(reason, mantissa, frac): an exact decimal from a digit run such as '1.234,56'."""
    seps = [c for c in core if c not in DIGITS]
    kinds = []
    for c in seps:
        if c not in kinds:
            kinds.append(c)
    if not seps:
        return "", int(core), 0
    if decimal in (".", ","):
        if decimal in core:
            whole, frac = core.rsplit(decimal, 1)
            if any(c not in DIGITS for c in frac):
                return "A_BAD_GROUPING", 0, 0
        else:
            whole, frac = core, ""
        gs = [c for c in whole if c not in DIGITS]
        if gs:
            if len(set(gs)) > 1 or gs[0] == decimal:
                return "A_BAD_GROUPING", 0, 0
            if not _group_ok(whole.split(gs[0])):
                return "A_BAD_GROUPING", 0, 0
        digits = "".join(c for c in whole if c in DIGITS)
        return "", int(digits + frac), len(frac)
    # auto
    if len(kinds) > 2:
        return "A_BAD_GROUPING", 0, 0
    if len(kinds) == 2:
        dec = seps[-1]
        if dec not in (".", ",") or core.count(dec) != 1:
            return "A_BAD_GROUPING", 0, 0
        whole, frac = core.rsplit(dec, 1)
        grp = kinds[0] if kinds[0] != dec else kinds[1]
        if not _group_ok(whole.split(grp)):
            return "A_BAD_GROUPING", 0, 0
        return "", int(whole.replace(grp, "") + frac), len(frac)
    sep = kinds[0]
    if sep in (" ", "'", "’") or core.count(sep) > 1:
        if not _group_ok(core.split(sep)):
            return "A_BAD_GROUPING", 0, 0
        return "", int(core.replace(sep, "")), 0
    whole, frac = core.split(sep)
    if len(frac) == 3 and 1 <= len(whole) <= 3 and whole[0] != "0":
        return "A_SEPARATOR_AMBIGUOUS", 0, 0
    return "", int(whole + frac), len(frac)


def infer_votes(line: str) -> dict:
    """What one line's unambiguous numbers say about the decimal mark. '1,234.5', '12.5', '1,234,567'
    vote '.'; '1.234,5', '12,5', '1.234.567' vote ','. Ambiguous numbers ('1,234') do not vote."""
    votes = {".": 0, ",": 0}
    for kind, t, _a, _b in tokens(line):
        if kind != "NUM":
            continue
        seps = [c for c in t if c in (".", ",")]
        if not seps or any(c in t for c in (" ", "'", "\u2019")):
            continue
        if "." in seps and "," in seps:
            dec = seps[-1]
            grp = "," if dec == "." else "."
            if t.count(dec) == 1 and _group_ok(t.rsplit(dec, 1)[0].split(grp)):
                votes[dec] += 1
            continue
        sep = seps[0]
        other = "," if sep == "." else "."
        if t.count(sep) > 1:
            if _group_ok(t.split(sep)):
                votes[other] += 1
            continue
        whole, frac = t.split(sep)
        if len(frac) != 3 or not 1 <= len(whole) <= 3 or whole[0] == "0":
            votes[sep] += 1
    return votes


def parse_words(words: list):
    """English number words to an integer, or None. 'twelve million four hundred and fifty thousand'."""
    ws = []
    for w in words:
        for part in w.split("-"):
            if part:
                ws.append(part)
    if not ws:
        return None
    total, current, last_big, seen = 0, 0, 99, False
    prev = ""
    for w in ws:
        if w in ("a", "one") and not seen and w == "a":
            current, seen, prev = 1, True, "unit"
            continue
        if w in UNITS:
            v = UNITS[w]
            if prev == "unit" and not (current % 100 >= 20 and current % 10 == 0 and v < 10):
                return None
            current += v
            seen, prev = True, "unit"
        elif w == "hundred":
            if current == 0 or current >= 100 or prev != "unit":
                return None
            current *= 100
            prev = "hundred"
        elif w in BIG:
            if current == 0 or BIG[w] >= last_big:
                return None
            total += current * 10 ** BIG[w]
            current, last_big, prev = 0, BIG[w], "big"
        elif w == "and":
            if prev not in ("hundred", "big"):
                return None
            prev = "and"
        else:
            return None
    if prev == "and" or not seen:
        return None
    return total + current


def parse_value(span: str, decimal: str = "auto") -> dict:
    """parse_amount's first half: the number written in a value span, with its own sign, scale suffix,
    currency marks and percent marks. Never a float: mantissa and frac give mantissa / 10**frac."""
    r = {"reason": "", "neg": False, "mantissa": 0, "frac": 0, "scale": None, "currencies": [], "percent": "", "words": False}
    s = norm_span(span)
    if not s:
        r["reason"] = "A_NO_DIGITS"
        return r
    if "�" in s:
        r["reason"] = "A_UNPARSEABLE"
        return r
    if CSS_SIGN in s:
        r["reason"] = "A_CSS_SIGN"
        return r
    for ch in s:
        if ch.isdigit() and ch not in DIGITS:
            r["reason"] = "A_LOOKALIKE_DIGITS"
            return r
    s, prob = _strip_footnotes(s)
    if prob:
        r["reason"] = prob
        return r
    if lower(s.strip(" .")) in NIL_WORDS or s.strip() in EMDASH:
        r["reason"] = "A_NIL"
        return r
    if not any(ch in DIGITS for ch in s):
        s = "".join(" " if (ch == "-" and 0 < k < len(s) - 1 and s[k - 1].isalpha() and s[k + 1].isalpha()) else ch
                    for k, ch in enumerate(s))
    toks = tokens(s)
    nums = [t for t in toks if t[0] == "NUM"]
    words_only = not nums
    if len(nums) > 1:
        r["reason"] = "A_UNPARSEABLE"
        return r
    core_i = next((i for i, t in enumerate(toks) if t[0] == "NUM"), -1)
    neg_marks, plus, open_p, close_p = 0, 0, 0, 0
    num_words = []
    scales = []
    i = 0
    while i < len(toks):
        kind, t, a, b = toks[i]
        lt = lower(t)
        if i == core_i:
            i += 1
            continue
        before = core_i < 0 or i < core_i
        if kind == "SYM":
            if t in MINUS:
                if before or (i == core_i + 1 and a == toks[core_i][3]):
                    neg_marks += 1
                else:
                    r["reason"] = "A_BAD_SIGN"
                    return r
            elif t in EMDASH:
                r["reason"] = "A_BAD_SIGN"
                return r
            elif t == "+":
                if not before:
                    r["reason"] = "A_BAD_SIGN"
                    return r
                plus += 1
            elif t == "(":
                if not before:
                    r["reason"] = "A_UNPARSEABLE"
                    return r
                open_p += 1
            elif t == ")":
                if before:
                    r["reason"] = "A_UNPARSEABLE"
                    return r
                close_p += 1
            elif t in ("€", "$", "£", "¥", "₹", "₩"):
                r["currencies"].append(CURRENCY_TOKENS[t])
            elif t == "%":
                r["percent"] = _unit(r["percent"], "pct")
            elif t in ("~", "≈", "±", "<", ">", "≤", "≥"):
                r["reason"] = "A_APPROXIMATE"
                return r
            elif t in (".", ",", ";", ":") and i == len(toks) - 1:
                pass
            elif t in ("'", "’") and i + 1 < len(toks) and toks[i + 1][1] == "000":
                pass
            else:
                r["reason"] = "A_UNPARSEABLE"
                return r
            i += 1
            continue
        # words
        if lt in APPROX_WORDS:
            r["reason"] = "A_APPROXIMATE"
            return r
        if lt in CURRENCY_ADJ and i + 1 < len(toks) and lower(toks[i + 1][1]) in CURRENCY_NOUNS:
            r["currencies"].append(CURRENCY_ADJ[lt])
            i += 2
            continue
        if lt in ("pound", "pounds") and i + 1 < len(toks) and lower(toks[i + 1][1]) == "sterling":
            r["currencies"].append(("GBP",))
            i += 2
            continue
        if lt == "per" and i + 1 < len(toks) and lower(toks[i + 1][1]) == "cent":
            r["percent"] = _unit(r["percent"], "pct")
            i += 2
            continue
        if lt == "basis" and i + 1 < len(toks) and lower(toks[i + 1][1]) in ("point", "points"):
            r["percent"] = _unit(r["percent"], "bp")
            i += 2
            continue
        if lt in PERCENT_WORDS:
            r["percent"] = _unit(r["percent"], PERCENT_WORDS[lt])
        elif lt in SCALE_COMPOUND:
            scales.append(SCALE_COMPOUND[lt][0])
            r["currencies"].append((SCALE_COMPOUND[lt][1],))
        elif words_only and (lt in UNITS or lt in BIG or lt in ("hundred", "and", "a") or all(p in UNITS for p in lt.split("-") if p)):
            num_words.append(lt)
        elif lt in ("billions", "trillions") and core_i >= 0 and not before:
            r["reason"] = "A_SCALE_AMBIGUOUS"  # after a number: French and Spanish long scale (10^12, 10^18)
            return r
        elif lt in SCALE_WORDS:
            scales.append(SCALE_WORDS[lt])
        elif lt in SCALE_LETTERS and core_i >= 0 and not before:
            scales.append(SCALE_LETTERS[lt])
        elif lt in SCALE_LETTERS and core_i >= 0 and before and i + 1 < len(toks) and (_is_currency_tok(toks[i - 1]) if i > 0 else False):
            scales.append(SCALE_LETTERS[lt])
        elif lt == "r" and core_i >= 0 and before:
            r["currencies"].append(("ZAR",))
        elif lt in CURRENCY_TOKENS:
            r["currencies"].append(CURRENCY_TOKENS[lt])
        else:
            r["reason"] = "A_UNPARSEABLE"
            return r
        i += 1
    if neg_marks + (1 if open_p else 0) > 1 or (neg_marks and plus) or plus > 1 or open_p != close_p or open_p > 1:
        r["reason"] = "A_BAD_SIGN"
        return r
    r["neg"] = bool(neg_marks or open_p)
    if len(scales) > 1:
        r["reason"] = "A_SCALE_CONFLICT"
        return r
    r["scale"] = scales[0] if scales else None
    if words_only:
        if not num_words:
            r["reason"] = "A_NO_DIGITS"
            return r
        v = parse_words(num_words)
        if v is None:
            r["reason"] = "A_WORDS"
            return r
        r["mantissa"], r["frac"], r["words"] = v, 0, True
        return r
    reason, mant, frac = parse_core(toks[core_i][1], decimal)
    if reason:
        r["reason"] = reason
        return r
    r["mantissa"], r["frac"] = mant, frac
    return r


def to_minor(mantissa: int, frac: int, power: int) -> tuple:
    """(reason, value): mantissa / 10**frac * 10**power as an exact integer, or A_PRECISION."""
    e = power - frac
    if e >= 0:
        v = mantissa * 10 ** e
    else:
        d = 10 ** (-e)
        if mantissa % d:
            return "A_PRECISION", 0
        v = mantissa // d
    if v > MAX_MINOR:
        return "A_TOO_LARGE", 0
    return "", v


def resolve_currency(sets: list, fixed: str, specific=None) -> tuple:
    """(reason, code) from every currency statement (rules C1-C5). When the requester's code is what
    breaks a tie ('$' and USD), any other code of that tie named on the page makes it ambiguous."""
    if not sets:
        return ("", fixed) if fixed else ("A_NO_CURRENCY", "")
    cand = None
    for s in sets:
        cand = set(s) if cand is None else cand & set(s)
    if not cand:
        return "A_CURRENCY_CONFLICT", ""
    if fixed:
        if fixed not in cand:
            return "A_CURRENCY_MISMATCH", ""
        if len(cand) > 1 and specific and (set(specific) & cand) - {fixed}:
            return "A_CURRENCY_AMBIGUOUS", ""
        return "", fixed
    if len(cand) > 1:
        return "A_CURRENCY_AMBIGUOUS", ""
    code = sorted(cand)[0]
    return ("", code) if code in MINOR else ("A_CURRENCY_AMBIGUOUS", "")


def parse_amount(text: str, options=None) -> dict:
    """Reusable: parse one written amount on its own, e.g. '(1.234,5) TEUR' or '€12.5m'.
    options: kind (AMOUNT/PERCENT), decimal (auto/./,), currency (ISO or ''), scale ('auto' or a power of ten)."""
    o = options if isinstance(options, dict) else {}
    kind = o.get("kind", "AMOUNT")
    decimal = o.get("decimal", "auto")
    fixed = o.get("currency", "") or ""
    scale_opt = o.get("scale", "auto")
    p = parse_value(text, decimal)
    if p["reason"]:
        return result_abstain(p["reason"])
    return finish(p, kind, fixed, scale_opt, [], [], "")


def result_ok(kind: str, minor: int, currency: str, exponent: int) -> dict:
    return {"status": "OK", "kind": kind, "minor_units": minor, "currency": currency, "exponent": exponent, "reason": "", "reason_class": ""}


def result_abstain(code: str) -> dict:
    status = "UNREADABLE" if code.startswith("U_") else "ABSTAIN"
    return {"status": status, "kind": "", "minor_units": 0, "currency": "", "exponent": 0, "reason": code, "reason_class": reason_class(code)}


def finish(p: dict, kind: str, fixed: str, scale_opt, governing: list, extra_currency: list, model_scale: str,
           percent_ctx=False, exception: bool = False, specific=None, percent_around=None) -> dict:
    """Kind, scale, currency and range for a parsed value (rules K, S1-S7, C1-C5, R). Code applies the
    governing scale statement; the model's scale span can only reveal a conflict. percent_ctx is the set of
    percent units ("pct", "bp") the figure's own context states (row label and its own heading cells; for an AMOUNT
    also farther headings, the corner and the model's scale span); a bare True counts as "pct". The value's own
    mark and that context must name one unit, or the reading abstains. percent_around (corner, section row,
    caption, notes, the model's span) can only reveal a conflict."""
    if percent_ctx is True:
        percent_ctx = {"pct"}
    units = set(percent_ctx or ())
    if p["percent"]:
        units.add(p["percent"])
    if kind == "PERCENT":
        if not units:
            return result_abstain("A_KIND")
        if len(units) > 1 or "?" in units:
            return result_abstain("A_UNIT_CONFLICT")
        if percent_around and set(percent_around) - units:
            return result_abstain("A_UNIT_CONFLICT")
        if p["currencies"] or p["scale"] is not None:
            return result_abstain("A_KIND")
        power = 2 if "bp" in units else 4
        reason, v = to_minor(p["mantissa"], p["frac"], power)
        if reason:
            return result_abstain(reason)
        return result_ok("PERCENT", -v if p["neg"] else v, "", 4)
    if units:
        return result_abstain("A_KIND")
    model_scales = scale_declarations(model_scale) if model_scale else []
    if model_scale and not model_scales:
        model_scales = [x for x in [SCALE_WORDS.get(lower(t[1])) for t in tokens(model_scale)] if x is not None]
    if model_scale and (not model_scales or len(set(model_scales)) > 1):
        return result_abstain("A_SCALE_CONFLICT")
    if scale_opt != "auto":
        scale = int(scale_opt)
        if p["scale"] is not None and p["scale"] != scale:
            return result_abstain("A_SCALE_CONFLICT")
    elif p["scale"] is not None:
        scale = p["scale"]
        if model_scale and model_scales[0] != scale:
            return result_abstain("A_SCALE_CONFLICT")
    else:
        gov = sorted(set(governing))
        if len(gov) > 1:
            return result_abstain("A_SCALE_CONFLICT")
        if gov and exception:
            return result_abstain("A_SCALE_EXCEPTION")
        if model_scale and (not gov or gov[0] != model_scales[0]):
            return result_abstain("A_SCALE_CONFLICT")
        scale = gov[0] if gov else 0
    reason, code = resolve_currency(list(p["currencies"]) + list(extra_currency), fixed, specific)
    if reason:
        return result_abstain(reason)
    if code not in MINOR:
        return result_abstain("A_CURRENCY_AMBIGUOUS")  # a code outside the minor-unit table is not supported
    exp = MINOR[code]
    reason, v = to_minor(p["mantissa"], p["frac"], scale + exp)
    if reason:
        return result_abstain(reason)
    return result_ok("AMOUNT", -v if p["neg"] else v, code, exp)


# ------------------------------------------------------------------ the request spec


def spec_defaults(spec: dict) -> dict:
    out = {"entity": "", "metric": "", "aliases": [], "period": "", "section": "", "must_include": [], "must_exclude": [],
           "kind": "AMOUNT", "decimal": "auto", "currency": "", "scale": "auto", "max_age_minutes": 0, "notes": "", "fetch": "get"}
    out.update(spec)
    return out


# ------------------------------------------------------------------ verify: spans against the page, the field, then parse


def _table_block(lines: list, q: int) -> tuple:
    a = q
    while a - 1 >= 0 and is_row(lines[a - 1]):
        a -= 1
    b = q
    while b + 1 < len(lines) and is_row(lines[b + 1]):
        b += 1
    return a, b


def _label_matches(label_cell: str, names: list, kind: str = "AMOUNT") -> str:
    """The name the row label equals (footnote marks, a trailing colon and a trailing
    currency/scale bracket ignored, and for a PERCENT request a percent-unit bracket), or ''."""
    lab = strip_marks(label_cell)
    variants = [lab]
    if lab.endswith(")") and "(" in lab:
        k = lab.rfind("(")
        inner = lab[k + 1:-1]
        toks = [t for t in tokens(inner) if not (t[0] == "SYM" and t[1] in ("'", "’", ",", "."))]
        if toks and all(lower(t[1]) in ("in", "of") or _is_currency_tok(t) or lower(t[1]) in SCALE_WORDS or lower(t[1]) in SCALE_LETTERS
                        or lower(t[1]) in SCALE_COMPOUND or t[1] == "000" or t[1] == "%"
                        or (kind == "PERCENT" and (lower(t[1]) in PERCENT_WORDS or lower(t[1]) in ("percent", "per", "cent", "basis", "point", "points"))) for t in toks):
            variants.append(lab[:k].strip())
    for nm in names:
        n = strip_marks(nm)
        if n and n in variants:
            return n
    return ""


def own_value(cell: str) -> bool:
    """A value cell that holds one figure with, at most, its own unit or scale ("35 bps", "1.25%", "(12.5)", "€ 4.2m"):
    whatever unit it shows is that figure's, not a heading for the rows below."""
    toks = tokens(cell)
    nums = [t for t in toks if t[0] == "NUM" and not _is_year(t)]
    words = [lower(t[1]) for t in toks if t[0] == "WORD"]
    unit_words = ("bp", "bps", "bp.", "basis", "point", "points", "percent", "pct", "pct.", "per", "cent")
    return (len(nums) == 1 and len(nums) == len(num_tokens(cell)) and all(w in unit_words or w in SCALE_WORDS or w in SCALE_LETTERS for w in words)
            and parse_value(nums[0][1])["reason"] not in ("A_BAD_GROUPING", "A_UNPARSEABLE"))  # "31.12.2026" is a date


def checked_rows(lines: list, a: int, b: int, q: int, idx: int, own: list) -> list:
    """(text, statement) pairs to check against a table figure, beyond its own row and its own heading rows: every
    row above it that reads as a heading (a heading row; a row of dashes; a title row above the first data row; a
    row the parser takes for data because a date, a year or a period label sits in the figure's column, steward
    case 16 Dec 2026), and note rows below the last data row. Rows above the figure's own headings belong to
    another part of the table when those headings state a unit, scale or currency of their own. Another figure's
    value cell ("35 bps", "1.25%") speaks for that figure only: of an odd value cell only a unit stated as such
    ("(in bps)") is read. These texts can never set a unit, scale or currency; they can only disagree."""
    marked = any(percent_units(t) - {"?"} or scale_declarations(t) or currency_sets(t)
                 for j in own for t in (cells(lines[j])[0], cell_at(cells(lines[j]), idx)))
    lo = min(own) + 1 if own and marked else a
    datas = [j for j in range(a, b + 1) if data_row(lines[j])]
    first, last = (datas[0], datas[-1]) if datas else (b + 1, a - 1)
    sections = [j for j in range(a, q) if row_kind(lines[j]) == "section"]
    before = [j for j in sections if j < first]
    out = []
    for j in range(lo, q):
        if j in own:
            continue
        cj = cells(lines[j])
        c = cell_at(cj, idx)
        kind = row_kind(lines[j])
        if kind == "section":
            # a title row over the whole table: above the first data row, and either the table has no later
            # section row before the figure, or it heads a run of section rows ("Credit spreads (bps)" > "Senior")
            if j < first and (all(k < first for k in sections) or (len(before) > 1 and j == before[0])):
                out.append((cj[0], False))
            continue
        if kind == "dashes":
            out.append((c, False))  # its label names another figure ("Cost of risk (bp) | – | –")
        elif kind == "heading" or heading_like(c):
            out += [(c, False), (cj[0], False)]
        elif not own_value(c):
            out.append((c, True))
    for j in range(max(q, last) + 1, b + 1):
        cj = cells(lines[j])
        if not any(x.strip() for x in cj[1:]):
            out.append((cj[0], True))  # a note row under the table ("All spreads in basis points.")
    return out


def headings_over(lines: list, a: int) -> list:
    """The heading lines over a figure's block: every heading between it and the table or text block before it
    ("Income statement (in € millions)" over "Continuing operations"), or else the nearest heading above."""
    out = []
    for j in range(a - 1, -1, -1):
        if is_row(lines[j]):
            break
        if lines[j].startswith("# "):
            out.append(lines[j])
    if not out:
        for j in range(a - 1, -1, -1):
            if lines[j].startswith("# "):
                out.append(lines[j])
                break
    return out


def data_row(line: str) -> bool:
    """A table row that holds an amount (beyond its label cell): its label speaks for that row only."""
    return is_row(line) and any(amount_like(c, words=False) > 0 for c in cells(line)[1:])


def qualified(text: str, allowed: list) -> bool:
    """True if text names a forecast, a part-period or an adjusted measure that the request did not ask for."""
    t = lower(text)
    return any(find_bounded(t, w) >= 0 and not any(find_bounded(lower(norm_span(a)), w) >= 0 for a in allowed) for w in COLUMN_QUALIFIERS)


def norm_pipes(s: str) -> str:
    """Cell boundaries written with any spacing ('a|b', 'a | b') compare equal."""
    if "|" not in s:
        return s
    return " ".join(" | ".join(p.strip() for p in s.split("|")).split())


def scope(lines: list, section: str):
    """Line indices the request covers: the whole page, or the lines under every heading that names
    the section, up to the next heading. None if no heading names it."""
    if not section:
        return list(range(len(lines)))
    sec = lower(norm_span(section))
    out, inside = [], False
    for j, ln in enumerate(lines):
        if ln.startswith("# "):
            inside = find_bounded(lower(ln), sec) >= 0
            continue
        if inside:
            out.append(j)
    return out if out else None


def num_tokens(s: str) -> list:
    """NUM tokens that are numbers on their own: not a footnote mark ('^1')."""
    toks = tokens(s)
    return [t for i, t in enumerate(toks) if t[0] == "NUM" and not (i > 0 and toks[i - 1][1] == "^" and toks[i - 1][3] == t[2])]


def date_token_indexes(toks: list) -> set:
    """Indexes of NUM tokens that form a numeric date written without spaces: "31/12/2026", "12/31/26",
    "2026-12-31", "31.12.2026"."""
    out = set()
    for i, (kind, t, a, b) in enumerate(toks):
        if kind == "NUM" and t.count(".") == 2:
            d, m, y = t.split(".")
            if _date_part(d, False) and _date_part(m, False) and _date_part(y, True):
                out.add(i)
        if i + 4 >= len(toks) or kind != "NUM":
            continue
        x, s1, y_, s2, z = toks[i:i + 5]
        if not (s1[0] == "SYM" and s1[1] in ("/", "-") and s2[1] == s1[1] and x[3] == s1[2] and s1[3] == y_[2]
                and y_[3] == s2[2] and s2[3] == z[2] and y_[0] == "NUM" and z[0] == "NUM"):
            continue
        if i > 0 and toks[i - 1][3] == a and toks[i - 1][1] in ("/", "-", ".") or i + 5 < len(toks) and toks[i + 5][2] == z[3] and toks[i + 5][1] in ("/", "-"):
            continue  # part of a longer run of numbers: not a plain date
        p0, p1, p2 = x[1], y_[1], z[1]
        if (_date_part(p0, False) and _date_part(p1, False) and _date_part(p2, True)) or \
                (len(p0) == 4 and _date_part(p0, True) and _date_part(p1, False) and _date_part(p2, False)):
            out |= {i, i + 2, i + 4}
    return out


def _date_part(t: str, year: bool) -> bool:
    if not t.isdigit():
        return False
    if year:
        return len(t) == 4 and 1900 <= int(t) <= 2099 or len(t) == 2
    return len(t) <= 2 and 1 <= int(t) <= 31


def heading_like(cell: str) -> bool:
    """A cell that reads as a column heading although it holds digits: a date ("31/12/2026", "31-Dec-2026"), a
    year, or a period label ("9M 2026", "1H26", "Q4/26", "FY 26")."""
    toks = tokens(cell)
    if date_token_indexes(toks):
        return True
    for i, (kind, t, a, b) in enumerate(toks):
        lt = lower(t)
        if kind == "NUM" and _is_year(toks[i]):
            return True
        if kind == "WORD" and (lt[:3] in MONTH3 and len(lt) in (3, 4) or lt[:3] in MONTH3 and lt in MONTHS_FULL):
            return True
        if kind == "WORD" and lt in ("fy", "h1", "h2", "q1", "q2", "q3", "q4", "ytd", "ltm", "ttm"):
            return True
        if kind == "WORD" and lt in ("q", "h", "fy") and i + 1 < len(toks) and toks[i + 1][0] == "NUM" and toks[i + 1][2] == b:
            return True
        if kind == "NUM" and i + 1 < len(toks) and toks[i + 1][0] == "WORD" and toks[i + 1][2] == b and len(t) <= 2 \
                and lower(toks[i + 1][1]) in ("h", "q", "m", "h26", "q26") or (kind == "WORD" and len(lt) >= 3 and lt[0] in "hq" and lt[1:].isdigit()):
            return True
    return False


def amount_like(s: str, words: bool = True, dates: bool = True) -> int:
    """How many amount-like numbers s holds: years (1900-2099), quarter and half-year labels ('Q4', 'FY2026'),
    days of a month, ordinals, footnote marks and thousands markers ("£000", "€'000", "000s", "(000)") do not
    count; with dates=False numeric dates ("31/12/2026") do not count either."""
    toks = tokens(s)
    dated = set() if dates else date_token_indexes(toks)
    n = 0
    for i, (kind, t, a, b) in enumerate(toks):
        if kind != "NUM" or i in dated:
            continue
        prev = toks[i - 1] if i > 0 else None
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        if t == "000" and ((prev is not None and prev[3] == a and (prev[1] == "'" or prev[1] == "’" or _is_currency_tok(prev)))
                           or (nxt is not None and nxt[2] == b and lower(nxt[1]) == "s")
                           or (prev is not None and nxt is not None and prev[1] == "(" and nxt[1] == ")")):
            continue  # "£000", "€'000", "000s", "(000)": a thousands marker, not an amount
        if prev is not None and prev[1] == "^" and prev[3] == a:
            continue
        if t.isdigit() and len(t) == 4 and 1900 <= int(t) <= 2099:
            continue
        if prev is not None and prev[0] == "WORD" and prev[3] == a:
            continue
        if nxt is not None and nxt[0] == "WORD" and nxt[2] == b and lower(nxt[1]) in ("st", "nd", "rd", "th"):
            continue
        if t.isdigit() and len(t) <= 2 and ((nxt is not None and lower(nxt[1])[:3] in MONTH3) or (prev is not None and lower(prev[1])[:3] in MONTH3)):
            continue
        n += 1
    if words:
        n += sum(1 for t in toks if t[0] == "WORD" and (lower(t[1]) in BIG or (lower(t[1]) in UNITS and lower(t[1]) not in ("one", "zero"))))
    return n


def widen(line: str, pos: int, end: int) -> tuple:
    """(start, end, problem): the model's value, widened by code to the whole figure written at that
    place: the digit run, and next to it a sign, wrapping brackets, a currency, a scale word or suffix,
    a percent or basis-point marker. The span must cover exactly one number."""
    toks = tokens(line)
    inside = [i for i, t in enumerate(toks) if t[0] == "NUM" and t[2] < end and t[3] > pos and not (i > 0 and toks[i - 1][1] == "^" and toks[i - 1][3] == t[2])]
    words_only = not inside
    if words_only:
        inside = [i for i, t in enumerate(toks) if t[0] == "WORD" and t[2] < end and t[3] > pos]
        if not inside:
            return pos, end, "A_VALUE_NOT_IN_QUOTE"
        lo, hi = inside[0], inside[-1]

        def numberish(i):
            t = toks[i]
            lt = lower(t[1])
            return (t[0] == "WORD" and (lt in UNITS or lt in BIG or lt in ("hundred", "and") or lt in CURRENCY_TOKENS or lt in CURRENCY_ADJ)) or \
                (t[0] == "SYM" and t[1] == "-" and 0 < i < len(toks) - 1 and toks[i - 1][3] == t[2] and toks[i + 1][2] == t[3])

        while lo > 0 and numberish(lo - 1) and lower(toks[lo - 1][1]) != "and":
            lo -= 1
        while hi + 1 < len(toks) and numberish(hi + 1):
            hi += 1
        while hi > lo and lower(toks[hi][1]) == "and":
            hi -= 1
        a, b = toks[lo][2], toks[hi][3]
        return a, b, _edge_problem(line, a, b) or _neighbours(line, a, b)
    if len(inside) != 1:
        return pos, end, "A_UNPARSEABLE"
    lo = hi = inside[0]

    def joins(i, j):
        return toks[j][2] - toks[i][3] <= 1

    for _k in range(3):
        if lo == 0 or not joins(lo - 1, lo):
            break
        kind, t, _a, _b = toks[lo - 1]
        lt = lower(t)
        if kind == "SYM" and t in MINUS and _a > 0 and _wordish(line[_a - 1]):
            return pos, end, "A_UNPARSEABLE"  # a hyphen ("mid-5 million", "Q4-5"), not a minus sign
        if kind == "SYM" and (t in MINUS or t in EMDASH) and toks[lo][2] > _b:
            return pos, end, "A_BAD_SIGN"  # a dash with a space after it ("Revenue – EUR 5 million", "2000 – 2500"): never a sign
        if (kind == "SYM" and (t in MINUS or t in EMDASH or t in ("+", "(") or t in ("€", "$", "£", "¥", "₹", "₩") or t in APPROX_SYMS)) or \
           (kind == "WORD" and (lt in CURRENCY_TOKENS or lt in SCALE_COMPOUND or lt in APPROX_WORDS or lt == "r" or
                                (lt in SCALE_LETTERS and lo >= 2 and _is_currency_tok(toks[lo - 2])))):
            lo -= 1
        else:
            break
    for _k in range(3):
        if hi + 1 >= len(toks) or not joins(hi, hi + 1):
            break
        kind, t, _a, _b = toks[hi + 1]
        lt = lower(t)
        if hi > inside[0] and toks[hi][0] == "SYM" and toks[hi][1] in MINUS and not (kind == "SYM" and t in (")", "^")) and \
                not (_is_currency_tok(toks[hi + 1]) and (hi + 2 >= len(toks) or toks[hi + 2][2] - toks[hi + 1][3] > 1
                                                         or toks[hi + 2][0] != "WORD" or lower(toks[hi + 2][1]) not in SCALE_WORDS)):
            return pos, end, "A_BAD_SIGN"  # a trailing minus ends the figure: "5- million" is not read ("5- EUR" is)
        if kind == "SYM" and t == "^":
            hi += 2 if hi + 2 < len(toks) and toks[hi + 2][2] == toks[hi + 1][3] else 1
            if hi + 1 < len(toks) and toks[hi + 1][2] == toks[hi][3] and toks[hi + 1][0] == "WORD":
                return pos, end, "A_SCALE_AMBIGUOUS"  # "5 ¹m": a footnote mark glued to a scale letter (independent check, 17 Dec)
            continue
        if kind == "SYM" and t in MINUS and _b < len(line) and _wordish(line[_b]):
            return pos, end, "A_UNPARSEABLE"  # a hyphen ("5-million", "5-year"), not a trailing minus
        if (kind == "SYM" and (t in MINUS or t in ("%", ")") or t in ("€", "$", "£", "¥", "₹", "₩"))) or \
           (kind == "WORD" and (lt in CURRENCY_TOKENS or lt in SCALE_COMPOUND or lt in SCALE_WORDS or lt in PERCENT_WORDS or lt in CURRENCY_ADJ
                                or (lt in SCALE_LETTERS and toks[hi + 1][2] == toks[hi][3]) or lt in ("per", "basis"))):
            hi += 1
            if lt in ("per", "basis") and hi + 1 < len(toks) and lower(toks[hi + 1][1]) in ("cent", "point", "points"):
                hi += 1
        else:
            break
    a, b = toks[lo][2], toks[hi][3]
    seg = line[a:b]
    if seg.count("(") != seg.count(")"):  # a bracket that does not wrap the number is the sentence's, not the figure's
        if line[a] == "(":
            a += 1
        if line[b - 1] == ")":
            b -= 1
    if hi + 1 < len(toks) and toks[hi + 1][0] == "WORD" and lower(toks[hi + 1][1]) in SCALE_LETTERS and toks[hi + 1][2] - b <= 1:
        return a, b, "A_SCALE_AMBIGUOUS"  # "EUR 5 m": a scale letter that the figure does not take; never read as 5
    return a, b, _edge_problem(line, a, b) or _neighbours(line, a, b)


APPROX_SYMS = ("~", "≈", "±", "<", ">", "≤", "≥")
# Marks of approximation or of a bound that may stand next to a figure (only used to name the reason for abstaining).
APPROX_MARKS = APPROX_SYMS + ("∼", "≃", "≅", "〜", "～", "⩾", "⩽", "≦", "≧", "≲", "≳", "≪", "≫", "∓", "⪅", "⪆", "≺", "≻")
# Characters that, written right against the widened figure, mean the figure goes on or is qualified (portal
# steward, 17 December 2026: ".5 EUR" was widened to "5 EUR"). Kept to name the reason; since the independent check
# of 17 December the test is an allowlist: anything not listed as allowed makes the reading abstain.
EDGE_CHARS = (".", ",", "'", "’", "·", "/", "⁄", "×", "_", "+", "^", "#", "%", "\ufffd") + APPROX_SYMS + MINUS + EMDASH
CLOSERS = (")", "]", "}", '"', "”", "»", "’", "'")
OPENERS = ("(", "[", "{", '"', "“", "„", "«", "‹", "‘")
QUOTES = ("'", "’")
# What may stand before the figure with a space between (besides a word), and after it.
LEFT_SPACED_OK = (":", ",", ";", ".", "!", "?", ")", "]", "}", "»", "”") + OPENERS + QUOTES
RIGHT_SPACED_OK = (".", ",", ";", ":", "!", "?", ")", "]", "}", "»", "”", "(", "[", '"', "“", "«", "‘") + QUOTES + MINUS + EMDASH
# A word right before the figure that makes it a part or a multiple ("point five million", "a third of a million").
FRACTION_WORDS = ("point", "dot", "decimal", "half", "halves", "third", "thirds", "fourth", "fourths", "fifth", "fifths", "sixth",
                  "sixths", "seventh", "sevenths", "eighth", "eighths", "ninth", "ninths", "tenth", "tenths", "hundredth",
                  "hundredths", "thousandth", "thousandths", "fraction", "twice", "double", "triple", "treble", "times")
# A word right after the figure that would change its size but that the figure did not take.
MAGNITUDE_WORDS = tuple(SCALE_WORDS) + tuple(SCALE_LETTERS) + tuple(BIG) + (
    "t", "g", "mm", "mmm", "md", "mds", "mil", "mils", "bil", "bils", "tril", "trn", "trl", "cr", "crs", "lac", "lacs", "lakh",
    "lakhs", "crore", "crores", "grand", "hundred", "hundreds", "dozen", "dozens", "score", "gross", "x")
MAGNITUDE_PREFIXES = ("million", "milliard", "billion", "trillion", "mill", "milj", "mili", "milh", "bilh", "bilj", "lakh", "crore",
                      "tausend", "hundert", "cent", "mille")
# Currency names right after the figure that the parser does not know: it would otherwise take the requested currency.
OTHER_CURRENCY_WORDS = ("lira", "liras", "lire", "ruble", "rubles", "rouble", "roubles", "rubel", "zloty", "zlotys", "zł", "złoty",
                        "złotych", "peso", "pesos", "real", "reais", "dinar", "dinars", "dirham", "dirhams", "riyal", "riyals", "rial",
                        "rials", "shekel", "shekels", "naira", "baht", "ringgit", "rupiah", "forint", "forints", "koruna", "korun",
                        "lei", "leu", "lev", "leva", "hryvnia", "hryvnias", "tenge", "kwacha", "cedi", "cedis", "shilling",
                        "shillings", "taka", "dong", "kip", "kyat", "manat", "som", "lari", "dram", "denar", "kuna", "renminbi",
                        "bitcoin", "bitcoins", "btc", "eth", "ether", "usdt", "usdc", "tokens", "points", "credits")


def _wordish(ch: str) -> bool:
    return ch.isalnum() or ch.isnumeric()


def _odd_char(c: str) -> str:
    """The reason for abstaining when c, not on an allowlist, stands next to a figure."""
    if c in APPROX_MARKS:
        return "A_APPROXIMATE"
    if unicodedata.category(c) == "Sc":
        return "A_CURRENCY_AMBIGUOUS"  # a currency sign the parser does not know: never fall back to the requested currency
    if c in MINUS or c in EMDASH:
        return "A_BAD_SIGN"
    return "A_UNPARSEABLE"


def _edge_problem(line: str, a: int, b: int) -> str:
    """'' when the widened figure line[a:b] stands on its own; otherwise the reason to abstain. An allowlist
    (independent check, 17 Dec 2026): right against the figure on the left only an opening bracket or quote mark; on
    the right only a closing mark, or sentence punctuation (". , ; : ! ?") followed by a space, the end of the line or
    a closing mark. Anything else touching the figure (a letter, a digit, a separator, a sign, an unknown currency
    sign, a mark of approximation, any other symbol) makes the reading abstain."""
    if a > 0 and not line[a - 1].isspace():
        c = line[a - 1]
        before = line[a - 2] if a > 1 else " "
        if not (c in OPENERS or (c in QUOTES and (before.isspace() or before in OPENERS))):
            return _odd_char(c)
    if b < len(line) and not line[b].isspace():
        c = line[b]
        nxt = line[b + 1] if b + 1 < len(line) else " "
        if c in (".", ",", ";", ":", "!", "?") and (nxt.isspace() or nxt in CLOSERS):
            return ""
        after = line[b + 2] if b + 2 < len(line) else " "
        if c in CLOSERS[:-2] or (c in QUOTES and (nxt.isspace() or nxt in CLOSERS or
                                                  (nxt in (".", ",", ";", ":", "!", "?") and (after.isspace() or after in CLOSERS)))):
            return ""
        return _odd_char(c)
    return ""


def _words_near(line: str, i: int, step: int, n: int) -> list:
    """Up to n words next to position i (step -1: before it, nearest first; step 1: after it), over spaces only."""
    out = []
    j = i
    while len(out) < n:
        if step < 0:
            while j > 0 and line[j - 1].isspace():
                j -= 1
            k = j
            while k > 0 and (line[k - 1].isalnum() or line[k - 1] in ".'’"):
                k -= 1
            if k == j:
                break
            out.append(line[k:j])
            j = k
        else:
            while j < len(line) and line[j].isspace():
                j += 1
            k = j
            while k < len(line) and (line[k].isalnum() or line[k] in ".'’" or _is_super(line[k]) or line[k] in FOOTNOTE_SYMBOLS):
                k += 1
            if k == j:
                break
            out.append(line[j:k])
            j = k
    return out


def _bare(w: str) -> str:
    return lower("".join(ch for ch in w if not (_is_super(ch) or ch in FOOTNOTE_SYMBOLS))).strip(".'’")


def _magnitude(w: str) -> bool:
    lw = _bare(w)
    return lw in MAGNITUDE_WORDS or any(lw.startswith(x) for x in MAGNITUDE_PREFIXES)


def _neighbours(line: str, a: int, b: int) -> str:
    """'' when what stands next to the widened figure line[a:b], across spaces, cannot change it (independent check,
    17 Dec 2026). Left: a word or a listed punctuation mark; a dash is punctuation, never a sign; a fraction or
    multiplier word ("point", "a third of") or an unknown three-letter currency code makes it abstain. Right: a word
    or a listed mark; a scale word the figure did not take ("Millionen", "crore", a footnote then "m") or a currency it
    does not know makes it abstain."""
    j = a
    while j > 0 and line[j - 1].isspace():
        j -= 1
    if 0 < j < a and not (line[j - 1].isalnum() or line[j - 1] in LEFT_SPACED_OK):
        return _odd_char(line[j - 1])
    before = _words_near(line, a, -1, 3)
    lw = [_bare(w) for w in before]
    if lw and (lw[0] in FRACTION_WORDS or (len(lw) > 1 and lw[0] in ("of", "a", "an") and lw[1] in FRACTION_WORDS)
               or (len(lw) > 2 and lw[0] in ("a", "an") and lw[1] == "of" and lw[2] in FRACTION_WORDS)):
        return "A_UNPARSEABLE"
    if before and len(before[0]) == 3 and before[0].isascii() and before[0].isalpha() and before[0].isupper() and lw[0] not in CURRENCY_TOKENS:
        return "A_CURRENCY_AMBIGUOUS"
    j = b
    while j < len(line) and line[j].isspace():
        j += 1
    if b < j < len(line) and not (line[j].isalnum() or line[j] in RIGHT_SPACED_OK or _is_super(line[j]) or line[j] in FOOTNOTE_SYMBOLS):
        return _odd_char(line[j])
    after = [w for w in _words_near(line, b, 1, 3) if _bare(w)][:1]  # past footnote marks ("EUR 5 * m")
    if after:
        w = after[0]
        bare = "".join(ch for ch in w if not (_is_super(ch) or ch in FOOTNOTE_SYMBOLS)).strip(".'’")
        if _magnitude(w) or any(ch in DIGITS for ch in _bare(w)):
            return "A_SCALE_AMBIGUOUS"  # also "EUR 5 E6": a word with digits right after the figure
        if (len(bare) == 3 and bare.isascii() and bare.isalpha() and bare.isupper() and lower(bare) not in CURRENCY_TOKENS) or \
                _bare(w) in OTHER_CURRENCY_WORDS or _bare(w) in CURRENCY_TOKENS:
            return "A_CURRENCY_AMBIGUOUS"
    return ""


def _bound_beside(line: str, a: int, b: int, asked=()) -> bool:
    """A bound that touches the figure line[a:b]: before it ("over EUR 5 million") or after it ("EUR 5 million or more",
    "EUR 5 million plus."). A word the request's must_include asks for does not count."""
    head = lower(line[:a]).rstrip()
    tail = lower(line[b:]).lstrip()

    def wanted(w):
        core = w.strip(".,;)")
        return any(find_bounded(x, core) >= 0 for x in asked)

    if (tail == "plus" or any(tail.startswith("plus " + w) and (len(tail) == 5 + len(w) or not tail[5 + len(w)].isalnum())
                              for w in PLUS_THEN)) and not wanted("plus"):
        return True
    for w in BOUND_BEFORE:
        if head.endswith(w) and (len(head) == len(w) or not head[-len(w) - 1].isalnum()) and not wanted(w):
            return True
    for w in BOUND_AFTER:
        if tail.startswith(w) and (len(tail) == len(w) or not tail[len(w)].isalnum() or not w[-1].isalnum()) and not wanted(w):
            return True
    return False


def _change_beside(line: str, a: int, b: int, asked=()) -> bool:
    """A word touching the figure line[a:b] that makes it a change, a comparison or a rate (CHANGE_BEFORE, CHANGE_AFTER).
    A word the request's must_include asks for does not count."""
    head = lower(line[:a]).rstrip()
    tail = lower(line[b:]).lstrip()

    def wanted(w):
        return any(find_bounded(x, w) >= 0 for x in asked)

    for w in CHANGE_BEFORE:
        if head.endswith(w) and (len(head) == len(w) or not head[-len(w) - 1].isalnum()) and not wanted(w):
            return True
    for w in CHANGE_AFTER:
        if tail.startswith(w) and (len(tail) == len(w) or not tail[len(w)].isalnum()) and not wanted(w):
            return True
    return False


def page_decimal(lines: list, idxs: list) -> str:
    """The decimal mark shown by the figure's own table (or section) at least three times, with no
    number pointing the other way; otherwise 'auto'."""
    votes = {".": 0, ",": 0}
    for j in idxs:
        d = infer_votes(lines[j])
        votes["."] += d["."]
        votes[","] += d[","]
    if votes["."] >= 3 and not votes[","]:
        return "."
    if votes[","] >= 3 and not votes["."]:
        return ","
    return "auto"


def _section_bounds(lines: list, q: int) -> tuple:
    a = q
    while a - 1 >= 0 and not lines[a - 1].startswith("# "):
        a -= 1
    b = q
    while b + 1 < len(lines) and not lines[b + 1].startswith("# "):
        b += 1
    return a, b


def scale_scope(lines: list, a: int, b: int, idx: int) -> list:
    """Line indices whose scale statements govern a figure in lines a..b (its table block, or its line):
    up to the previous heading or table, down to the next heading, table or table caption."""
    out = []
    j = a - 1
    while j >= 0 and not lines[j].startswith("# ") and not is_row(lines[j]):
        out.append(j)
        j -= 1
    out += list(range(a, b + 1))
    j = b + 1
    while j < len(lines) and not lines[j].startswith("# ") and not is_row(lines[j]):
        if j + 1 < len(lines) and is_row(lines[j + 1]):
            break
        out.append(j)
        j += 1
    return sorted(out)


def verify(lines: list, answer, spec: dict) -> dict:
    """The deterministic pipeline. Code picks the figure; the model's answer only confirms it.
    Tables: every row of the page (or the requested section) whose label is the metric, and every cell
    whose column meets the period, the required and forbidden words and the currency, is a candidate;
    exactly one may remain and the model's value must be that cell's digits. Prose (no matching row):
    the model's quote must be one line with exactly one amount in it, and the only such line.
    Then parse, scale, currency, kind and range."""
    sp = spec_defaults(spec)
    page_low = lower("\n".join(lines))
    if find_bounded(page_low, lower(norm_span(sp["entity"]))) < 0:
        return result_abstain("U_WRONG_PAGE")
    if not isinstance(answer, dict):
        return result_abstain("A_BAD_ANSWER")
    found = answer.get("found")
    if isinstance(found, str):
        found = lower(found.strip()) in ("true", "yes")
    if found is not True:
        return result_abstain("A_NOT_FOUND")
    fields = {}
    for k in ("quote", "value", "column", "scale", "currency"):
        v = answer.get(k, "")
        if v is None:
            v = ""
        if not isinstance(v, str):
            return result_abstain("A_BAD_ANSWER")
        v = norm_span(v)
        if len(v) > (MAX_QUOTE if k == "quote" else MAX_SPAN):
            return result_abstain("A_BAD_ANSWER")
        fields[k] = v
    if not fields["value"]:
        return result_abstain("A_BAD_ANSWER")
    region = scope(lines, sp["section"])
    if region is None:
        return result_abstain("A_SECTION")
    names = [sp["metric"]] + list(sp["aliases"])
    labelled = [j for j in region if is_row(lines[j]) and _label_matches(cells(lines[j])[0], names, sp["kind"])]
    if any(any(find_bounded(lower(lines[j]), w) >= 0 for w in AI_WORDS) for j in labelled):
        return result_abstain("A_INJECTION")
    if labelled:
        # ---- table: code enumerates the candidate cells
        stage = []
        for j in labelled:
            cs = cells(lines[j])
            a, _b = _table_block(lines, j)
            for idx in range(1, len(cs)):
                if not num_tokens(cs[idx]):
                    continue
                path = [x for x in (cell_at(cells(lines[i]), idx) for i in range(a, j) if not data_row(lines[i])) if x]
                stage.append((j, idx, path))
        steps = [("A_NO_CANDIDATE", lambda c: not qualified(" ".join(c[2]), sp["must_include"])),
                 ("A_PERIOD", lambda c: not sp["period"] or find_bounded(lower(" ".join(c[2])), lower(norm_span(sp["period"]))) >= 0)]
        for w in sp["must_include"]:
            steps.append(("A_MUST_INCLUDE", lambda c, w=w: find_bounded(lower(" ".join(c[2])), lower(norm_span(w))) >= 0))
        for w in sp["must_exclude"]:
            steps.append(("A_MUST_EXCLUDE", lambda c, w=w: find_bounded(lower(" ".join(c[2])), lower(norm_span(w))) < 0))
        if sp["kind"] == "AMOUNT" and sp["currency"]:
            steps.append(("A_CURRENCY_MISMATCH", lambda c: all(sp["currency"] in s for x in c[2] for s in currency_sets(x))))
        if not stage:
            return result_abstain("A_NO_CANDIDATE")
        for code, keep in steps:
            stage = [c for c in stage if keep(c)]
            if not stage:
                return result_abstain(code)
        if len(stage) > 1:
            return result_abstain("A_CANDIDATES")
        q, idx, col_path = stage[0]
        line = lines[q]
        cs = cells(line)
        cell = cs[idx]
        qa, qb = _table_block(lines, q)
        lab0 = strip_marks(cs[0])
        for jj in range(qa, qb + 1):
            other = strip_marks(cells(lines[jj])[0]) if jj != q else ""
            if other and other != lab0 and other in ("total " + lab0, lab0 + " total", lab0 + ", total", "total " + lab0 + "s"):
                return result_abstain("A_CANDIDATES")  # this row is a part; the table also has the total
        if any(ch.isdigit() and ch not in DIGITS for ch in cell):
            return result_abstain("A_LOOKALIKE_DIGITS")
        if len(num_tokens(cell)) != 1:
            return result_abstain("A_VALUE_CELL")
        if "".join(c for c in fields["value"] if c in DIGITS) != "".join(c for c in strip_footnote_marks(cell) if c in DIGITS):
            return result_abstain("A_CELL_MISMATCH")
        value = cell
        pos = sum(len(x) + 1 for x in line.split("|")[:idx]) + (len(line.split("|")[idx]) - len(line.split("|")[idx].lstrip()))
        label_cell = cs[0]
        matched = _label_matches(label_cell, names, sp["kind"])
        a, b = _table_block(lines, q)
        row = True
        sign_text = lower(" ".join(cs[1:idx] + cs[idx + 1:]))
    else:
        # ---- prose: one line, one amount, the only such line
        row = False
        quote = norm_pipes(fields["quote"])
        if not quote:
            return result_abstain("A_BAD_ANSWER")
        hits = [j for j in region if quote in norm_pipes(lines[j])]
        total = sum(count_occurrences(norm_pipes(lines[j]), quote) for j in hits)
        if total == 0:
            return result_abstain("A_QUOTE_NOT_ON_PAGE" if not sp["section"] or not any(quote in norm_pipes(ln) for ln in lines) else "A_SECTION")
        if total > 1:
            return result_abstain("A_QUOTE_NOT_UNIQUE")
        q = hits[0]
        line = lines[q]
        if is_row(line):
            return result_abstain("A_LABEL")
        if count_occurrences(quote, fields["value"]) != 1:
            return result_abstain("A_VALUE_NOT_IN_QUOTE")
        p0 = line.find(quote) + quote.find(fields["value"])
        pos, end, prob = widen(line, p0, p0 + len(fields["value"]))
        if prob:
            return result_abstain(prob)
        # code reads at least what the model pointed at (independent check, 17 Dec 2026: "EUR 5 Millionen" was read as
        # EUR 5): only spaces, sentence punctuation and quote or bracket marks of the model's value may stay outside
        uncovered = line[p0:max(p0, min(pos, p0 + len(fields["value"])))] + line[min(max(end, p0), p0 + len(fields["value"])):p0 + len(fields["value"])]
        if any(not (ch.isspace() or ch in ".,;:!?" or ch in OPENERS or ch in CLOSERS) for ch in uncovered):
            return result_abstain("A_UNPARSEABLE")
        value = line[pos:end]
        if "(" in value or ")" in value:
            return result_abstain("A_BAD_SIGN")  # in a sentence "(EUR 5 million)" is as often an aside as a negative
        ll = lower(line)
        if any(find_bounded(ll, w) >= 0 for w in AI_WORDS):
            return result_abstain("A_INJECTION")
        matched = ""
        for nm in names:
            n = lower(norm_span(nm))
            if n and find_bounded(ll, n) >= 0:
                matched = n
                break
        if not matched:
            return result_abstain("A_LABEL")
        rest = line[:pos] + " " * len(value) + line[end:]
        if amount_like(rest) > 0:
            return result_abstain("A_PROSE_NUMBERS")
        if any(find_bounded(ll, w) >= 0 and not any(find_bounded(lower(norm_span(x)), w) >= 0 for x in sp["must_include"]) for w in PROSE_QUALIFIERS):
            return result_abstain("A_PROSE_QUALIFIER")
        if sp["period"] and find_bounded(ll, lower(norm_span(sp["period"]))) < 0:
            return result_abstain("A_PERIOD")
        for w in sp["must_include"]:
            if find_bounded(ll, lower(norm_span(w))) < 0:
                return result_abstain("A_MUST_INCLUDE")
        for w in sp["must_exclude"]:
            if find_bounded(ll, lower(norm_span(w))) >= 0:
                return result_abstain("A_MUST_EXCLUDE")
        others = [j for j in region if j != q and not is_row(lines[j]) and amount_like(lines[j]) > 0
                  and any(find_bounded(lower(lines[j]), lower(norm_span(nm))) >= 0 for nm in names)
                  and (not sp["period"] or find_bounded(lower(lines[j]), lower(norm_span(sp["period"]))) >= 0)]
        if others:
            return result_abstain("A_CANDIDATES")
        a = b = q
        idx = 0
        label_cell = ""
        col_path = []
        k = find_bounded(lower(rest), matched)
        sign_text = lower(rest[:k] + " " * len(matched) + rest[k + len(matched):]) if k >= 0 else lower(rest)
        if any(find_bounded(sign_text, w) >= 0 and not any(find_bounded(lower(norm_span(x)), w) >= 0 for x in sp["must_include"])
               for w in BOUND_WORDS) or _bound_beside(line, pos, end, [lower(norm_span(x)) for x in sp["must_include"]]):
            return result_abstain("A_APPROXIMATE")  # "EUR 5 million or more", "in excess of EUR 5 million": a bound, not the figure
        if _change_beside(line, pos, end, [lower(norm_span(x)) for x in sp["must_include"]]):
            return result_abstain("A_PROSE_QUALIFIER")  # "down EUR 5 million", "EUR 5 million higher", "EUR 5 each": not the level
    # ---- parse (decimal auto: the figure's own table or section decides, or nobody does)
    if sp["decimal"] in (".", ","):
        decimal = sp["decimal"]
    else:
        sa, sb = _section_bounds(lines, q)
        decimal = page_decimal(lines, list(range(a, b + 1)) if row else list(range(sa, sb + 1)))
    p = parse_value(value, decimal)
    if p["reason"]:
        return result_abstain(p["reason"])
    for w in SIGN_WORDS:
        if find_bounded(sign_text, w) >= 0:
            return result_abstain("A_SIGN_WORD")
    # ---- scale statements in scope; a page-wide note applies only where the scope has none
    blank = line[:pos] + " " * len(value) + line[pos + len(value):]

    def texts(j):
        """What line j says about scale and currency: the figure's own row (label and value cell), header and
        note rows of its table (label cell and the figure's column), whole lines around the table. Another data
        row's label ('Shares outstanding (millions)') speaks for that row only."""
        ln = blank if j == q else lines[j]
        if is_row(ln):
            if j != q and data_row(lines[j]):
                return []
            cj = cells(ln)
            return [cj[0], cell_at(cj, idx)] if row else [cj[0]]
        return [ln]

    governing, gov_lines = [], []
    for j in scale_scope(lines, a, b, idx):
        ds = []
        for t in texts(j):
            ds += scale_declarations(t)
        if ds:
            governing += ds
            gov_lines.append(j)
    if not governing:
        for j in range(a - 1, -1, -1):
            if is_row(lines[j]):
                continue
            ds = scale_declarations(lines[j])
            if ds and any(ph in lower(lines[j]) for ph in PAGE_WIDE):
                governing, gov_lines = ds, [j]
                break
    if row and p["scale"] is not None and sp["scale"] == "auto" and any(g != p["scale"] for g in governing):
        return result_abstain("A_SCALE_CONFLICT")
    # headings over the figure and, in a table, rows above it that read as headings (checked_rows) are outside the
    # scale scope: they never set a scale, unit or currency, but one that disagrees makes the reading abstain
    heads = headings_over(lines, a)
    own = heading_rows(lines, a, q) if row else []
    checks = checked_rows(lines, a, b, q, idx, own) if row else []
    per_share = any(find_bounded(lower(label_cell or matched), w) >= 0 for w in PER_SHARE_WORDS)
    if sp["kind"] == "AMOUNT" and sp["scale"] == "auto":
        own_scale = [p["scale"]] if p["scale"] is not None else []
        for t in heads + [t for t, st in checks]:
            hd = scale_declarations(t)
            if hd and sorted(set(hd)) != sorted(set(governing or own_scale)) and not (find_bounded(lower(t), "except") >= 0 and per_share):
                return result_abstain("A_SCALE_CONFLICT")
    exception = any(find_bounded(lower(t), "except") >= 0 for j in gov_lines for t in texts(j)) or \
        any(find_bounded(lower(t), "except") >= 0 and scale_declarations(t) for t in heads)
    if exception and not any(find_bounded(lower(label_cell or matched), w) >= 0 for w in PER_SHARE_WORDS):
        exception = False
    # ---- currency statements
    extra = []
    stmt = list(texts(q)) if row else [blank]
    for j in sorted(set(gov_lines) | set(scale_scope(lines, a, b, idx))):
        if j != q and (is_row(lines[j]) or j in gov_lines or (j == a - 1 and len(lines[j]) <= 80) or any(ph in lower(lines[j]) for ph in CURRENCY_PHRASES)):
            stmt += texts(j)
    phrase = []
    for j in range(q, -1, -1):
        ts = texts(j) if j != q else ([] if row else [blank])
        if any(ph in lower(t) for t in ts for ph in CURRENCY_PHRASES) and any(currency_sets(t) for t in ts):
            phrase = ts
            break
    # the model's scale and currency spans count only when they come from a line that is itself a statement
    for k in ("scale", "currency"):
        if fields[k] and not any(fields[k] in t for t in stmt + phrase):
            fields[k] = ""
    if sp["kind"] == "AMOUNT":
        for t in (fields["currency"], fields["scale"]):
            if t:
                extra += currency_sets(t)
        if row:
            extra += currency_sets(label_cell)
            for c in col_path:
                extra += currency_sets(c)
        for j in sorted(set(gov_lines) | set(scale_scope(lines, a, b, idx))):
            if j == q:
                continue
            # rows of the block (label and value column), and of the lines around it only the caption,
            # scale statements and currency phrases: a narrative sentence nearby is not a currency statement
            if is_row(lines[j]) or j in gov_lines or (j == a - 1 and len(lines[j]) <= 80) or any(ph in lower(lines[j]) for ph in CURRENCY_PHRASES):
                for t in texts(j):
                    extra += currency_sets(t)
        for t in phrase:
            extra += currency_sets(t)
        for t in heads + [t for t, st in checks]:
            extra += currency_sets(t)
    # percent units: for a PERCENT request only the value, the row label and the figure's own heading cells set the
    # unit; the corner, the section row, caption, notes and the model's span can only disagree; headings above a
    # later sub-heading row belong to another part of the table and are not read.
    # For an AMOUNT request every one of them (an ambiguous corner aside) makes it abstain, as before.
    pct_ctx = percent_units(label_cell)
    pct_around = set()
    if row:
        corner = set()
        for j in own:
            corner |= percent_units(cells(lines[j])[0])
        if sp["kind"] == "PERCENT":
            for j in own:
                pct_ctx |= percent_units(cell_at(cells(lines[j]), idx))
            pct_around |= corner - {"?"}
        else:
            for c in col_path:
                pct_ctx |= percent_units(c)
            pct_ctx |= corner - {"?"}
    # rows above that read as headings, note rows and headings over the figure can only disagree; an ambiguous
    # mark among them ("31/12/2026 in bp") is not trusted either way, so it makes a PERCENT reading abstain
    stated = set()
    for t, st in checks:
        stated |= percent_units(t, statement=st)
    for t in heads:
        stated |= percent_units(t, statement=True)
    if sp["kind"] == "PERCENT":
        pct_around |= stated
        pct_around |= context_units(lines, q, a, b, idx, row, "" if row else rest)
        if fields["scale"]:
            pct_around |= percent_units(fields["scale"]) - {"?"}  # the model's span can only disagree
    else:
        pct_ctx |= (stated | context_units(lines, q, a, b, idx, row, "" if row else rest)) - {"?"}
        if fields["scale"]:
            pct_ctx |= percent_units(fields["scale"])
    if sp["kind"] == "PERCENT" and fields["scale"] and not has_percent(fields["scale"]):
        return result_abstain("A_KIND")
    specific = set()
    for ln in lines:
        for s in currency_sets(ln):
            if len(s) == 1:
                specific.add(s[0])
    return finish(p, sp["kind"], sp["currency"], sp["scale"], governing, extra, fields["scale"], pct_ctx, exception, specific, pct_around)


def evidence_of(answer) -> dict:
    """The model's spans as stored (normalised, capped)."""
    out = {}
    for k in ("quote", "value", "column", "scale", "currency"):
        v = answer.get(k, "") if isinstance(answer, dict) else ""
        out[k] = norm_span(v)[:MAX_QUOTE if k == "quote" else MAX_SPAN] if isinstance(v, str) else ""
    return out


def canonical(r: dict) -> tuple:
    """The tuple validators compare: (status, kind, minor_units, currency, exponent, reason_class)."""
    return (r["status"], r["kind"], r["minor_units"], r["currency"], r["exponent"], r["reason_class"])


def display(r: dict) -> str:
    if r.get("status") != "OK":
        return f"{r.get('status')} ({r.get('reason')})"
    v, e = int(r["minor_units"]), int(r["exponent"])
    neg = v < 0
    v = abs(v)
    whole, frac = divmod(v, 10 ** e) if e else (v, 0)
    s = f"{whole:,}" + (f".{frac:0{e}d}" if e else "")
    if r["kind"] == "PERCENT":
        return ("-" if neg else "") + s.rstrip("0").rstrip(".") + "%"
    return f"{r['currency']} {'-' if neg else ''}{s}"
# ==== figurelock_parse: end ====
