#!/usr/bin/env python3
"""Mutation check (adapted from Brilliant Nodes' MAC Desk tools/mutate.py): break
contracts/figurelock.py on purpose, one change at a time, and confirm that the direct tests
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
TESTS = ["tests/direct/test_parse.py", "tests/direct/test_clean.py", "tests/direct/test_verify.py", "tests/direct/test_consensus.py",
         "tests/direct/test_contract.py", "tests/direct/test_traps.py", "tests/direct/test_consumer.py", "tests/direct/test_build.py",
         "tests/direct/test_eval_contracts.py"]

MUTANTS = [
    # ---- page cleaning
    ("superscripts folded by NFKC (no '^' marker)", '            out.append("^" + unicodedata.normalize("NFKC", "".join(run)))\n            run = []',
     '            out.append(unicodedata.normalize("NFKC", "".join(run)))\n            run = []'),
    ("direction controls stripped instead of made visible", '        t = t.replace(b, "\ufffd")', '        t = t.replace(b, "")'),
    ("zero-width characters kept", "    for z in ZERO_WIDTH:\n        t = t.replace(z, \"\")", "    for z in ():\n        t = t.replace(z, \"\")"),
    ("no NFKC", '    t = unicodedata.normalize("NFKC", "".join(out))', '    t = "".join(out)'),
    ("hidden elements kept", '        if tag in SKIP_TAGS or (hidden and tag not in VOID_TAGS):', "        if tag in SKIP_TAGS:"),
    ("script and style kept", '        if tag in SKIP_TAGS or (hidden and tag not in VOID_TAGS):', "        if hidden and tag not in VOID_TAGS:"),
    ("colspan ignored", '        for _ in range(self.colspan - 1):\n            self.row.append("")', '        for _ in range(0):\n            self.row.append("")'),
    ("<sup> not marked", '                    self._sink("^" + inner)', '                    self._sink(inner)'),
    ("a literal pipe can fake a cell", '        self._sink(data.replace("|", "¦"))', "        self._sink(data)"),
    ("headings not marked", '            self._sink("# ")\n            return', "            return"),
    ("page size uncapped", "            if total > PAGE_CHARS:\n                return [], True", "            if False:\n                return [], True"),
    ("fence can be imitated", '    while "==" in s:\n        s = s.replace("==", "=")\n    return s', "    return s"),
    # ---- parse_amount
    ("non-ASCII digits accepted", '        if ch.isdigit() and ch not in DIGITS:\n            r["reason"] = "A_LOOKALIKE_DIGITS"', '        if False:\n            r["reason"] = "A_LOOKALIKE_DIGITS"'),
    ("ambiguous separator read as a decimal", '    if len(frac) == 3 and 1 <= len(whole) <= 3 and whole[0] != "0":\n        return "A_SEPARATOR_AMBIGUOUS", 0, 0',
     '    if False:\n        return "A_SEPARATOR_AMBIGUOUS", 0, 0'),
    ("leading-zero group allowed", 'if not groups or not 1 <= len(groups[0]) <= 3 or (len(groups) > 1 and groups[0] == "0"):',
     "if not groups or not 1 <= len(groups[0]) <= 3:"),
    ("group sizes not checked", "    return all(len(g) == 3 for g in groups[1:])", "    return True"),
    ("auto: decimal mark may repeat", '        if dec not in (".", ",") or core.count(dec) != 1:', '        if dec not in (".", ","):'),
    ("fixed decimal: decimal mark used as group", "            if len(set(gs)) > 1 or gs[0] == decimal:", "            if len(set(gs)) > 1:"),
    ("brackets not negative", '    r["neg"] = bool(neg_marks or open_p)', '    r["neg"] = bool(neg_marks)'),
    ("minus signs not negative", '    r["neg"] = bool(neg_marks or open_p)', '    r["neg"] = bool(open_p)'),
    ("double sign allowed", '    if neg_marks + (1 if open_p else 0) > 1 or (neg_marks and plus) or plus > 1 or open_p != close_p or open_p > 1:',
     '    if open_p != close_p or open_p > 1:'),
    ("trailing minus ignored", "                if before or (i == core_i + 1 and a == toks[core_i][3]):\n                    neg_marks += 1",
     "                if before:\n                    neg_marks += 1"),
    ("em dash read as minus", '            elif t in EMDASH:\n                r["reason"] = "A_BAD_SIGN"', '            elif t in EMDASH:\n                neg_marks += 1'),
    ("nil dash read as a number", '    if lower(s.strip(" .")) in NIL_WORDS or s.strip() in EMDASH:', "    if False:"),
    ("approximations accepted", '        if lt in APPROX_WORDS:\n            r["reason"] = "A_APPROXIMATE"\n            return r', '        if False:\n            r["reason"] = "A_APPROXIMATE"\n            return r'),
    ("two numbers in one value accepted", '    if len(nums) > 1:\n        r["reason"] = "A_UNPARSEABLE"', '    if False:\n        r["reason"] = "A_UNPARSEABLE"'),
    ("unknown words ignored", '        else:\n            r["reason"] = "A_UNPARSEABLE"\n            return r\n        i += 1\n    if neg_marks',
     '        else:\n            pass\n        i += 1\n    if neg_marks'),
    ("scale word thousand = 10^6", '"thousand": 3, "thousands": 3, "tsd": 3', '"thousand": 6, "thousands": 3, "tsd": 3'),
    ("bn = million", '"bn": 9, "bln": 9', '"bn": 6, "bln": 9'),
    ("letter k not a scale", 'SCALE_LETTERS = {"k": 3, "m": 6, "b": 9}', 'SCALE_LETTERS = {"m": 6, "b": 9}'),
    ("TEUR not thousands", '"teur": (3, "EUR")', '"teur": (6, "EUR")'),
    ("two scale words in a value allowed", '    if len(scales) > 1:\n        r["reason"] = "A_SCALE_CONFLICT"', '    if len(set(scales)) > 2:\n        r["reason"] = "A_SCALE_CONFLICT"'),
    ("footnote '(1)' stripped silently", '            return t, "A_FOOTNOTE_AMBIGUOUS"', '            return t, ""'),
    ("footnote symbols kept", "    for f in FOOTNOTE_SYMBOLS:\n        t = t.replace(f, \" \")", "    for f in ():\n        t = t.replace(f, \" \")"),
    ("number words: 'hundred' adds", "            current *= 100", "            current += 100"),
    ("number words: scales in any order", "            if current == 0 or BIG[w] >= last_big:", "            if current == 0:"),
    ("basis points read as percent", '        power = 2 if p["percent"] == "bp" else 4', "        power = 4"),
    ("percent accepted for an AMOUNT", '    if p["percent"] or percent_ctx:\n        return result_abstain("A_KIND")', '    if False:\n        return result_abstain("A_KIND")'),
    ("percent without a marker", '        if not (p["percent"] or percent_ctx):\n            return result_abstain("A_KIND")', '        if False:\n            return result_abstain("A_KIND")'),
    ("precision rounded away", '        if mantissa % d:\n            return "A_PRECISION", 0', '        if False:\n            return "A_PRECISION", 0'),
    ("no upper bound", '    if v > MAX_MINOR:\n        return "A_TOO_LARGE", 0', '    if False:\n        return "A_TOO_LARGE", 0'),
    ("JPY with two decimals", '"JPY": 0, "KRW": 0', '"JPY": 2, "KRW": 0'),
    ("'$' means USD", '"$": DOLLARS, "dollar": DOLLARS', '"$": ("USD",), "dollar": DOLLARS'),
    ("currency conflict ignored", '    if not cand:\n        return "A_CURRENCY_CONFLICT", ""', '    if not cand:\n        return "", fixed or "EUR"'),
    ("request currency trusted over the page", '        return ("", fixed) if fixed in cand else ("A_CURRENCY_MISMATCH", "")', '        return ("", fixed)'),
    ("ambiguous currency resolved by sorting", '    if len(cand) > 1:\n        return "A_CURRENCY_AMBIGUOUS", ""', '    if False:\n        return "A_CURRENCY_AMBIGUOUS", ""'),
    ("no currency defaults to EUR", '        return ("", fixed) if fixed else ("A_NO_CURRENCY", "")', '        return ("", fixed or "EUR")'),
    # ---- page convention
    ("page convention ignored", '    decimal = sp["decimal"] if sp["decimal"] in (".", ",") else infer_decimal(lines)', '    decimal = sp["decimal"]'),
    ("mixed page conventions resolved", '    if votes["."] and not votes[","]:\n        return "."', '    if votes["."] >= votes[","] and votes["."]:\n        return "."'),
    # ---- verify: spans and field
    ("entity not checked", '    if find_bounded(page_low, lower(norm_span(sp["entity"]))) < 0:\n        return result_abstain("U_WRONG_PAGE")',
     '    if False:\n        return result_abstain("U_WRONG_PAGE")'),
    ("found flag not required", "    if found is not True:\n        return result_abstain(\"A_NOT_FOUND\")", "    if False:\n        return result_abstain(\"A_NOT_FOUND\")"),
    ("quote need not be on the page", '    if total == 0:\n        return result_abstain("A_QUOTE_NOT_ON_PAGE")', '    if total == 0:\n        return result_ok("AMOUNT", 0, "EUR", 2)'),
    ("quote need not be unique", '    if total > 1:\n        return result_abstain("A_QUOTE_NOT_UNIQUE")', '    if False:\n        return result_abstain("A_QUOTE_NOT_UNIQUE")'),
    ("value may repeat in the quote", "    if count_occurrences(quote, value) != 1:", "    if count_occurrences(quote, value) < 1:"),
    ("fragments of a figure accepted", '    if partial_value(line, pos, value):\n        return result_abstain("A_VALUE_PARTIAL")', '    if False:\n        return result_abstain("A_VALUE_PARTIAL")'),
    ("glued sign or bracket not a fragment", "    if left and (left.isalnum() or left in GLUED_LEFT):", "    if left and left.isalnum():"),
    ("glued percent or bracket on the right not a fragment", "    if right and (right.isalnum() or right in GLUED_RIGHT):", "    if right and right.isalnum():"),
    ("digit group on the left not a fragment", '    if left in (",", ".", "\'", "\u2019") and left2.isdigit():', "    if False:"),
    ("lines addressed to models accepted", '    if any(find_bounded(ql0, w) >= 0 for w in AI_WORDS):', "    if False:"),
    ("other spans need not be on the page", '        if fields[k] and not any(fields[k] in ln for ln in lines):', "        if False:"),
    ("value may span cells", '        if "|" in value:\n            return result_abstain("A_VALUE_CELL")', '        if False:\n            return result_abstain("A_VALUE_CELL")'),
    ("value in the label cell", '        if idx == 0:\n            return result_abstain("A_VALUE_CELL")', '        if False:\n            return result_abstain("A_VALUE_CELL")'),
    ("row label not checked", "        if not matched:\n            return result_abstain(\"A_LABEL\")\n        a, b = _table_block(lines, q)",
     "        if False:\n            return result_abstain(\"A_LABEL\")\n        a, b = _table_block(lines, q)"),
    ("row label by containment", "        if n and n in variants:", "        if n and any(n in v for v in variants):"),
    ("prose label not checked", "        if not matched:\n            return result_abstain(\"A_LABEL\")\n    ctx", "        if False:\n            return result_abstain(\"A_LABEL\")\n    ctx"),
    ("duplicate rows allowed", '            if j != q and _label_matches(cells(lines[j])[0], [label_cell]):', "            if False:"),
    ("column span not checked", '        if fields["column"] and not any(fields["column"] in c for c in col_path):', "        if False:"),
    ("column path from the wrong column", "            cj = cell_at(cells(lines[j]), idx)", "            cj = cell_at(cells(lines[j]), 1)"),
    ("colspan header not inherited", "        if k < len(cs) and cs[k]:\n            return cs[k]\n        k -= 1", "        if k < len(cs) and cs[k]:\n            return cs[k]\n        break"),
    ("period not checked", '    if sp["period"] and find_bounded(ctx, lower(norm_span(sp["period"]))) < 0:', "    if False:"),
    ("section not checked", '        if find_bounded(head, lower(norm_span(sp["section"]))) < 0:\n            return result_abstain("A_SECTION")',
     '        if False:\n            return result_abstain("A_SECTION")'),
    ("must_include not checked", '        if find_bounded(ctx, lower(norm_span(w))) < 0:\n            return result_abstain("A_MUST_INCLUDE")', '        if False:\n            return result_abstain("A_MUST_INCLUDE")'),
    ("must_exclude not checked", '        if find_bounded(ctx, lower(norm_span(w))) >= 0:\n            return result_abstain("A_MUST_EXCLUDE")', '        if False:\n            return result_abstain("A_MUST_EXCLUDE")'),
    ("sign words ignored", '        if find_bounded(rest, w) >= 0:\n            return result_abstain("A_SIGN_WORD")', '        if False:\n            return result_abstain("A_SIGN_WORD")'),
    # ---- verify: scale and currency
    ("no binding scale heading", "        if ds:\n            governing += ds\n            gov_lines.append(j)\n            break", "        if ds:\n            break"),
    ("table-block scale statements ignored", "    if row:\n        for j in range(a, b + 1):\n            if j in gov_lines:", "    if False:\n        for j in range(a, b + 1):\n            if j in gov_lines:"),
    ("missing scale span allowed", '        elif gov:\n            return result_abstain("A_SCALE_UNSTATED")', '        elif gov:\n            scale = gov[0]'),
    ("model scale not compared", '            if not gov or gov[0] != model_scales[0]:\n                return result_abstain("A_SCALE_CONFLICT")', '            if not gov:\n                return result_abstain("A_SCALE_CONFLICT")'),
    ("conflicting headings allowed", '        if len(gov) > 1:\n            return result_abstain("A_SCALE_CONFLICT")', '        if False:\n            return result_abstain("A_SCALE_CONFLICT")'),
    ("'except' headings applied", '        if gov and exception:\n            return result_abstain("A_SCALE_EXCEPTION")', '        if False:\n            return result_abstain("A_SCALE_EXCEPTION")'),
    ("inline scale vs model scale not compared", '        if model_scale and (not model_scales or any(x != scale for x in model_scales)):', "        if False:"),
    ("fixed scale vs inline not compared", '        if p["scale"] is not None and p["scale"] != scale:\n            return result_abstain("A_SCALE_CONFLICT")', '        if False:\n            return result_abstain("A_SCALE_CONFLICT")'),
    ("a number's own suffix counts as a heading", "        if kind != \"WORD\" or after_num:\n            continue", "        if kind != \"WORD\":\n            continue"),
    ("value not blanked on its own line", "        if j == q:\n            ln = ln[:pos] + \" \" * len(value) + ln[pos + len(value):]", "        if False:\n            ln = ln[:pos] + \" \" * len(value) + ln[pos + len(value):]"),
    ("column currencies ignored", "            for c in col_path:\n                extra += currency_sets(c)", "            for c in []:\n                extra += currency_sets(c)"),
    ("currency phrase lines ignored", "            if any(ph in lower(t) for t in texts for ph in CURRENCY_PHRASES):", "            if False:"),
    ("value cell currency ignored", "            extra += currency_sets(cells(own)[idx])", "            pass"),
    # ---- the contract: consensus
    ("validator accepts any tuple", "        return _tuple(mine) == _tuple(leader)", "        return True"),
    ("validator compares status only", "        return _tuple(mine) == _tuple(leader)", '        return mine["status"] == leader["status"]'),
    ("evidence check skipped", "        if not _evidence_holds(url, spec, leader):\n            return False", "        pass"),
    ("evidence check trusts the leader", "    return canonical(r) == _tuple(leader)", "    return True"),
    ("validator accepts errors", "        if not isinstance(leader_result, gl.vm.Return):\n            return False\n        try:\n            leader = _check(",
     "        if not isinstance(leader_result, gl.vm.Return):\n            return True\n        try:\n            leader = _check("),
    ("evidence hash not checked", '    if r.get("evidence_sha256") != sha(_canon(ev)):\n        raise ValueError("evidence hash")', '    if False:\n        raise ValueError("evidence hash")'),
    ("OK currency not checked", '            if cur not in MINOR or exp != MINOR[cur]:\n                raise ValueError("bad currency")', '            if False:\n                raise ValueError("bad currency")'),
    ("abstain zeros not checked", "        if kind or cur or exp != 0 or v != 0 or reason not in REASON_CLASS or REASON_CLASS[reason] != rc:",
     "        if reason not in REASON_CLASS:"),
    ("minor units leading zeros allowed", "    return d.isdigit() and (d == \"0\" or d[0] != \"0\") and v != \"-0\"", "    return d.isdigit()"),
    ("evidence length not checked", '    if len(ev["quote"]) > MAX_QUOTE or any(len(ev[k]) > MAX_SPAN for k in ev if k != "quote"):', "    if False:"),
    ("wrong page still asks the model", '        return _pack(result_abstain("U_WRONG_PAGE"), EMPTY_EVIDENCE, page_sha)', "        pass"),
    ("non-200 pages read", "            if int(resp.status) != 200:\n                return [], \"U_FETCH\"\n            html = resp.body or b\"\"",
     "            html = resp.body or b\"\""),
    ("raw HTML uncapped", "    if len(html) > MAX_HTML:\n        return [], \"U_TOO_LONG\"", "    if False:\n        return [], \"U_TOO_LONG\""),
    ("prompt not fenced", "{PAGE_BEGIN.format(tag=tag)}\n{text}\n{PAGE_END.format(tag=tag)}", "{text}"),
    # ---- the contract: storage, re-reads, requests
    ("OK re-read before expiry", "            if now < cur[\"expires_at\"]:\n                return f\"the reading is OK until", "            if False:\n                return f\"the reading is OK until"),
    ("OK without expiry re-readable", '            if not cur["expires_at"]:\n                return "the reading is OK and does not expire"', '            if False:\n                return "the reading is OK and does not expire"'),
    ("no cooldown for abstentions", "        if now < st[\"last_read_at\"] + RETRY_SECONDS:", "        if False:"),
    ("reads uncapped", '        if st["reads"] >= MAX_READS or len(st["versions"]) >= MAX_VERSIONS:', "        if False:"),
    ("abstentions expire", '"expires_at": now + age * 60 if (age and r["status"] == "OK") else 0', '"expires_at": now + age * 60 if age else 0'),
    ("expiry in seconds not minutes", '"expires_at": now + age * 60 if (age and r["status"] == "OK") else 0', '"expires_at": now + age if (age and r["status"] == "OK") else 0'),
    ("clock may run backwards", '        now = max(int(self.clock), _to_seconds(gl.message_raw["datetime"]))', '        now = _to_seconds(gl.message_raw["datetime"])'),
    ("private hosts allowed", '    if _is_private_host(_host_of(url)):\n        return "the url must be on a public host name"', '    if False:\n        return "the url must be on a public host name"'),
    ("http allowed", '    if not url.startswith("https://"):', '    if not url.startswith("http"):'),
    ("unknown spec keys allowed", "    if extra:\n        return None, f\"unknown spec key", "    if False:\n        return None, f\"unknown spec key"),
    ("any scale value allowed", '    if not (sc == "auto" or (isinstance(sc, int) and not isinstance(sc, bool) and sc in SCALES)):', "    if False:"),
    ("percent request with a currency", '    if out["kind"] == "PERCENT" and cur:', "    if False:"),
    ("requester text may hold braces", '    if any(c in t for c in "{}<>`\ufffd"):', "    if False:"),
    ("log not written on read", '        self._emit("READ", i, now, version=v["version"]', '        (lambda *a, **k: None)("READ", i, now, version=v["version"]'),
]


def run(i, label, src, old, new, tmp, env):
    path = tmp / f"mutant_{i:03d}.py"
    path.write_text(src.replace(old, new))
    r = subprocess.run([str(ROOT / ".venv" / "bin" / "python"), "-m", "pytest", *TESTS, "-q", "-x", "-p", "no:cacheprovider"],
                       cwd=ROOT, env={**env, "FL_CONTRACT": str(path)}, capture_output=True, text=True)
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
    lines = []
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = [ex.submit(run, i, label, src, old, new, tmp, env) for i, label, old, new in todo]
        for f in futs:
            i, label, ok = f.result()
            line = f"{'caught ' if ok else 'MISSED '} {i:3d} {label}"
            print(line, flush=True)
            lines.append((ok, line))
    caught = sum(1 for ok, _l in lines if ok)
    missed = [l for ok, l in lines if not ok]
    summary = f"{caught} of {len(lines)} mutants caught" + (": missed " + "; ".join(m.split(None, 2)[2] for m in missed) if missed else "")
    print(summary)
    if not only:
        (ROOT / "examples").mkdir(exist_ok=True)
        (ROOT / "examples" / "mutation-result.txt").write_text("\n".join(l for _o, l in lines) + "\n" + summary + "\n")
    return 0 if caught == len(lines) else 1


if __name__ == "__main__":
    sys.exit(main())
