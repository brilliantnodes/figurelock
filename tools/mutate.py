#!/usr/bin/env python3
"""Mutation check (adapted from Brilliant Nodes' MAC Desk tools/mutate.py): break
contracts/figurelock.py (and contracts/examples/covenant_gate.py) on purpose, one change at a time, and confirm that the direct tests
catch every break.

    .venv/bin/python tools/mutate.py [numbers ...] [--jobs 6]

Each mutant is written to a temporary file and the tests are pointed at it with FL_CONTRACT
(the parser tests execute the mutant's own parser block); the contract itself is never
modified. The result is written to examples/mutation-result.txt.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = "contracts/figurelock.py"
# fastest and most discriminating first: with -x a caught mutant stops at its first failing test
TESTS = ["tests/direct/test_parse.py", "tests/direct/test_clean.py", "tests/direct/test_verify.py", "tests/direct/test_units_dated_header.py", "tests/direct/test_leading_decimal.py", "tests/direct/test_strict_mode.py", "tests/direct/test_steward_sim2_18dec.py", "tests/direct/test_consensus.py",
         "tests/direct/test_contract.py", "tests/direct/test_traps.py", "tests/direct/test_consumer.py", "tests/direct/test_build.py",
         "tests/direct/test_eval_contracts.py"]

MUTANTS = [
    ("superscripts folded by NFKC (no '^' marker)", '            out.append("^" + unicodedata.normalize("NFKC", "".join(run)))\n            run = []', '            out.append(unicodedata.normalize("NFKC", "".join(run)))\n            run = []'),
    ('direction controls stripped instead of made visible', '        t = t.replace(b, "�")', '        t = t.replace(b, "")'),
    ('zero-width characters kept', '    for z in ZERO_WIDTH:\n        t = t.replace(z, "")', '    for z in ():\n        t = t.replace(z, "")'),
    ('no NFKC', '    t = unicodedata.normalize("NFKC", "".join(out))', '    t = "".join(out)'),
    ('hidden elements kept', '        if tag in SKIP_TAGS or (hidden and tag not in VOID_TAGS):', '        if tag in SKIP_TAGS:'),
    ('script and style kept', '        if tag in SKIP_TAGS or (hidden and tag not in VOID_TAGS):', '        if hidden and tag not in VOID_TAGS:'),
    ('colspan ignored', '        for _ in range(self.colspan - 1):\n            self.row.append("")', '        for _ in range(0):\n            self.row.append("")'),
    ('<sup> not marked', '                    self._sink("^" + inner)', '                    self._sink(inner)'),
    ('a literal pipe can fake a cell', '        self._sink(data.replace("|", "¦").replace("\\x00", " "))', '        self._sink(data.replace("\\x00", " "))'),
    ('headings not marked', '            self._sink("# ")\n            return', '            return'),
    ('page size uncapped', '            if total > PAGE_CHARS:\n                return [], True', '            if False:\n                return [], True'),
    ('fence can be imitated', '    while "==" in s:\n        s = s.replace("==", "=")\n    return s', '    return s'),
    ('non-ASCII digits accepted', '        if ch.isdigit() and ch not in DIGITS:\n            r["reason"] = "A_LOOKALIKE_DIGITS"', '        if False:\n            r["reason"] = "A_LOOKALIKE_DIGITS"'),
    ('ambiguous separator read as a decimal', '    if len(frac) == 3 and 1 <= len(whole) <= 3 and whole[0] != "0":\n        return "A_SEPARATOR_AMBIGUOUS", 0, 0', '    if False:\n        return "A_SEPARATOR_AMBIGUOUS", 0, 0'),
    ('leading-zero group allowed', 'if not groups or not 1 <= len(groups[0]) <= 3 or (len(groups) > 1 and groups[0] == "0"):', 'if not groups or not 1 <= len(groups[0]) <= 3:'),
    ('group sizes not checked', '    return all(len(g) == 3 for g in groups[1:])', '    return True'),
    ('auto: decimal mark may repeat', '        if dec not in (".", ",") or core.count(dec) != 1:', '        if dec not in (".", ","):'),
    ('fixed decimal: decimal mark used as group', '            if len(set(gs)) > 1 or gs[0] == decimal:', '            if len(set(gs)) > 1:'),
    ('brackets not negative', '    r["neg"] = bool(neg_marks or open_p)', '    r["neg"] = bool(neg_marks)'),
    ('minus signs not negative', '    r["neg"] = bool(neg_marks or open_p)', '    r["neg"] = bool(open_p)'),
    ('double sign allowed', '    if neg_marks + (1 if open_p else 0) > 1 or (neg_marks and plus) or plus > 1 or open_p != close_p or open_p > 1:', '    if open_p != close_p or open_p > 1:'),
    ('trailing minus ignored', '                if before or (i == core_i + 1 and a == toks[core_i][3]):\n                    neg_marks += 1', '                if before:\n                    neg_marks += 1'),
    ('em dash read as minus', '            elif t in EMDASH:\n                r["reason"] = "A_BAD_SIGN"', '            elif t in EMDASH:\n                neg_marks += 1'),
    ('nil dash read as a number', '    if lower(s.strip(" .")) in NIL_WORDS or s.strip() in EMDASH:', '    if False:'),
    ('approximations accepted', '        if lt in APPROX_WORDS:\n            r["reason"] = "A_APPROXIMATE"\n            return r', '        if False:\n            r["reason"] = "A_APPROXIMATE"\n            return r'),
    ('two numbers in one value accepted', '    if len(nums) > 1:\n        r["reason"] = "A_UNPARSEABLE"', '    if False:\n        r["reason"] = "A_UNPARSEABLE"'),
    ('unknown words ignored', '        else:\n            r["reason"] = "A_UNPARSEABLE"\n            return r\n        i += 1\n    if neg_marks', '        else:\n            pass\n        i += 1\n    if neg_marks'),
    ('scale word thousand = 10^6', '"thousand": 3, "thousands": 3, "tsd": 3', '"thousand": 6, "thousands": 3, "tsd": 3'),
    ('bn = million', '"bn": 9, "bln": 9', '"bn": 6, "bln": 9'),
    ('letter k not a scale', 'SCALE_LETTERS = {"k": 3, "m": 6, "b": 9}', 'SCALE_LETTERS = {"m": 6, "b": 9}'),
    ('TEUR not thousands', '"teur": (3, "EUR")', '"teur": (6, "EUR")'),
    ('two scale words in a value allowed', '    if len(scales) > 1:\n        r["reason"] = "A_SCALE_CONFLICT"', '    if len(set(scales)) > 2:\n        r["reason"] = "A_SCALE_CONFLICT"'),
    ("footnote '(1)' stripped silently", '            return t, "A_FOOTNOTE_AMBIGUOUS"', '            return t, ""'),
    ('footnote symbols kept', '    for f in FOOTNOTE_SYMBOLS:\n        t = t.replace(f, " ")', '    for f in ():\n        t = t.replace(f, " ")'),
    ("number words: 'hundred' adds", '            current *= 100', '            current += 100'),
    ('number words: scales in any order', '            if current == 0 or BIG[w] >= last_big:', '            if current == 0:'),
    ('basis points read as percent', '        power = 2 if "bp" in units else 4', '        power = 4'),
    ('percent accepted for an AMOUNT', '    if units:\n        return result_abstain("A_KIND")', '    if False:\n        return result_abstain("A_KIND")'),
    ('percent without a marker', '        if not units:\n            return result_abstain("A_KIND")', '        if False:\n            return result_abstain("A_KIND")'),
    ('conflicting percent units accepted', '        if len(units) > 1 or "?" in units:', '        if False:'),
    ('header and label units ignored (a yes/no flag again)', '    units = set(percent_ctx or ())', '    units = {"pct"} if percent_ctx else set()'),
    ('two marks in one value: the last one wins', '    return new if have in ("", new) else "?"', '    return new'),
    ('units around the table set the unit (notes, captions, section rows)', '    if sp["kind"] != "PERCENT":\n        stated = set()', '    if True:\n        stated = set()'),
    ('the corner sets the unit', '                pct_ctx |= percent_units(cell_at(cells(lines[j]), idx))\n        else:', '                pct_ctx |= percent_units(cell_at(cells(lines[j]), idx))\n            pct_ctx |= corner - {"?"}\n        else:'),
    ('the figure\'s own heading cells ignored', '                pct_ctx |= percent_units(cell_at(cells(lines[j]), idx))', '                pass'),
    ('headings reach past a section row', '        elif out or kind == "section":\n            break', '        elif out:\n            break'),
    ('headings reach past a later sub-heading row', '        elif out or kind == "section":\n            break', '        elif kind == "section":\n            break'),
    ('a row of dashes read as a heading row', '    if any(v in NIL_WORDS or v in ("nm", "n/m", "n.m.") for v in vals if v):\n        return "dashes"', '    if False:\n        return "dashes"'),
    ('an upper-case BP read as basis points', '                definite = False  # BP plc', '                pass  # BP plc'),
    ('a unit after a number read as the figure\'s', '            unit = "" if statement else "?"  # "+200 bp"', '            pass  # "+200 bp"'),
    ('section-row walk passes unit-less section rows', '            out |= percent_units(cs[0], statement=True)\n            break', '            out |= percent_units(cs[0], statement=True)\n            if out:\n                break'),
    ('any mention around the table is a unit statement', '        if unit and statement and prev not in ("in", "(", "["):', '        if False:'),
    ('model scale span sets a percent unit', '    if sp["kind"] == "PERCENT" and fields["scale"] and not has_percent(fields["scale"]):', '    if sp["kind"] == "PERCENT" and fields["scale"]:\n        pct_ctx |= percent_units(fields["scale"]) - {"?"}\n    if sp["kind"] == "PERCENT" and fields["scale"] and not has_percent(fields["scale"]):'),
    ('"in bp", "2026 bp" and "Spread BPS" read as units', '(t == "bps" and (len(toks) == 1 or prev in ("in", ",", "/") or (i > 0 and _is_year(toks[i - 1])))))', '(t == lt and (len(toks) == 1 or prev in ("in", ",", "/") or (i > 0 and _is_year(toks[i - 1])))))'),
    ('acronyms BP/BPS read as units', '            unit = "bp" if definite else ("" if statement else "?")', '            unit = "bp"'),
    ('percent label brackets hide AMOUNT rows', '(kind == "PERCENT" and (lower(t[1]) in PERCENT_WORDS', '(True and (lower(t[1]) in PERCENT_WORDS'),
    ('notes with a figure of their own read as unit statements', 'len(lines[j]) <= 160 and amount_like(lines[j], dates=False) == 0:', 'len(lines[j]) <= 160:'),
    ('precision rounded away', '        if mantissa % d:\n            return "A_PRECISION", 0', '        if False:\n            return "A_PRECISION", 0'),
    ('no upper bound', '    if v > MAX_MINOR:\n        return "A_TOO_LARGE", 0', '    if False:\n        return "A_TOO_LARGE", 0'),
    ('JPY with two decimals', '"JPY": 0, "KRW": 0', '"JPY": 2, "KRW": 0'),
    ("'$' means USD", '"$": DOLLARS, "dollar": DOLLARS', '"$": ("USD",), "dollar": DOLLARS'),
    ('currency conflict ignored', '    if not cand:\n        return "A_CURRENCY_CONFLICT", ""', '    if not cand:\n        return "", fixed or "EUR"'),
    ('ambiguous currency resolved by sorting', '    if len(cand) > 1:\n        return "A_CURRENCY_AMBIGUOUS", ""', '    if False:\n        return "A_CURRENCY_AMBIGUOUS", ""'),
    ('no currency defaults to EUR', '        return ("", fixed) if fixed else ("A_NO_CURRENCY", "")', '        return ("", fixed or "EUR")'),
    ('entity not checked', '    if find_bounded(page_low, lower(norm_span(sp["entity"]))) < 0:\n        return result_abstain("U_WRONG_PAGE")', '    if False:\n        return result_abstain("U_WRONG_PAGE")'),
    ('found flag not required', '    if found is not True:\n        return result_abstain("A_NOT_FOUND")', '    if False:\n        return result_abstain("A_NOT_FOUND")'),
    ('row label by containment', '        if n and n in variants:', '        if n and any(n in v for v in variants):'),
    ('colspan header not inherited', '        if k < len(cs) and cs[k]:\n            return cs[k]\n        k -= 1', '        if k < len(cs) and cs[k]:\n            return cs[k]\n        break'),
    ('conflicting headings allowed', '        if len(gov) > 1:\n            return result_abstain("A_SCALE_CONFLICT")', '        if False:\n            return result_abstain("A_SCALE_CONFLICT")'),
    ("'except' headings applied", '        if gov and exception:\n            return result_abstain("A_SCALE_EXCEPTION")', '        if False:\n            return result_abstain("A_SCALE_EXCEPTION")'),
    ('fixed scale vs inline not compared', '        if p["scale"] is not None and p["scale"] != scale:\n            return result_abstain("A_SCALE_CONFLICT")', '        if False:\n            return result_abstain("A_SCALE_CONFLICT")'),
    ("a number's own suffix counts as a heading", '        if kind != "WORD" or after_num:\n            continue', '        if kind != "WORD":\n            continue'),
    ('validator accepts errors', '        if not isinstance(leader_result, gl.vm.Return):\n            return False\n        try:\n            leader = _check(', '        if not isinstance(leader_result, gl.vm.Return):\n            return True\n        try:\n            leader = _check('),
    ('evidence hash not checked', '    if r.get("evidence_sha256") != sha(_canon(ev)):\n        raise ValueError("evidence hash")', '    if False:\n        raise ValueError("evidence hash")'),
    ('OK currency not checked', '            if cur not in MINOR or exp != MINOR[cur]:\n                raise ValueError("bad currency")', '            if False:\n                raise ValueError("bad currency")'),
    ('abstain zeros not checked', '        if kind or cur or exp != 0 or v != 0 or reason not in REASON_CLASS or REASON_CLASS[reason] != rc:', '        if reason not in REASON_CLASS:'),
    ('minor units leading zeros allowed', '    return d.isdigit() and (d == "0" or d[0] != "0") and v != "-0"', '    return d.isdigit()'),
    ('evidence length not checked', '    if len(ev["quote"]) > MAX_QUOTE or any(len(ev[k]) > MAX_SPAN for k in ev if k != "quote"):', '    if False:'),
    ('wrong page still asks the model', '        return _pack(result_abstain("U_WRONG_PAGE"), EMPTY_EVIDENCE, page_sha)', '        pass'),
    ('non-200 pages read', '            if int(resp.status) != 200:\n                return [], "U_FETCH"\n            html = resp.body or b""', '            html = resp.body or b""'),
    ('raw HTML uncapped', '    if len(html) > MAX_HTML:\n        return [], "U_TOO_LONG"', '    if False:\n        return [], "U_TOO_LONG"'),
    ('prompt not fenced', '{PAGE_BEGIN.format(tag=tag)}\n{text}\n{PAGE_END.format(tag=tag)}', '{text}'),
    ('OK re-read before expiry', '            if now < cur["expires_at"]:\n                return f"the reading is OK until', '            if False:\n                return f"the reading is OK until'),
    ('OK without expiry re-readable', '            if not cur["expires_at"]:\n                return "the reading is OK and does not expire"', '            if False:\n                return "the reading is OK and does not expire"'),
    ('abstentions expire', '"expires_at": now + age * 60 if (age and r["status"] == "OK") else 0', '"expires_at": now + age * 60 if age else 0'),
    ('expiry in seconds not minutes', '"expires_at": now + age * 60 if (age and r["status"] == "OK") else 0', '"expires_at": now + age if (age and r["status"] == "OK") else 0'),
    ('clock may run backwards', '        now = max(int(self.clock), _to_seconds(gl.message_raw["datetime"]))', '        now = _to_seconds(gl.message_raw["datetime"])'),
    ('private hosts allowed', '    if _is_private_host(_host_of(url)):\n        return "the url must be on a public host name"', '    if False:\n        return "the url must be on a public host name"'),
    ('http allowed', '    if not url.startswith("https://"):', '    if not url.startswith("http"):'),
    ('unknown spec keys allowed', '    if extra:\n        return None, f"unknown spec key', '    if False:\n        return None, f"unknown spec key'),
    ('any scale value allowed', '    if not (sc == "auto" or (isinstance(sc, int) and not isinstance(sc, bool) and sc in SCALES)):', '    if False:'),
    ('percent request with a currency', '    if out["kind"] == "PERCENT" and cur:', '    if False:'),
    ('requester text may hold braces', '    if any(c in t for c in "{}<>`�"):', '    if False:'),
    ('log not written on read', '        self._emit("READ", i, now, version=v["version"]', '        (lambda *a, **k: None)("READ", i, now, version=v["version"]'),
    ('tie broken by the requester despite another code on the page', '        if len(cand) > 1 and specific and (set(specific) & cand) - {fixed}:', '        if False:'),
    ('request currency trusted over the page', '        if fixed not in cand:\n            return "A_CURRENCY_MISMATCH", ""', '        if False:\n            return "A_CURRENCY_MISMATCH", ""'),
    ('page convention ignored', '        decimal = page_decimal(lines, list(range(a, b + 1)) if row else list(range(sa, sb + 1)))', '        decimal = "auto"'),
    ('one vote decides the convention', '    if votes["."] >= 3 and not against[","]:', '    if votes["."] >= 1 and not against[","]:'),
    ('votes against ignored', '    if votes[","] >= 3 and not against["."]:', '    if votes[","] >= 3:'),
    ('convention from the whole page', '        decimal = page_decimal(lines, list(range(a, b + 1)) if row else list(range(sa, sb + 1)))', '        decimal = page_decimal(lines, list(range(len(lines))))'),
    ('section ignored', '    region = scope(lines, sp["section"])', '    region = list(range(len(lines)))'),
    ('unknown section allowed', '    if region is None:\n        return result_abstain("A_SECTION")\n    names', '    if region is None:\n        region = []\n    names'),
    ('label by containment', '        if n and n in variants:', '        if n and any(n in v for v in variants):'),
    ('injected rows on labelled lines allowed', '    if any(any(find_bounded(lower(lines[j]), w) >= 0 for w in AI_WORDS) for j in labelled):', '    if False:'),
    ('period filter off', '                 ("A_PERIOD", lambda c: not sp["period"] or find_bounded(lower(" ".join(c[2])), lower(norm_span(sp["period"]))) >= 0),', '                 ("A_PERIOD", lambda c: True),'),
    ('must_include filter off', '            steps.append(("A_MUST_INCLUDE", lambda c, w=w: find_bounded(lower(" ".join(c[2])), lower(norm_span(w))) >= 0))', '            pass'),
    ('must_exclude filter off', '            steps.append(("A_MUST_EXCLUDE", lambda c, w=w: find_bounded(lower(" ".join(c[2])), lower(norm_span(w))) < 0))', '            pass'),
    ('currency filter off', '            steps.append(("A_CURRENCY_MISMATCH", lambda c: all(sp["currency"] in s for x in c[2] for s in currency_sets(x))))', '            pass'),
    ('first candidate taken', '        if len(stage) > 1:\n            return result_abstain("A_CANDIDATES")', '        if False:\n            return result_abstain("A_CANDIDATES")'),
    ('column path from the wrong column', 'for x in (cell_at(cells(lines[i]), idx) for i in range(a, j) if not data_row', 'for x in (cell_at(cells(lines[i]), 1) for i in range(a, j) if not data_row'),
    ('column path includes rows below', 'for i in range(a, j) if not data_row(lines[i])) if x]', 'for i in range(a, _b + 1) if not data_row(lines[i])) if x]'),
    ('cell with two numbers accepted', '        if len(num_tokens(cell)) != 1:\n            return result_abstain("A_VALUE_CELL")', '        if False:\n            return result_abstain("A_VALUE_CELL")'),
    ('lookalike cell accepted', '        if any(ch.isdigit() and ch not in DIGITS for ch in cell):\n            return result_abstain("A_LOOKALIKE_DIGITS")', '        if False:\n            return result_abstain("A_LOOKALIKE_DIGITS")'),
    ('model need not confirm the cell', '        if "".join(c for c in fields["value"] if c in DIGITS) != "".join(c for c in strip_footnote_marks(cell) if c in DIGITS):', '        if False:'),
    ('footnote digits counted in the cell', '"".join(c for c in strip_footnote_marks(cell) if c in DIGITS)', '"".join(c for c in cell if c in DIGITS)'),
    ('years counted as amounts', '        if t.isdigit() and len(t) == 4 and 1900 <= int(t) <= 2099:\n            continue', '        if False:\n            continue'),
    ('sign words ignored', '        if find_bounded(sign_text, w) >= 0:\n            return result_abstain("A_SIGN_WORD")', '        if False:\n            return result_abstain("A_SIGN_WORD")'),
    ('scope runs past the previous table', '    while j >= 0 and not lines[j].startswith("# ") and not is_row(lines[j]):', '    while j >= 0 and not lines[j].startswith("# "):'),
    ("next table's caption counted", '        if j + 1 < len(lines) and is_row(lines[j + 1]):\n            break', '        if False:\n            break'),
    ('no page-wide default', '    if not governing:\n        # a page-wide note:', '    if False:\n        # a page-wide note:'),
    ('inline scale may contradict the table', '    if row and p["scale"] is not None and sp["scale"] == "auto" and any(g != p["scale"] for g in governing):', '    if False:'),
    ("'except' applied to per-share rows", '    if exception and not any(find_bounded(lower(label_cell or matched), w) >= 0 for w in PER_SHARE_WORDS):', '    if exception:'),
    ('model scale span unchecked', '        if model_scale and (not gov or gov[0] != model_scales[0]):\n            return result_abstain("A_SCALE_CONFLICT")', '        if False:\n            return result_abstain("A_SCALE_CONFLICT")'),
    ('narrative near the table counted', '            if is_row(lines[j]) or j in gov_lines or (j == a - 1 and len(lines[j]) <= 80) or any(ph in lower(lines[j]) for ph in CURRENCY_PHRASES):', '            if True:'),
    ('caption currency ignored', '            if is_row(lines[j]) or j in gov_lines or (j == a - 1 and len(lines[j]) <= 80) or any(ph in lower(lines[j]) for ph in CURRENCY_PHRASES):', '            if is_row(lines[j]) or j in gov_lines or any(ph in lower(lines[j]) for ph in CURRENCY_PHRASES):'),
    ('phrase line without a currency stops the search', '        if any(ph in lower(t) for t in ts for ph in CURRENCY_PHRASES) and any(currency_sets(t) for t in ts):', '        if any(ph in lower(t) for t in ts for ph in CURRENCY_PHRASES):'),
    ('plural billions read as 10^9', '        elif lt in ("billions", "trillions") and core_i >= 0 and not before:', '        elif False:'),
    ('colour-only signs parsed', '    if CSS_SIGN in s:\n        r["reason"] = "A_CSS_SIGN"', '    if False:\n        r["reason"] = "A_CSS_SIGN"'),
    ('circled digits glued by NFKC', '    return unicodedata.category(ch) == "No" and d.startswith("<compat>")', '    return False'),
    ('validator accepts any reading', '        return _agree(mine, leader)', '        return True'),
    ('non-OK accepted against OK', '    if mine["status"] != "OK" and leader["status"] != "OK":', '    if mine["status"] != "OK" or leader["status"] != "OK":'),
    ('evidence check skipped', '        if not _evidence_holds(fetched, spec, leader):\n            return False', '        pass'),
    ('evidence check trusts the leader', '    return canonical(verify(lines, ans, spec)) == _tuple(leader)', '    return True'),
    ('anyone may read a restricted request', '        if readers and me != req["by"] and me not in readers:', '        if False:'),
    ('no cooldown for abstentions', '        if now < st["last_read_at"] + wait:', '        if False:'),
    ('cooldown does not grow', '        wait = min(MAX_RETRY_SECONDS, RETRY_SECONDS * 2 ** max(0, st["streak"] - 1))', '        wait = RETRY_SECONDS'),
    ('abstentions uncapped', '        if st["reads"] >= MAX_READS:', '        if False:'),
    ('OK refreshes counted', '        if r["status"] == "OK":\n            st["streak"] = 0', '        if r["status"] == "OK":\n            st["reads"] += 1\n            st["streak"] = 0'),
    ("another data row's label governs scale", '            if j != q and data_row(lines[j]):\n                return []', '            if False:\n                return []'),
    ('data rows in the column path', 'for i in range(a, j) if not data_row(lines[i])) if x]', 'for i in range(a, j)) if x]'),
    ('number words make a header a data row', '    return is_row(line) and any(amount_like(c, words=False) > 0 for c in cells(line)[1:])', '    return is_row(line) and any(amount_like(c) > 0 for c in cells(line)[1:])'),
    ('forecast and quarter columns are candidates', '        steps = [("A_NO_CANDIDATE", lambda c: not qualified(" ".join(c[2]), sp["must_include"])),', '        steps = [("A_NO_CANDIDATE", lambda c: True),'),
    ('a part row beside a total accepted', '                return result_abstain("A_CANDIDATES")  # this row is a part; the table also has the total', '                pass'),
    ('model spans from any line', '            fields[k] = ""', '            pass'),
    ('thousands markers count as amounts', '            continue  # "£000", "€\'000", "000s", "(000)": a thousands marker, not an amount', '            pass'),
    ('dates make a note narrative', '        if (j < a or j > b) and not is_row(lines[j]) and len(lines[j]) <= 160 and amount_like(lines[j], dates=False) == 0:', '        if (j < a or j > b) and not is_row(lines[j]) and len(lines[j]) <= 160 and amount_like(lines[j]) == 0:'),
    ('dates not heading-like', '    if date_token_indexes(toks):\n        return True', '    if False:\n        return True'),
    ('years not heading-like', '        if kind == "NUM" and _is_year(toks[i]):\n            return True', '        if False:\n            return True'),
    ('month names not heading-like', '        if kind == "WORD" and (lt[:3] in MONTH3 and len(lt) in (3, 4) or lt[:3] in MONTH3 and lt in MONTHS_FULL):', '        if False:'),
    ('own headings with a mark do not end the check', '    lo = min(own) + 1 if own and marked else a', '    lo = a'),
    ('own headings end the check whatever they say', '    lo = min(own) + 1 if own and marked else a', '    lo = min(own) + 1 if own else a'),
    ('title rows not read', '                out.append((cj[0], False))\n            continue', '                pass\n            continue'),
    ('every section row read as a title', '            if j < first and (all(k < first for k in sections) or (len(before) > 1 and j == before[0])):', '            if True:'),
    ('a dashes row label read', '            out.append((c, False))  # its label names another figure', '            out += [(c, False), (cj[0], False)]  # its label names another figure'),
    ('odd heading rows not read', '        elif kind == "heading" or heading_like(c):\n            out += [(c, False), (cj[0], False)]', '        elif kind == "heading":\n            out += [(c, False), (cj[0], False)]'),
    ('odd heading row label not read', '        elif kind == "heading" or heading_like(c):\n            out += [(c, False), (cj[0], False)]', '        elif kind == "heading" or heading_like(c):\n            out += [(c, False)]'),
    ('note rows below not read', '            out.append((cj[0], True))  # a note row', '            pass  # a note row'),
    ('only the nearest heading', '        if lines[j].startswith("# "):\n            out.append(lines[j])\n    if not out:', '        if lines[j].startswith("# "):\n            out.append(lines[j])\n            break\n    if not out:'),
    ('no heading beyond a table', '    if not out:\n        for j in range(a - 1, -1, -1):', '    if False:\n        for j in range(a - 1, -1, -1):'),
    ('heading and row scale not checked', '            if hd and sorted(set(hd)) != sorted(set(governing or own_scale)) and not (find_bounded(lower(t), "except") >= 0 and per_share):', '            if False:'),
    ('heading except ignored', '        any(find_bounded(lower(t), "except") >= 0 and scale_declarations(t) for t in heads)', '        False'),
    ('heading and row currency not checked', '        for t in heads + [t for t, st in checks]:\n            extra += currency_sets(t)', '        for t in []:\n            extra += currency_sets(t)'),
    ('rows above not checked for units', '        stated |= percent_units(t, statement=st)', '        pass'),
    ('headings not checked for units', '        stated |= percent_units(t, statement=True)', '        pass'),
    ('amount kind not checked against the context', '        pct_ctx |= (stated | context_units(lines, q, a, b, idx, row, "")) - {"?"}', '        pass'),
    ('leading decimal mark split from its digits (".5" read as 5)', '        if ch in DIGITS or lead:  # ".5"', '        if ch in DIGITS:  # ".5"'),
    ('leading mark: other separators allowed after it', '        if len(seps) != 1 or not (core[0] == decimal', '        if not (core[0] == decimal'),
    ('leading comma read as a decimal on an unknown page', 'or (core[0] == "." and decimal == "auto")):', 'or (core[0] in ".," and decimal == "auto")):'),
    ('leading dot read as a decimal on a decimal-comma page', 'not (core[0] == decimal or (core[0] == "." and decimal == "auto"))', 'not (core[0] in ".," or (core[0] == "." and decimal == "auto"))'),
    # strict mode (18 Dec 2026)
    ('strict: prose read again', '        return result_abstain("A_PROSE")\n', '        return result_abstain("A_LABEL")\n'),
    ('strict: rowspan not marked', '                self._sink("[rowspan] ")', '                pass'),
    ('strict: a line break in a cell joins digits', '                text += " [br] " + x', '                text += " " + x'),
    ('strict: table shape not checked', '            return result_abstain("A_TABLE_SHAPE")  # a cell spanning rows', '            pass  # a cell spanning rows'),
    ('strict: any value cell is plain', '    if not plain_value(value):\n        return result_abstain("A_NOT_PLAIN")', '    if False:\n        return result_abstain("A_NOT_PLAIN")'),
    ('strict: spaced leading sign allowed', '    if i < n and (toks[i][1] in MINUS or toks[i][1] == "+"):\n        if i + 1 >= n or not glued(toks[i], toks[i + 1]):', '    if i < n and (toks[i][1] in MINUS or toks[i][1] == "+"):\n        if i + 1 >= n:'),
    ('strict: spaced scale suffix allowed', 'if i < n and toks[i][0] == "WORD" and glued(num, toks[i]) and lower(toks[i][1]) in ("m", "bn", "k", "mn", "b", "mio", "mio."):', 'if i < n and toks[i][0] == "WORD" and near(num, toks[i]) and lower(toks[i][1]) in ("m", "bn", "k", "mn", "b", "mio", "mio."):'),
    ('strict: trailing words allowed in a cell', '    if i != n or signs > 1 or cur > 1:', '    if signs > 1 or cur > 1:'),
    ('strict: two currencies allowed', '    if i != n or signs > 1 or cur > 1:', '    if i != n or signs > 1:'),
    ('strict: sign inside brackets allowed', '    if signs and tokens(s)[0][1] == "(":\n        return False', '    if False:\n        return False'),
    ('strict: a dot glued to a word read as a decimal', '        return False  # "EUR.5", "No.5"', '        pass'),
    ('strict: footnote letter kept as text', '        toks = toks[:-3]  # "12,345 (a)"', '        toks = toks  # "12,345 (a)"'),
    ('strict: governing texts not checked', '        why = strict_problem(t)\n        if why:', '        why = ""\n        if why:'),
    ('strict: denied scale words allowed', '        if lt in SCALE_DENY:\n            return "A_SCALE_AMBIGUOUS"', '        if False:\n            return "A_SCALE_AMBIGUOUS"'),
    ('strict: CJK scale characters allowed', '    if any(c in text for c in SCALE_DENY_CHARS):', '    if False:'),
    ('strict: sub-units allowed', '        if lt in SUBUNIT_WORDS and not', '        if False and lt in SUBUNIT_WORDS and not'),
    ('strict: "per cent" read as a sub-unit', 'and not (lt in ("cent", "cents") and prev is not None and lows[i - 1] == "per"):', ':'),
    ('strict: "(p)" allowed', '            return "A_CURRENCY_AMBIGUOUS"  # "(p)", "12p": pence', '            pass'),
    ('strict: "x 1,000" allowed', '                    return "A_SCALE_AMBIGUOUS"  # "x 1,000", "x € 1.000"', '                    pass'),
    ('strict: every scale word clean', '        if prev is not None and (_is_currency_tok(prev) or lows[i - 1] in ("in", "en", "em", "(", "[")):\n            continue\n        return "A_SCALE_AMBIGUOUS"', '        continue'),
    ('strict: a short text never clean', '    if short:\n        return ""', '    if False:\n        return ""'),
    ('strict: bp and % together allowed', '        if len(named) > 1:\n            return result_abstain("A_UNIT_CONFLICT")', '        if False:\n            return result_abstain("A_UNIT_CONFLICT")'),
    ('strict: lower-case bp not a mention', '        elif lt in ("bp", "bps", "bp.", "bpts", "bip") and t != "BP":', '        elif t in ("BPS",):'),
    ('strict: notes not checked for units', '        around += [t for t, st in checks] + [lines[j] for j in scale_scope(lines, a, b, idx) if not is_row(lines[j])]', '        around += [t for t, st in checks]'),
    ('strict: corner not checked for units', '        around = [value, label_cell, fields["scale"]] + list(col_path) + [cells(lines[j])[0] for j in own] + heads', '        around = [value, label_cell, fields["scale"]] + list(col_path) + heads'),
    ('strict: dates vote', '            continue  # "31.12.", "1.1.–31.12.", "10.30h": a date or a time, not a decimal', '            pass'),
    ('strict: short numbers set the convention', '        if len(whole) < 3 and not weak:\n            continue', '        if False:\n            continue'),
    ('strict: weak votes ignored', '            against[k] += w[k]', '            against[k] += d[k]'),
    ('strict: estimate year columns read', '                return True  # "2026E", "FY2026e", "2026F"', '                pass'),
    ('strict: YTD columns read', '"ytd", "ltm", "ttm",', '"ltm", "ttm",'),
    # strict mode 2 (steward simulation 2, 18 Dec 2026)
    ('strict2: closed vocabulary not checked', '        why = unit_vocab_problem(t, cell=t in cellish)\n        if why:', '        why = ""\n        if why:'),
    ('strict2: unknown unit word allowed', '            if not cell and lt in NARRATIVE_OK:\n                continue\n            return "A_SCALE_AMBIGUOUS"', '            if not cell and lt in NARRATIVE_OK:\n                continue\n            continue'),
    ('strict2: numbers in a unit text allowed', '                return "A_SCALE_AMBIGUOUS"  # "in EUR 1,000", "x € 1 million", "€/000"', '                continue'),
    ('strict2: scale word without a statement allowed', '                return "A_SCALE_AMBIGUOUS"  # a scale word that is not stated as a scale ("(m)", "000\'s")', '                continue'),
    ('strict2: "(c)" label allowed', '            return "A_CURRENCY_AMBIGUOUS"  # "Basic EPS (c)", "Dividend (p)": cents, pence', '            pass'),
    ('strict2: unit line under the table ignored', '        if any(unit_statement(lines[j]) for j in below):\n            return result_abstain("A_SCALE_AMBIGUOUS")', '        if False:\n            return result_abstain("A_SCALE_AMBIGUOUS")'),
    ('strict2: line between two tables read', '        if up and min(up) - 1 >= 0 and is_row(lines[min(up) - 1]) and any(unit_statement(lines[j]) for j in up):', '        if False:'),
    ('strict2: panels in a table read', '            return result_abstain("A_TABLE_SHAPE")\n    if row and p["scale"] is not None', '            pass\n    if row and p["scale"] is not None'),
    ('strict2: per-share rows under a table scale read', '        if per_ish and not (exception and clear_per):\n            return result_abstain("A_SCALE_EXCEPTION")', '        if False:\n            return result_abstain("A_SCALE_EXCEPTION")'),
    ('strict2: "dividend" not per-share-ish', '"basic", "diluted", "dividend", "dividends", "ads", "adr",\n', '"basic", "diluted", "ads", "adr",\n'),
    ('strict2: own-scale exemption for any per-share row', '        if own_label and not clear_per and sorted(set(own_label)) == sorted(set(g for g in governing)) and \\\n                not any(', '        if own_label and not clear_per and sorted(set(own_label)) == sorted(set(g for g in governing)) and \\\n                True or not any('),
    ('strict2: label currency without scale read', '        if currency_sets(label_cell) and not scale_declarations(label_cell):\n            return result_abstain("A_SCALE_CONFLICT")', '        if False:\n            return result_abstain("A_SCALE_CONFLICT")'),
    ('strict2: page-wide note under a table', '                    not any(is_row(lines[i]) for i in range(0, j)):', '                    True:'),
    ('strict2: period heading not checked', 'not sp["period"] or period_plain(', 'not sp["period"] or True or period_plain('),
    ('strict2: "as reported" read as a period word', '        if lt in PERIOD_WORDS or lt in ("in", "000s", "s")', '        if lt in PERIOD_WORDS or lt in ("in", "000s", "s", "as", "reported")'),
    ('strict2: page-wide note without "all amounts"', 'if ds and any(ph in lower(lines[j]) for ph in ("all amounts", "all figures", "unless otherwise")) and \\', 'if ds and \\'),
    ('strict2: text cells in the figure row allowed', 'lower(c.strip()) not in NIL_WORDS + ("nm", "n/m", "n.m."):\n                return result_abstain("A_TABLE_SHAPE")', 'lower(c.strip()) not in NIL_WORDS + ("nm", "n/m", "n.m."):\n                pass'),
    ('strict2: other column units in a heading row allowed', '                if k not in (0, idx) and c.strip() and units_of(c) != here and unitish(c):\n                    return result_abstain("A_TABLE_SHAPE")', '                if False:\n                    return result_abstain("A_TABLE_SHAPE")'),
    ('strict2: "audit" read as AUD', 'and t[3:].isalpha() and \\\n                (lower(t[3:]) in SCALE_ABBREV or lower(t[3:]) in SCALE_WORDS or lower(t[3:]) in UNIT_LETTERS):', 'and t[3:].isalpha() and \\\n                True:'),
    ('strict2: a scale stated elsewhere carried as units', 'not any(unit_statement(lines[j]) for j in sc if not is_row(lines[j])) and any(', 'not any(unit_statement(lines[j]) for j in sc if not is_row(lines[j])) and False and any('),
    ('strict2: a scale stated elsewhere blocks a table with its own unit line', 'not any(unit_statement(lines[j]) for j in sc if not is_row(lines[j])) and any(', 'any('),
    ('strict2: narrative lines treated as unit statements', '        if t in lines_around and t not in cellish and not unit_statement(t):\n            continue', '        if t in lines_around and t not in cellish and not unitish(t):\n            continue'),
]

GATE = "contracts/examples/covenant_gate.py"
GATE_MUTANTS = [
    ('gate pays below the threshold', 'elif _minor(v["minor_units"]) >= int(g["threshold_minor"]):', 'elif _minor(v["minor_units"]) >= int(g["threshold_minor"]) - 1:'),
    ('gate ignores currency', '        elif v.get("currency") != g["currency"]:\n            problem', '        elif False:\n            problem'),
    ('gate ignores expiry', '        elif v.get("expires_at") and now >= int(v["expires_at"]):\n            problem', '        elif False:\n            problem'),
    ('gate accepts readings made before it opened', '        elif int(v.get("read_at") or 0) < g["opened_at"]:', '        elif False:'),
    ('gate pays on an abstention', '        if v.get("status") != "OK":\n            problem', '        if False:\n            problem'),
    ('gate does not pin the spec', '        if not isinstance(spec_sha256, str) or v.get("spec_sha256") != spec_sha256.lower():', '        if False:'),
    ('gate refunds before the deadline', '            if not late:\n                raise', '            if False:\n                raise'),
    ('gate accepts final readings', '        if v.get("status") == "OK" and not v.get("expires_at"):', '        if False:'),
    ('gate accepts payees that cannot read', '        if readers and payee.lower() not in readers and payee.lower() != v.get("requested_by"):', '        if False:'),
    ('gate pays the funder on success', '            outcome, to = "PAID", g["payee"]', '            outcome, to = "PAID", g["funder"]'),
    ('gate accepts zero escrow', '        if amount <= 0:', '        if amount < 0:'),
    ('withdraw leaves the credit', '        self.credits[me.lower()] = u256(0)', '        pass'),
]


def run(i, label, src, old, new, tmp, env, var="FL_CONTRACT", tests=None):
    path = tmp / f"mutant_{i:03d}.py"
    path.write_text(src.replace(old, new))
    r = subprocess.run([str(ROOT / ".venv" / "bin" / "python"), "-m", "pytest", *(tests or TESTS), "-q", "-x", "-p", "no:cacheprovider"],
                       cwd=ROOT, env={**env, var: str(path)}, capture_output=True, text=True)
    return i, label, r.returncode != 0


def main() -> int:
    args = sys.argv[1:]
    jobs = int(args[args.index("--jobs") + 1]) if "--jobs" in args else 2
    only = [a for a in args if a.isdigit() and (args.index(a) == 0 or args[args.index(a) - 1] != "--jobs")]
    src = (ROOT / SRC).read_text()
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    tmp = Path(tempfile.mkdtemp(prefix="fl-mutants-"))
    todo = []
    for i, (label, old, new) in enumerate(MUTANTS, 1):
        if only and str(i) not in only:
            continue
        n = src.count(old)
        if n != 1:
            print(f"SETUP ERROR  {i} {label}: pattern found {n} times")
            return 2
        todo.append((i, label, old, new))
    gsrc = (ROOT / GATE).read_text()
    gtodo = [(k, label, o, n) for k, (label, o, n) in enumerate(GATE_MUTANTS, len(MUTANTS) + 1) if not only or str(k) in only]
    for k, label, o, n in gtodo:
        if gsrc.count(o) != 1:
            print(f"SETUP ERROR  {k} {label}: pattern found {gsrc.count(o)} times")
            return 2
    lines = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = [ex.submit(run, i, label, src, old, new, tmp, env) for i, label, old, new in todo]
        futs += [ex.submit(run, k, "CovenantGate: " + label, gsrc, o, n, tmp, env, "FL_GATE", ["tests/direct/test_consumer.py"]) for k, label, o, n in gtodo]
        for f in futs:
            i, label, ok = f.result()
            line = f"{'caught ' if ok else 'MISSED '} {i:3d} {label}"
            print(line, flush=True)
            lines.append((ok, line))
    caught = sum(1 for ok, _l in lines if ok)
    missed = [l for ok, l in lines if not ok]
    summary = f"{caught} of {len(lines)} mutants caught (equivalent mutants removed from the list: 5. 'column currencies ignored': the column path's rows are always inside the scope rows that are read anyway; under strict mode (18 Dec 2026), 'value's own suffix read as a heading': a plain value cell's suffix is glued to its number, so it is never a scale or currency statement; 'odd value cells read fully': a PERCENT reading checks every mark around it by mention, and for an AMOUNT an odd cell's unit reaches the result through its column path either way; 'rows of dashes read as section rows': for an AMOUNT the rows above the figure that read as headings are checked anyway (DESIGN 6.2.2), so where the section-row walk stops makes no difference; under strict mode 2, 'foreign script in a unit allowed': a word in another script is never in the closed unit vocabulary, so it abstains either way)" + (": missed " + "; ".join(m.split(None, 2)[2] for m in missed) if missed else "")
    print(summary)
    if not only:
        (ROOT / "examples").mkdir(exist_ok=True)
        (ROOT / "examples" / "mutation-result.txt").write_text("\n".join(l for _o, l in lines) + "\n" + summary + "\n")
    return 0 if caught == len(lines) else 1


if __name__ == "__main__":
    sys.exit(main())
