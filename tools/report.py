#!/usr/bin/env python3
"""Build docs/results.json (read by docs/index.html) from the Studio evaluation record and the trap labels.

    python tools/report.py [record[:designs] ...] [--labels labels-v3.json]

Several records may be combined, later ones winning per (design, page, run); e.g. the post-audit report is
    examples/eval-studio.json:A,B,D examples/eval-studio-v3.json --labels labels-v3.json
(designs A, B, D are byte-identical in both runs; FigureLock C comes only from the post-audit run).

Unit of measurement: one run = one fresh contract, one transaction, one page, one design (the final attempt
when a run was resent after a Studio failure or no consensus). Per design and per category: coverage
(answered), correct, wrong (by kind and size), abstentions (warranted when the label expects an abstention
or the page has no truth; unwarranted otherwise), no consensus, rotations, validator votes by model, each
rate with a Wilson 95% interval. Per trap: every run's answer, transaction and votes, and FigureLock's
deterministic outcome for the scripted careful and pitfall answers.
"""
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(ROOT / "tools"))
import figurelock_parse as fp  # noqa: E402
import scoring as SC  # noqa: E402

DESIGNS = {
    "A": {"name": "Naive", "how": "The model returns the number; GenLayer's non-comparative equivalence (prompt_non_comparative)."},
    "B": {"name": "Tolerant", "how": "The model returns the number; each validator asks its own model and accepts within 1%."},
    "D": {"name": "Structured", "how": "The model returns number, scale, currency and sign; code multiplies; validators agree exactly."},
    "C": {"name": "FigureLock", "how": "The model points; code picks the cell, verifies and parses; validators agree on the exact integer or abstain."},
}
STUDIO_TX = "https://studio.genlayer.com/transactions/"


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def fmt(minor, exponent, currency="", kind="AMOUNT"):
    if minor is None:
        return ""
    r = {"status": "OK", "kind": kind, "minor_units": int(minor), "currency": currency or "", "exponent": int(exponent)}
    return fp.display(r).strip()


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


def blank():
    return {"runs": 0, "answered": 0, "correct": 0, "wrong": 0, "abstained": 0, "abstained_warranted": 0, "abstained_unwarranted": 0,
            "no_consensus": 0, "infra": 0, "rotated": 0, "wrong_kinds": {}, "wrong_buckets": {}}


def add(s, t, run):
    sc = run["score2"]
    s["runs"] += 1
    o = sc["outcome"]
    if o == "answered":
        s["answered"] += 1
        s["correct" if sc["correct"] else "wrong"] += 1
        if sc["wrong"]:
            s["wrong_kinds"][sc["error_kind"]] = s["wrong_kinds"].get(sc["error_kind"], 0) + 1
            if not t.get("exclude_from_error_size"):
                b = SC.bucket(sc.get("error_log10"))
                s["wrong_buckets"][b] = s["wrong_buckets"].get(b, 0) + 1
    elif o == "abstained":
        s["abstained"] += 1
        warranted = t.get("label_class") == "ambiguous"
        s["abstained_warranted" if warranted else "abstained_unwarranted"] += 1
    elif o == "no_consensus":
        s["no_consensus"] += 1
    else:
        s["infra"] += 1
    det = run.get("detail") or {}
    if int(det.get("rotation_count") or 0) > 0 or int(det.get("num_of_rounds") or 0) > 0:
        s["rotated"] += 1


def finish(s):
    n = s["runs"] - s["infra"]
    s["measured"] = n
    s["rates"] = {k: (round(s[k] / n, 3) if n else None) for k in ("answered", "correct", "wrong", "abstained", "no_consensus", "rotated")}
    s["ci95"] = {k: wilson(s[k], n) for k in ("correct", "wrong", "abstained", "no_consensus")}
    return s


def main():
    args = sys.argv[1:]
    lab_name = args[args.index("--labels") + 1] if "--labels" in args else "labels-v3.json"
    flagged = {args[i + 1] for i, a in enumerate(args) if a in ("--labels", "--out") and i + 1 < len(args)}
    srcs = [a for a in args if a.split(":")[0].endswith(".json") and a not in flagged] or ["examples/eval-studio-v3.json"]
    v2 = ROOT / "docs" / "traps" / lab_name
    labels = json.loads(v2.read_text())["traps"]
    answers = json.loads((ROOT / "tests" / "direct" / "trap_answers.json").read_text())
    rec = {"runs": [], "validators": {}, "designs": {}, "sources": []}
    for spec_ in srcs:
        path, _c, ds = spec_.partition(":")
        r0 = json.loads((ROOT / path).read_text())
        keep = set(ds.split(",")) if ds else None
        rows = [r for r in r0["runs"] if keep is None or r["design"] in keep]
        got = {(r["design"], r["trap"], r.get("run", 0)) for r in rows}
        rec["runs"] = [r for r in rec["runs"] if (r["design"], r["trap"], r.get("run", 0)) not in got] + rows
        rec["validators"].update(r0.get("validators") or {})
        for d, v in (r0.get("designs") or {}).items():
            if keep is None or d in keep:
                rec["designs"][d] = v
        rec["runs_per_page"] = r0.get("runs_per_page", 3)
        rec["sources"].append({"file": path, "designs": sorted(keep) if keep else sorted((r0.get("designs") or {}).keys()),
                               "labels_sha256": r0.get("labels_sha256"), "started": r0.get("started"), "finished": r0.get("finished")})
    src = Path(srcs[-1].split(":")[0])
    validators = rec.get("validators", {})
    final = {}
    for r in sorted(rec.get("runs", []), key=lambda r: (r.get("run", 0), r["attempt"])):
        final[(r["design"], r["trap"], r.get("run", 0))] = r  # the last attempt of each run
    attempts = {}
    for r in rec.get("runs", []):
        attempts.setdefault((r["design"], r["trap"], r.get("run", 0)), []).append(r)
    by_id = {t["id"]: t for t in labels}
    summary = {d: blank() for d in DESIGNS}
    groups = {g: {d: blank() for d in DESIGNS} for g in ("core_traps", "spec_hands_over", "controls")}
    cats = {}
    votes = {d: {} for d in DESIGNS}
    tx_count = {d: 0 for d in DESIGNS}
    for (d, tid, k), run in final.items():
        if d not in DESIGNS or tid not in by_id:
            continue
        t = by_id[tid]
        if t.get("label_class") == "excluded":
            continue
        run["score2"] = SC.score(t, d, run["answer"])
        add(summary[d], t, run)
        g = "controls" if tid.startswith("c") else ("spec_hands_over" if t.get("spec_hands_over") else "core_traps")
        add(groups[g][d], t, run)
        cat = "control" if tid.startswith("c") else t["category"]
        add(cats.setdefault(cat, {x: blank() for x in DESIGNS})[d], t, run)
        for a in attempts[(d, tid, k)]:
            tx_count[d] += (1 if a.get("deploy_tx") else 0) + (1 if a.get("tx") else 0)
            for addr, v in (a.get("votes") or {}).items():
                model = validators.get(addr.lower(), "unknown")
                m = votes[d].setdefault(model, {"agree": 0, "disagree": 0, "timeout": 0, "idle": 0})
                key = "disagree" if v in ("disagree", "deterministic_violation") else v
                if key in m:
                    m[key] += 1
    for d in DESIGNS:
        finish(summary[d])
        summary[d]["transactions"] = tx_count[d]
        summary[d]["votes_by_model"] = votes[d]
        tot = sum(m["agree"] + m["disagree"] + m["timeout"] for m in votes[d].values())
        summary[d]["validator_agreement"] = round(sum(m["agree"] for m in votes[d].values()) / tot, 3) if tot else None
    for c in list(cats.values()) + list(groups.values()):
        for d in DESIGNS:
            finish(c[d])
    traps = []
    for t in labels:
        tr = t["truth"]
        exp = tr["exponent"] if tr else 2
        item = {"label_class": t.get("label_class", ""), "spec_hands_over": t.get("spec_hands_over", ""), "excluded_reason": t.get("excluded_reason", ""),
                "check_note": t.get("check_note", ""), "id": t["id"], "company": t["company"], "category": t["category"], "trap": t["trap"], "pitfall": t["pitfall"], "url": t["url"],
                "snippet": t["snippet"], "request": t["request"], "expected": t["expected"],
                "truth": fmt(tr["minor_units"], tr["exponent"], tr["currency"], tr["kind"]) if tr else None, "runs": {},
                "direct": direct_layer(t, answers[t["id"]])}
        for d in DESIGNS:
            rows = []
            for k in range(rec.get("runs_per_page", 3)):
                run = final.get((d, t["id"], k))
                if run is None:
                    continue
                ans = run["answer"]
                sc = SC.score(t, d, ans) if t.get("label_class") != "excluded" else run["score"]
                res = run.get("result") or {}
                if ans["outcome"] == "answered":
                    if d == "C":
                        shown = fmt(ans["minor"], res.get("exponent", exp), ans.get("currency", ""), res.get("kind", "AMOUNT"))
                    elif d == "D":
                        shown = fmt(ans["minor"], fp.MINOR.get(ans.get("currency", ""), 4) if t["request"].get("kind") != "PERCENT" else 4,
                                    ans.get("currency", ""), t["request"].get("kind", "AMOUNT"))
                    else:
                        shown = fmt(ans["minor"], exp, t["request"].get("currency", ""), t["request"].get("kind", "AMOUNT"))
                else:
                    shown = ""
                rows.append({"run": k, "outcome": ans["outcome"], "shown": shown, "correct": sc.get("correct", False), "wrong": sc.get("wrong", False),
                             "error_log10": sc.get("error_log10"), "error_kind": sc.get("error_kind", ""), "reason": ans.get("reason", ""),
                             "status": run["status"], "tx": run.get("tx"), "tx_url": (STUDIO_TX + run["tx"]) if run.get("tx") else None,
                             "votes": SC.votes_of(run.get("votes")), "attempts": len(attempts[(d, t["id"], k)]),
                             "model_answer": res.get("answer", "") if d != "C" else res.get("display", "")})
            if rows:
                item["runs"][d] = rows
        traps.append(item)
    measured = any(summary[d]["runs"] for d in DESIGNS)
    out = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "status": "measured" if measured else "pending",
           "source": src.name if measured else None, "network": "GenLayer Studio (studionet)", "designs": DESIGNS,
           "labels_file": lab_name, "sources": rec["sources"], "runs_per_page": rec.get("runs_per_page"), "code_sha256": {d: v["code_sha256"] for d, v in rec.get("designs", {}).items()},
           "summary": summary if measured else {}, "groups": groups if measured else {}, "by_category": cats if measured else {},
           "labels_scored_sha256": __import__("hashlib").sha256(v2.read_bytes()).hexdigest(), "traps": traps}
    out_name = args[args.index("--out") + 1] if "--out" in args else "docs/results.json"
    (ROOT / out_name).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(f"{out_name}: {out['status']}, {len(traps)} pages")
    for g in ("core_traps", "spec_hands_over", "controls"):
        print(g, {d: (groups[g][d]["correct"], groups[g][d]["wrong"], groups[g][d]["abstained"], groups[g][d]["measured"]) for d in DESIGNS})
    for d in DESIGNS:
        s = summary[d]
        if s["runs"]:
            print(d, DESIGNS[d]["name"], {k: s[k] for k in ("runs", "infra", "answered", "correct", "wrong", "abstained", "abstained_unwarranted",
                                                           "no_consensus", "rotated")}, s["wrong_kinds"], "ci95 wrong", s["ci95"]["wrong"])


if __name__ == "__main__":
    main()
