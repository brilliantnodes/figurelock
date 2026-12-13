"""parse_amount: the closed rules of DESIGN.md section 6.2 to 6.5, one written amount at a time.

Each case: (text, options, expected). expected is (minor_units, currency) for OK, a percent
integer (percent x 10^4) for PERCENT, or a reason code for an abstention.
"""
import pytest

from tests.direct.common import P  # noqa: F401

EUR = {"currency": "EUR"}
USD = {"currency": "USD"}
DOT = {"currency": "EUR", "decimal": "."}
COMMA = {"currency": "EUR", "decimal": ","}
PCT = {"kind": "PERCENT"}

CASES = [
    # plain integers and full units
    ("12450", EUR, (1245000, "EUR")),
    ("0", EUR, (0, "EUR")),
    ("€12,450,000", {}, (1245000000, "EUR")),
    ("€ 12,450,000", {}, (1245000000, "EUR")),
    ("12,450,000 €", {}, (1245000000, "EUR")),
    ("EUR 12,450,000", {}, (1245000000, "EUR")),
    ("12,450,000 EUR", {}, (1245000000, "EUR")),
    ("€12.450.000", {}, (1245000000, "EUR")),
    ("1,000,000", USD, (100000000, "USD")),
    ("999", EUR, (99900, "EUR")),
    # decimal point / decimal comma, auto
    ("1,234.56", EUR, (123456, "EUR")),
    ("1.234,56", EUR, (123456, "EUR")),
    ("1'234.56", {"currency": "CHF"}, (123456, "CHF")),
    ("1’234.56", {"currency": "CHF"}, (123456, "CHF")),
    ("1 234,56", EUR, (123456, "EUR")),
    ("1 234,56", EUR, (123456, "EUR")),
    ("1 234,56", EUR, (123456, "EUR")),
    ("1 234.56", EUR, (123456, "EUR")),
    ("1 234 567.89", {"currency": "ZAR"}, (123456789, "ZAR")),
    ("12.5", EUR, (1250, "EUR")),
    ("12,5", EUR, (1250, "EUR")),
    ("0.50", EUR, (50, "EUR")),
    ("0,50", EUR, (50, "EUR")),
    ("1,234,567", EUR, (123456700, "EUR")),
    ("1.234.567", EUR, (123456700, "EUR")),
    ("1 234 567", EUR, (123456700, "EUR")),
    ("1'234'567", {"currency": "CHF"}, (123456700, "CHF")),
    ("1234.5", EUR, (123450, "EUR")),
    ("1234,5", EUR, (123450, "EUR")),
    ("12,34", EUR, (1234, "EUR")),
    # the ambiguous separator
    ("1,234", EUR, "A_SEPARATOR_AMBIGUOUS"),
    ("1.234", EUR, "A_SEPARATOR_AMBIGUOUS"),
    ("12,450", EUR, "A_SEPARATOR_AMBIGUOUS"),
    ("999.999", EUR, "A_SEPARATOR_AMBIGUOUS"),
    ("(12,345)", EUR, "A_SEPARATOR_AMBIGUOUS"),
    ("0,125", EUR, "A_PRECISION"),
    ("1234,567", EUR, "A_PRECISION"),
    # fixed decimal removes the ambiguity
    ("1,234", DOT, (123400, "EUR")),
    ("1.234", COMMA, (123400, "EUR")),
    ("1.234", DOT, "A_PRECISION"),
    ("1,234", COMMA, "A_PRECISION"),
    ("12,450", DOT, (1245000, "EUR")),
    ("1.234,56", COMMA, (123456, "EUR")),
    ("1,234.56", DOT, (123456, "EUR")),
    ("1.234,56", DOT, "A_BAD_GROUPING"),
    ("1,234.56", COMMA, "A_BAD_GROUPING"),
    ("1 234,56", COMMA, (123456, "EUR")),
    ("1 234.56", DOT, (123456, "EUR")),
    ("1,2,3", DOT, "A_BAD_GROUPING"),
    ("12,34,567", DOT, "A_BAD_GROUPING"),
    ("1.5.5", COMMA, "A_BAD_GROUPING"),
    ("1,5,5", COMMA, "A_BAD_GROUPING"),
    ("1.234.56", DOT, "A_BAD_GROUPING"),
    ("1,23a", DOT, "A_UNPARSEABLE"),
    # bad grouping
    ("1,23,456", EUR, "A_BAD_GROUPING"),
    ("₹12,34,56,789", {}, "A_BAD_GROUPING"),
    ("1,2345", EUR, "A_PRECISION"),
    ("1,2345", {"currency": "EUR", "decimal": "."}, "A_BAD_GROUPING"),
    ("12,3456,789", EUR, "A_BAD_GROUPING"),
    ("1.234,567.89", EUR, "A_BAD_GROUPING"),
    ("1.2,3,4", EUR, "A_BAD_GROUPING"),
    ("1.234.567", DOT, "A_BAD_GROUPING"),
    ("1,234,567", COMMA, "A_BAD_GROUPING"),
    ("1,234.567.8", EUR, "A_BAD_GROUPING"),
    ("1,234,56", EUR, "A_BAD_GROUPING"),
    ("0,123,456", EUR, "A_BAD_GROUPING"),
    ("1'234,567.5", EUR, "A_BAD_GROUPING"),
    ("1 23", EUR, "A_UNPARSEABLE"),
    # signs
    ("-1,234.5", EUR, (-123450, "EUR")),
    ("−1,234.5", EUR, (-123450, "EUR")),
    ("–1,234.5", EUR, (-123450, "EUR")),
    ("‒1,234.5", EUR, (-123450, "EUR")),
    ("- 1,234.5", EUR, (-123450, "EUR")),
    ("(1,234.5)", EUR, (-123450, "EUR")),
    ("( 1,234.5 )", EUR, (-123450, "EUR")),
    ("(€1,234.5)", {}, (-123450, "EUR")),
    ("€(1,234.5)", {}, (-123450, "EUR")),
    ("-€1,234.5", {}, (-123450, "EUR")),
    ("€-1,234.5", {}, (-123450, "EUR")),
    ("1.234,56-", COMMA, (-123456, "EUR")),
    ("1,234.56-", DOT, (-123456, "EUR")),
    ("+1,234.5", EUR, (123450, "EUR")),
    ("+3.4%", PCT, 34000),
    ("-(1,234.5)", EUR, "A_BAD_SIGN"),
    ("--1,234.5", EUR, "A_BAD_SIGN"),
    ("+-1,234.5", EUR, "A_BAD_SIGN"),
    ("++5", EUR, "A_BAD_SIGN"),
    ("(1,234.5", EUR, "A_BAD_SIGN"),
    ("1,234.5)", EUR, "A_BAD_SIGN"),
    ("((1.5))", EUR, "A_BAD_SIGN"),
    ("—1,234.5", EUR, "A_BAD_SIGN"),
    ("1,234.5 - 2", EUR, "A_UNPARSEABLE"),
    ("1,234.5+", EUR, "A_BAD_SIGN"),
    ("1.5 -", EUR, "A_BAD_SIGN"),
    ("-1.234,56-", COMMA, "A_BAD_SIGN"),
    # nil
    ("—", EUR, "A_NIL"),
    ("–", EUR, "A_NIL"),
    ("-", EUR, "A_NIL"),
    ("nil", EUR, "A_NIL"),
    ("n/a", EUR, "A_NIL"),
    ("", EUR, "A_NO_DIGITS"),
    ("€", {}, "A_NO_DIGITS"),
    # scale words and suffixes
    ("€12.5m", {}, (1250000000, "EUR")),
    ("€12.5 m", {}, (1250000000, "EUR")),
    ("€12.5M", {}, (1250000000, "EUR")),
    ("€12.5mn", {}, (1250000000, "EUR")),
    ("€12.5 mn", {}, (1250000000, "EUR")),
    ("€12.5 million", {}, (1250000000, "EUR")),
    ("€12.5 millions", {}, (1250000000, "EUR")),
    ("12.5 Mio. EUR", {}, (1250000000, "EUR")),
    ("12,5 Mio. €", {}, (1250000000, "EUR")),
    ("€12.5 mln", {}, (1250000000, "EUR")),
    ("$12.5MM", USD, (1250000000, "USD")),
    ("€1.2bn", {}, (120000000000, "EUR")),
    ("€1.2 bn", {}, (120000000000, "EUR")),
    ("€1.2 billion", {}, (120000000000, "EUR")),
    ("€1.2b", {}, (120000000000, "EUR")),
    ("1,2 Mrd. €", {}, (120000000000, "EUR")),
    ("€1.2 bln", {}, (120000000000, "EUR")),
    ("€3 tn", {}, (300000000000000, "EUR")),
    ("€3 trillion", {}, (300000000000000, "EUR")),
    ("$845.2k", USD, (84520000, "USD")),
    ("$845.2K", USD, (84520000, "USD")),
    ("€845 thousand", {}, (84500000, "EUR")),
    ("845 Tsd. €", {}, (84500000, "EUR")),
    ("TEUR 12.450", COMMA, (1245000000, "EUR")),
    ("12.450 TEUR", COMMA, (1245000000, "EUR")),
    ("12.450 T€", COMMA, (1245000000, "EUR")),
    ("12.450 k€", COMMA, (1245000000, "EUR")),
    ("12.5 MEUR", {}, (1250000000, "EUR")),
    ("12,5 m€", {}, (1250000000, "EUR")),
    ("CHF 12.5m", {}, (1250000000, "CHF")),
    ("12.5 MCHF", {}, (1250000000, "CHF")),
    ("€m 1,245.6", {}, (124560000000, "EUR")),
    ("EUR m 1,245.6", {}, (124560000000, "EUR")),
    ("12.5m", EUR, (1250000000, "EUR")),
    ("€12.5 thousand million", {}, "A_SCALE_CONFLICT"),
    ("12.5m", {"currency": "EUR", "scale": 3}, "A_SCALE_CONFLICT"),
    ("12.5m", {"currency": "EUR", "scale": 6}, (1250000000, "EUR")),
    ("12.5", {"currency": "EUR", "scale": 6}, (1250000000, "EUR")),
    ("12.5", {"currency": "EUR", "scale": 0}, (1250, "EUR")),
    ("1.23", {"currency": "USD", "scale": 0}, (123, "USD")),
    # currencies
    ("$845.20", {}, "A_CURRENCY_AMBIGUOUS"),
    ("$845.20", {"currency": "CAD"}, (84520, "CAD")),
    ("$845.20", {"currency": "EUR"}, "A_CURRENCY_MISMATCH"),
    ("US$845.20", {}, (84520, "USD")),
    ("USD 845.20", {}, (84520, "USD")),
    ("C$845.20", {}, (84520, "CAD")),
    ("CA$845.20", {}, (84520, "CAD")),
    ("A$845.20", {}, (84520, "AUD")),
    ("NZ$845.20", {}, (84520, "NZD")),
    ("HK$845.20", {}, (84520, "HKD")),
    ("S$845.20", {}, (84520, "SGD")),
    ("R$845,20", {}, (84520, "BRL")),
    ("£845.20", {}, (84520, "GBP")),
    ("GBP 845.20", {}, (84520, "GBP")),
    ("¥845", {}, "A_CURRENCY_AMBIGUOUS"),
    ("¥845", {"currency": "JPY"}, (845, "JPY")),
    ("¥845", {"currency": "CNY"}, (84500, "CNY")),
    ("845 yen", {}, (845, "JPY")),
    ("JPY 1.5", {}, "A_PRECISION"),
    ("JPY 1,500", {"decimal": "."}, (1500, "JPY")),
    ("JPY 1,500", {}, "A_SEPARATOR_AMBIGUOUS"),
    ("KRW 1,500", {"decimal": "."}, (1500, "KRW")),
    ("KWD 1,234.567", {}, (1234567, "KWD")),
    ("BHD 1.5", {}, (1500, "BHD")),
    ("CHF 1'234'567.50", {}, (123456750, "CHF")),
    ("Fr. 1'234.50", {}, "A_CURRENCY_AMBIGUOUS"),
    ("Fr. 1'234.50", {"currency": "CHF"}, (123450, "CHF")),
    ("SFr. 1'234.50", {}, (123450, "CHF")),
    ("kr 1 234,50", {}, "A_CURRENCY_AMBIGUOUS"),
    ("kr 1 234,50", {"currency": "SEK"}, (123450, "SEK")),
    ("1 234,50 SEK", {}, (123450, "SEK")),
    ("₹1,234.50", {}, (123450, "INR")),
    ("Rs. 1,234.50", {}, "A_CURRENCY_AMBIGUOUS"),
    ("Rs. 1,234.50", {"currency": "INR"}, (123450, "INR")),
    ("845.20 rupees", {"currency": "PKR"}, "A_CURRENCY_AMBIGUOUS"),
    ("845.20 Indian rupees", {}, (84520, "INR")),
    ("12.5 francs", {}, "A_CURRENCY_AMBIGUOUS"),
    ("12.5 francs", {"currency": "CHF"}, (1250, "CHF")),
    ("845.20 pounds", {}, "A_CURRENCY_AMBIGUOUS"),
    ("845.20 Egyptian pounds", {"currency": "GBP"}, "A_CURRENCY_MISMATCH"),
    ("1,234 kr", {"currency": "ISK", "decimal": "."}, (1234, "ISK")),
    ("1,234 kr", {"currency": "EUR", "decimal": "."}, "A_CURRENCY_MISMATCH"),
    ("2 billions", {"currency": "EUR"}, "A_SCALE_AMBIGUOUS"),
    ("2 billions €", {}, "A_SCALE_AMBIGUOUS"),
    ("2 trillions €", {}, "A_SCALE_AMBIGUOUS"),
    ("in billions 2", {"currency": "EUR"}, "A_UNPARSEABLE"),
    ("2 Mrd. €", {}, (200000000000, "EUR")),
    ("2 Bio. €", {}, "A_UNPARSEABLE"),
    ("1,2 Billionen €", {}, "A_UNPARSEABLE"),
    ("R$ 12 mil", {}, "A_UNPARSEABLE"),
    ("Rs 12.5 crore", {}, "A_UNPARSEABLE"),
    ("△1,234", {"currency": "JPY", "decimal": "."}, "A_UNPARSEABLE"),
    ("1,234 CR", {"currency": "EUR", "decimal": "."}, "A_UNPARSEABLE"),
    ("[sign?] 3,400.5", {"currency": "GBP"}, "A_CSS_SIGN"),
    ("12,450\u2460", {"currency": "EUR", "decimal": "."}, (1245000, "EUR")),
    ("12,450\u2474", {"currency": "EUR", "decimal": "."}, (1245000, "EUR")),
    ("\U0001d7cf\U0001d7d0,\U0001d7d2\U0001d7d3\U0001d7ce", {"currency": "EUR", "decimal": "."}, (1245000, "EUR")),
    ("1\u066c234", {"currency": "EUR"}, "A_UNPARSEABLE"),
    ("12,450 (11,200)", {"currency": "EUR", "decimal": "."}, "A_UNPARSEABLE"),
    ("R 1 234 567.89", {}, (123456789, "ZAR")),
    ("€845 USD", {}, "A_CURRENCY_CONFLICT"),
    ("845.20", {}, "A_NO_CURRENCY"),
    ("845.20 euros", {}, (84520, "EUR")),
    ("845.20 US dollars", {}, (84520, "USD")),
    ("845.20 Canadian dollars", {}, (84520, "CAD")),
    ("845.20 pounds sterling", {}, (84520, "GBP")),
    ("845.20 Swiss francs", {}, (84520, "CHF")),
    ("845.20 dollars", {"currency": "AUD"}, (84520, "AUD")),
    ("845.20 ABC", {}, "A_UNPARSEABLE"),
    # footnote marks
    ("12,450^1", DOT, (1245000, "EUR")),
    ("12,450¹", DOT, (1245000, "EUR")),
    ("12,450²³", DOT, (1245000, "EUR")),
    ("1,245.6*", EUR, (124560, "EUR")),
    ("1,245.6**", EUR, (124560, "EUR")),
    ("1,245.6†", EUR, (124560, "EUR")),
    ("1,245.6‡", EUR, (124560, "EUR")),
    ("1,245.6§", EUR, (124560, "EUR")),
    ("8,210 (a)", DOT, (821000, "EUR")),
    ("8,210(b)", DOT, (821000, "EUR")),
    ("8,210 (1)", DOT, "A_FOOTNOTE_AMBIGUOUS"),
    ("8,210(2)", DOT, "A_FOOTNOTE_AMBIGUOUS"),
    ("€12.5m^a", {}, (1250000000, "EUR")),
    ("(1)", EUR, (-100, "EUR")),
    # digits that are not ASCII
    ("12,4٥0", DOT, "A_LOOKALIKE_DIGITS"),
    ("١٢٣", EUR, "A_LOOKALIKE_DIGITS"),
    ("۱۲۳", EUR, "A_LOOKALIKE_DIGITS"),
    ("१२३", EUR, "A_LOOKALIKE_DIGITS"),
    ("１２,４５０", DOT, (1245000, "EUR")),
    ("１２．５", EUR, (1250, "EUR")),
    ("‮054,21", EUR, "A_UNPARSEABLE"),
    ("12​,450", DOT, (1245000, "EUR")),
    ("1O0", EUR, "A_UNPARSEABLE"),
    ("12½", EUR, "A_UNPARSEABLE"),
    # approximations and extra words
    ("approximately €880.1 million", {}, "A_APPROXIMATE"),
    ("about €880m", {}, "A_APPROXIMATE"),
    ("around €880m", {}, "A_APPROXIMATE"),
    ("c. €880m", {}, "A_APPROXIMATE"),
    ("~€880m", {}, "A_APPROXIMATE"),
    ("≈ €880m", {}, "A_APPROXIMATE"),
    ("over €880m", {}, "A_APPROXIMATE"),
    ("more than €880m", {}, "A_APPROXIMATE"),
    ("up to €880m", {}, "A_APPROXIMATE"),
    ("nearly €880m", {}, "A_APPROXIMATE"),
    ("Revenue €880m", {}, "A_UNPARSEABLE"),
    ("€12.4m (2025: €11.0m)", {}, "A_UNPARSEABLE"),
    ("12 450 2026", EUR, "A_UNPARSEABLE"),
    ("€12.5m.", {}, (1250000000, "EUR")),
    ("€12.5m,", {}, (1250000000, "EUR")),
    ("€12.5m;", {}, (1250000000, "EUR")),
    # percent and basis points
    ("18.4%", PCT, 184000),
    ("18.4 %", PCT, 184000),
    ("18,4 %", PCT, 184000),
    ("18.4 per cent", PCT, 184000),
    ("18.4 percent", PCT, 184000),
    ("18.4 pct", PCT, 184000),
    ("-2.5%", PCT, -25000),
    ("(2.5%)", PCT, -25000),
    ("0.0001%", PCT, 1),
    ("0.00001%", PCT, "A_PRECISION"),
    ("145 basis points", PCT, 14500),
    ("145 basis point", PCT, 14500),
    ("35 bps", PCT, 3500),
    ("35bp", PCT, 3500),
    ("0.5 bp", PCT, 50),
    ("100%", PCT, 1000000),
    ("18.4", PCT, "A_KIND"),
    ("18.4%", EUR, "A_KIND"),
    ("35 bps", EUR, "A_KIND"),
    ("€18.4%", PCT, "A_KIND"),
    ("18.4m%", PCT, "A_KIND"),
    # number words
    ("twelve million four hundred and fifty thousand euros", {}, (1245000000, "EUR")),
    ("twelve million euros", {}, (1200000000, "EUR")),
    ("one hundred and five thousand", EUR, (10500000, "EUR")),
    ("three hundred twenty-five", EUR, (32500, "EUR")),
    ("forty-two", EUR, (4200, "EUR")),
    ("a hundred thousand dollars", USD, (10000000, "USD")),
    ("a million euros", {}, (100000000, "EUR")),
    ("two billion seven hundred million", EUR, (270000000000, "EUR")),
    ("nineteen", EUR, (1900, "EUR")),
    ("zero", EUR, (0, "EUR")),
    ("twelve point five million", EUR, "A_UNPARSEABLE"),
    ("million twelve", EUR, "A_WORDS"),
    ("thousand million", EUR, "A_WORDS"),
    ("five five", EUR, "A_WORDS"),
    ("twelve thousand million", EUR, "A_WORDS"),
    ("hundred", EUR, "A_WORDS"),
    ("five hundred and", EUR, "A_WORDS"),
    ("twenty one hundred", EUR, (210000, "EUR")),
    ("seven and five", EUR, "A_WORDS"),
    ("lots of euros", {}, "A_UNPARSEABLE"),
    # range
    ("€0.125", {}, "A_PRECISION"),
    ("€0.12", {}, (12, "EUR")),
    ("€1.2345m", {}, (123450000, "EUR")),
    ("€1.234567891m", {}, "A_PRECISION"),
    ("€9,999,999,999,999,999,999,999,999,999,999", {}, "A_TOO_LARGE"),
    ("€9,999,999,999,999,999,999,999,999,999.99", {}, (10**30 - 1, "EUR")),
    ("€10,000,000,000,000,000,000,000,000,000.01", {}, "A_TOO_LARGE"),
    ("€10 trillion trillion", {}, "A_SCALE_CONFLICT"),
    ("€12.5m million", {}, "A_SCALE_CONFLICT"),
    ("€9.5 tn", {}, (950000000000000, "EUR")),
]


@pytest.mark.parametrize("text,opts,want", CASES, ids=[f"{i:03d}-{c[0][:30]}" for i, c in enumerate(CASES)])
def test_parse_amount(P, text, opts, want):
    r = P.parse_amount(text, dict(opts))
    if isinstance(want, str):
        assert r["status"] == "ABSTAIN" and r["reason"] == want, r
        assert r["minor_units"] == 0 and r["currency"] == "" and r["kind"] == "" and r["exponent"] == 0
        assert r["reason_class"] == P.REASON_CLASS[want]
    elif isinstance(want, int):
        assert r["status"] == "OK" and r["kind"] == "PERCENT" and r["minor_units"] == want and r["exponent"] == 4 and r["currency"] == "", r
    else:
        assert r["status"] == "OK" and r["kind"] == "AMOUNT", r
        assert (r["minor_units"], r["currency"]) == want, r
        assert r["exponent"] == P.MINOR[want[1]]
        assert isinstance(r["minor_units"], int) and not isinstance(r["minor_units"], bool)


def test_no_floats_anywhere(P):
    """Exactness: a figure that a float would round is kept exactly."""
    r = P.parse_amount("€9,007,199,254,740,993.01", {})
    assert r["minor_units"] == 900719925474099301
    r = P.parse_amount("0.1", {"currency": "EUR"})
    assert r["minor_units"] == 10


def test_parse_core_table(P):
    assert P.parse_core("1234", "auto") == ("", 1234, 0)
    assert P.parse_core("1,234.50", "auto") == ("", 123450, 2)
    assert P.parse_core("1.234,5", "auto") == ("", 12345, 1)
    assert P.parse_core("1,234", "auto")[0] == "A_SEPARATOR_AMBIGUOUS"
    assert P.parse_core("1,234", ".") == ("", 1234, 0)
    assert P.parse_core("1,234", ",") == ("", 1234, 3)
    assert P.parse_core("01,234", "auto") == ("", 1234, 3)  # a leading zero group cannot be a thousands group
    assert P.parse_core("0.5", ".") == ("", 5, 1)
    assert P.parse_core("1.2.3", ".")[0] == "A_BAD_GROUPING"


def test_parse_words_table(P):
    assert P.parse_words(["twelve", "million"]) == 12000000
    assert P.parse_words(["one", "hundred", "and", "five"]) == 105
    assert P.parse_words(["ninety-nine"]) == 99
    assert P.parse_words(["a", "thousand"]) == 1000
    assert P.parse_words([]) is None
    assert P.parse_words(["and"]) is None
    assert P.parse_words(["twenty", "thirty"]) is None
    assert P.parse_words(["hundred", "five"]) is None
    assert P.parse_words(["one", "million", "one", "million"]) is None


def test_to_minor_and_display(P):
    assert P.to_minor(125, 1, 2) == ("", 1250)
    assert P.to_minor(125, 3, 2) == ("A_PRECISION", 0)
    assert P.to_minor(120, 3, 2) == ("", 12)
    assert P.to_minor(10**31, 0, 0) == ("A_TOO_LARGE", 0)
    assert P.display(P.result_ok("AMOUNT", -123456, "EUR", 2)) == "EUR -1,234.56"
    assert P.display(P.result_ok("AMOUNT", 12345, "JPY", 0)) == "JPY 12,345"
    assert P.display(P.result_ok("PERCENT", 184000, "", 4)) == "18.4%"
    assert P.display(P.result_abstain("A_KIND")) == "ABSTAIN (A_KIND)"


def test_resolve_currency_rules(P):
    assert P.resolve_currency([], "") == ("A_NO_CURRENCY", "")
    assert P.resolve_currency([], "EUR") == ("", "EUR")
    assert P.resolve_currency([("EUR",)], "") == ("", "EUR")
    assert P.resolve_currency([P.DOLLARS], "") == ("A_CURRENCY_AMBIGUOUS", "")
    assert P.resolve_currency([P.DOLLARS, ("CAD",)], "") == ("", "CAD")
    assert P.resolve_currency([("EUR",), ("USD",)], "") == ("A_CURRENCY_CONFLICT", "")
    assert P.resolve_currency([("EUR",)], "USD") == ("A_CURRENCY_MISMATCH", "")
    assert P.resolve_currency([P.DOLLARS], "USD") == ("", "USD")


def test_reason_classes_complete(P):
    for code, cls in P.REASON_CLASS.items():
        if code.startswith("U_"):
            assert cls in P.UNREADABLE_CLASSES
        else:
            assert code.startswith("A_") and cls in P.ABSTAIN_CLASSES
    assert P.result_abstain("U_FETCH")["status"] == "UNREADABLE"
    assert P.result_abstain("A_NIL")["status"] == "ABSTAIN"


def test_two_units_in_one_value(P):
    for v in ("1% bp", "100 bp %", "1 per cent bps"):
        r = P.parse_amount(v, {"kind": "PERCENT"})
        assert r["status"] == "ABSTAIN" and r["reason"] == "A_UNIT_CONFLICT", (v, r)
