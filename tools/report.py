#!/usr/bin/env python3
"""Build docs/results.json (read by docs/index.html) from the Studio evaluation record and the trap labels.

    python tools/report.py [examples/eval-studio.json]

Per trap: the label, the page snippet, each design's final answer on Studio (transaction, votes, outcome,
error size), and FigureLock's deterministic outcome for the scripted careful and pitfall answers
(tests/direct/trap_answers.json): what the code does when a model falls into the trap.
Without a Studio record the page shows the corpus and the direct-mode layer, marked "Studio run pending".
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(ROOT / "tools"))
import figurelock_parse as fp  # noqa: E402
import scoring as SC  # noqa: E402

DESIGNS = {
    "A": {"name": "Naive", "how": "The model returns the number; GenLayer's non-comparative equivalence (prompt_non_comparative)."},
    "B": {"name": "Tolerant", "how": "The model returns the number; each validator asks its own model and accepts within 1%."},
    "C": {"name": "FigureLock", "how": "The model points at verbatim spans; code verifies and parses; validators agree on the exact integer or abstain."},
}
STUDIO_TX = "https://studio.genlayer.com/transactions/"


def fmt(minor, exponent, currency="", kind="AMOUNT"):
    if minor is None:
        return ""
    r = {"status": "OK", "kind": kind, "minor_units": int(minor), "currency": currency or "", "exponent": int(exponent)}
    s = fp.display(r)
    return s if currency or kind == "PERCENT" else s.strip()


def summary(rows_by_design, labels):
    out = {}
    for d, rows in rows_by_design.items():
        s = {"traps": len(rows), "correct": 0, "wrong": 0, "abstained": 0, "no_consensus": 0, "infra": 0, "as_designed": 0,
             "wrong_kinds": {}, "votes": {"agree": 0, "disagree": 0, "timeout": 0, "idle": 0}, "transactions": 0, "model_calls_upper_bound": 0}
        for r in rows:
            sc = r["score"]
            if sc["outcome"] == "answered":
                s["correct" if sc["correct"] else "wrong"] += 1
            elif sc["outcome"] in ("abstained", "no_consensus"):
                s[sc["outcome"]] += 1
            else:
                s["infra"] += 1
            s["as_designed"] += bool(sc.get("as_designed"))
            if sc.get("wrong"):
                s["wrong_kinds"][sc["error_kind"]] = s["wrong_kinds"].get(sc["error_kind"], 0) + 1
            for a in r["attempts"]:
                v = SC.votes_of(a.get("votes"))
                for k in s["votes"]:
                    s["votes"][k] += v[k]
                s["transactions"] += (1 if a.get("deploy_tx") else 0) + (1 if a.get("tx") else 0)
                if a.get("tx"):
                    s["model_calls_upper_bound"] += max(1, (a.get("detail") or {}).get("leader_receipts", 1)) * (1 + v["agree"] + v["disagree"])
        n = max(1, s["traps"] - s["infra"])
        s["rates"] = {k: round(s[k] / n, 3) for k in ("correct", "wrong", "abstained", "no_consensus")}
        tot = s["votes"]["agree"] + s["votes"]["disagree"] + s["votes"]["timeout"]
        s["rates"]["validator_agreement"] = round(s["votes"]["agree"] / tot, 3) if tot else None
        out[d] = s
    return out


def direct_layer(t, answers):
    page = (ROOT / "docs" / "traps" / t["file"]).read_text()
    lines, _ = fp.clean_page(fp.html_to_text(page))
    spec = fp.spec_defaults(t["request"])
    out = []
    for which, a in [("careful", answers["careful"])] + [(f"pitfall {k + 1}", p) for k, p in enumerate(answers["pitfalls"])]:
        r = fp.verify(lines, a, spec)
        out.append({"model": which, "value_span": a.get("value", "") if a.get("found") else "(not found)", "status": r["status"],
                    "reason": r["reason"], "display": fp.display(r) if r["status"] == "OK" else r["reason"]})
    return out


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "examples" / "eval-studio.json"
    labels = json.loads((ROOT / "docs" / "traps" / "labels.json").read_text())["traps"]
    answers = json.loads((ROOT / "tests" / "direct" / "trap_answers.json").read_text())
    rec = json.loads(src.read_text()) if src.exists() else {"runs": []}
    attempts = {}
    for r in rec.get("runs", []):
        attempts.setdefault((r["design"], r["trap"]), []).append(r)
    rows_by_design = {d: [] for d in DESIGNS}
    traps = []
    for t in labels:
        tr = t["truth"]
        exp = tr["exponent"] if tr else 2
        item = {"id": t["id"], "company": t["company"], "category": t["category"], "trap": t["trap"], "pitfall": t["pitfall"],
                "url": t["url"], "snippet": t["snippet"], "request": t["request"], "expected": t["expected"],
                "truth": fmt(tr["minor_units"], tr["exponent"], tr["currency"], tr["kind"]) if tr else None, "runs": {},
                "direct": direct_layer(t, answers[t["id"]])}
        for d in DESIGNS:
            at = sorted(attempts.get((d, t["id"]), []), key=lambda r: r["attempt"])
            if not at:
                continue
            fin = at[-1]
            ans, sc = fin["answer"], fin["score"]
            if d == "C":
                shown = fmt(ans["minor"], (fin.get("result") or {}).get("exponent", exp), ans.get("currency", ""), (fin.get("result") or {}).get("kind", "AMOUNT")) \
                    if ans["outcome"] == "answered" else ""
            else:
                cur = t["request"].get("currency", "")
                shown = fmt(ans["minor"], exp, cur, t["request"].get("kind", "AMOUNT")) if ans["outcome"] == "answered" else ""
            run = {"outcome": ans["outcome"], "shown": shown, "correct": sc["correct"], "wrong": sc["wrong"], "error_log10": sc["error_log10"],
                   "error_kind": sc["error_kind"], "reason": ans.get("reason", ""), "reason_class": ans.get("reason_class", ""),
                   "status": fin["status"], "tx": fin.get("tx"), "tx_url": (STUDIO_TX + fin["tx"]) if fin.get("tx") else None,
                   "contract": fin.get("contract"), "votes": SC.votes_of(fin.get("votes")), "attempts": len(at),
                   "model_answer": (fin.get("result") or {}).get("answer", "") if d != "C" else (fin.get("result") or {}).get("display", "")}
            item["runs"][d] = run
            rows_by_design[d].append({"score": sc, "attempts": at})
        traps.append(item)
    measured = any(rows_by_design[d] for d in DESIGNS)
    out = {"generated": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
           "status": "measured" if measured else "pending", "source": src.name if measured else None,
           "network": "GenLayer Studio (studionet)", "designs": DESIGNS,
           "summary": summary({d: r for d, r in rows_by_design.items() if r}, labels) if measured else {},
           "started": rec.get("started"), "finished": rec.get("finished"), "code_sha256": {d: v["code_sha256"] for d, v in rec.get("designs", {}).items()},
           "traps": traps}
    (ROOT / "docs" / "results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"docs/results.json: {out['status']}, {len(traps)} traps" + (f", designs {list(out['summary'])}" if measured else ""))
    for d, s in out["summary"].items():
        print(d, {k: s[k] for k in ("traps", "correct", "wrong", "abstained", "no_consensus", "infra", "as_designed")}, s["wrong_kinds"], s["rates"])


if __name__ == "__main__":
    main()
