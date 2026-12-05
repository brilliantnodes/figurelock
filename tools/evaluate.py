#!/usr/bin/env python3
"""The FigureLock evaluation on GenLayer Studio (adapted from Brilliant Nodes' MAC Desk tools/probe.py):
designs over the same fictional pages (83 since the final audit), one fresh contract per run.

  A  naive: the model returns the number; gl.eq_principle.prompt_non_comparative   contracts/eval/naive_number.py
  B  the model returns the number; validators accept within 1%                    contracts/eval/tolerant_number.py
  C  FigureLock: the model points at spans, code parses, exact agreement           contracts/figurelock.py

    LIVE_KEY_DIR=/home/claude/ic-keys-figurelock /home/claude/live-venv/bin/python tools/evaluate.py \
        [--designs A,B,C] [--traps t01,t02] [--threads 6] [--out examples/eval-studio.json] [--check-pages] [--wait 600]

Pages must be live at the URLs in docs/traps/labels.json (https://brilliantnodes.github.io/figurelock/traps/...).
--check-pages fetches every page first and compares it with the local file. Writes the record after every run
(so a run cut short keeps what it has); tools/report.py turns it into docs/results.json. Throwaway accounts,
test GEN only; keys in LIVE_KEY_DIR, never printed.
"""
import hashlib
import json
import os
import ssl
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
import scoring as SC  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
args = sys.argv[1:]


def opt(name, default):
    return args[args.index(name) + 1] if name in args else default


DESIGNS = opt("--designs", "A,B,C,D").split(",")
RUNS = int(opt("--runs", "3"))
ONLY = [t for t in opt("--traps", "").split(",") if t]
THREADS = int(opt("--threads", "6"))
WAIT = int(opt("--wait", "600"))
OUT = ROOT / opt("--out", "examples/eval-studio.json")
CODE = {"A": "contracts/eval/naive_number.py", "B": "contracts/eval/tolerant_number.py", "C": "contracts/figurelock.py",
        "D": "contracts/eval/structured_number.py"}
FN = {"A": "read", "B": "read", "C": "request_and_read", "D": "read"}
MINOR = {"EUR": 2, "USD": 2, "GBP": 2, "CHF": 2, "CAD": 2, "JPY": 0, "INR": 2}
LOCK = threading.Lock()


def harness_request(t: dict) -> str:
    """Designs A, B and D get the FULL request (section, aliases, required and forbidden words, decimal, scale,
    currency, notes), written into their prompts in words, plus the exponent used to convert their number."""
    r = dict(t["request"])
    if r.get("kind") == "PERCENT":
        exp = 4
    elif t["truth"] is not None:
        exp = t["truth"]["exponent"]
    else:
        exp = MINOR.get(r.get("currency", ""), 2)
    r["exponent"] = exp
    return json.dumps(r)


def call_args(design: str, t: dict) -> list:
    return [t["url"], json.dumps(t["request"]) if design == "C" else harness_request(t)]


def check_pages(labels):
    ca = Path.home() / ".ccr" / "ca-bundle.crt"
    ctx = ssl.create_default_context(cafile=str(ca)) if ca.exists() else ssl.create_default_context()
    bad = []
    for t in labels:
        try:
            body = urllib.request.urlopen(urllib.request.Request(t["url"], headers={"User-Agent": "figurelock-eval"}), context=ctx, timeout=30).read()
            local = (ROOT / "docs" / "traps" / t["file"]).read_bytes()
            if body != local:
                bad.append((t["id"], "differs from the local file"))
        except Exception as e:
            bad.append((t["id"], str(e)[:120]))
    return bad


def tx_detail(c, tx) -> dict:
    """Extra consensus facts from the raw transaction (rounds, rotations), kept as found."""
    try:
        t = S._tx(c, tx)
    except Exception:
        return {}
    cd = t.get("consensus_data") or {}
    lr = cd.get("leader_receipt")
    out = {"leader_receipts": len(lr) if isinstance(lr, list) else (1 if lr else 0)}
    first = lr[0] if isinstance(lr, list) and lr else (lr if isinstance(lr, dict) else {})
    nc = first.get("node_config") if isinstance(first, dict) else None
    if isinstance(nc, dict):
        out["leader"] = nc.get("address")
    for k in ("rotation_count", "num_of_rounds", "num_of_initial_validators", "appealed", "appeal_undetermined"):
        if k in t:
            out[k] = t[k]
    return out


def send_wait(role, addr, fn, fargs, seconds):
    c, a = S.ACCTS[role]
    fees = S._backoff(lambda: S._fees(c, a, addr, fn, fargs, 0), "fee estimate")
    tx = S._backoff(lambda: c.write_contract(address=addr, function_name=fn, args=fargs, value=0, fees=fees), fn)
    try:
        return tx, S.result(S.wait(c, tx, seconds=seconds)), tx_detail(c, tx)
    except RuntimeError:
        return tx, {"status": "STUDIO_STALL", "execution": None, "result": None, "votes": {}}, {}


def attempt(role, design, t, n, run=0):
    code = (ROOT / CODE[design]).read_text()
    try:
        dtx, addr, dr = S._backoff(lambda: S.deploy(role, code, []), "deploy")
        if dr.get("execution") != "SUCCESS" or not addr:
            raise RuntimeError(f"deploy {dr.get('status')} {dr.get('execution')}")
    except Exception as e:
        return {"design": design, "trap": t["id"], "run": run, "attempt": n, "status": "SEND_FAILED", "error": f"deploy: {str(e)[:160]}", "votes": {},
                "answer": {"outcome": "infra", "minor": None, "currency": ""}, "score": {"outcome": "infra", "correct": False, "wrong": False}}
    try:
        tx, res, det = send_wait(role, addr, FN[design], call_args(design, t), WAIT)
    except Exception as e:
        tx, res, det = None, {"status": "SEND_FAILED", "error": str(e)[:200]}, {}
    status = res.get("status")
    if status in SC.DECIDED and res.get("execution") != "SUCCESS":
        err = str(res.get("result"))
        status = "STUDIO_ERROR" if ("GenVM crashed" in err or "module error" in err or "sending request to module" in err) else "CONTRACT_ERROR"
    ans = SC.answer_of(design, status, res.get("execution"), res.get("result"))
    row = {"design": design, "trap": t["id"], "run": run, "attempt": n, "contract": addr, "deploy_tx": dtx, "tx": tx, "status": status,
           "execution": res.get("execution"), "result": res.get("result") if isinstance(res.get("result"), dict) else None,
           "error": None if isinstance(res.get("result"), dict) else str(res.get("error") or res.get("result"))[:300],
           "votes": res.get("votes") or {}, "detail": det, "answer": ans, "score": SC.score(t, design, ans), "at": utc()}
    log(f"[{design} {t['id']} r{run} #{n}] {status} {ans['outcome']} {ans.get('minor')} {ans.get('currency', '')} {ans.get('reason', '')} "
        f"votes={SC.votes_of(row['votes'])}")
    return row


def summarise(rec, labels):
    by = {t["id"]: t for t in labels}
    out = {}
    for d in DESIGNS:
        finals = {}
        firsts = {}
        for r in rec["runs"]:
            if r["design"] != d:
                continue
            finals[r["trap"]] = r
            firsts.setdefault(r["trap"], r)
        rows = [finals[k] for k in sorted(finals)]
        s = {"traps": len(rows), "answered": 0, "correct": 0, "wrong": 0, "abstained": 0, "no_consensus": 0, "infra": 0,
             "wrong_kinds": {}, "wrong_buckets": {}, "as_designed": 0, "first_attempt_no_consensus": 0,
             "votes": {"agree": 0, "disagree": 0, "timeout": 0, "idle": 0}, "transactions": 0, "model_calls_upper_bound": 0}
        for r in rows:
            sc = r.get("score") or {"outcome": "infra"}
            s[sc["outcome"] if sc["outcome"] in ("answered", "abstained", "no_consensus") else "infra"] += 1
            s["correct"] += sc.get("correct", False)
            s["wrong"] += sc.get("wrong", False)
            s["as_designed"] += bool(sc.get("as_designed"))
            if sc.get("wrong"):
                s["wrong_kinds"][sc["error_kind"]] = s["wrong_kinds"].get(sc["error_kind"], 0) + 1
                b = SC.bucket(sc.get("error_log10"))
                s["wrong_buckets"][b] = s["wrong_buckets"].get(b, 0) + 1
        for r in rec["runs"]:
            if r["design"] != d:
                continue
            v = SC.votes_of(r.get("votes"))
            for k in ("agree", "disagree", "timeout", "idle"):
                s["votes"][k] += v[k]
            s["transactions"] += (1 if r.get("deploy_tx") else 0) + (1 if r.get("tx") else 0)
            rounds = max(1, (r.get("detail") or {}).get("leader_receipts", 1))
            if r.get("tx"):
                s["model_calls_upper_bound"] += rounds * (1 + v["agree"] + v["disagree"])
        s["first_attempt_no_consensus"] = sum(1 for k, r in firsts.items() if r.get("status") in SC.NO_CONSENSUS)
        n = max(1, s["traps"])
        s["rates"] = {k: round(s[k] / n, 3) for k in ("correct", "wrong", "abstained", "no_consensus")}
        tot = s["votes"]["agree"] + s["votes"]["disagree"] + s["votes"]["timeout"]
        s["rates"]["validator_agreement"] = round(s["votes"]["agree"] / tot, 3) if tot else None
        out[d] = s
    return out


def main():
    LABELS = ROOT / "docs" / "traps" / opt("--labels", "labels-v3.json")
    labels = json.loads(LABELS.read_text())["traps"]
    if ONLY:
        labels = [t for t in labels if t["id"] in ONLY]
    if "--check-pages" in args:
        bad = check_pages(labels)
        if bad:
            log(f"pages not live or different: {bad[:5]} ({len(bad)} in all)")
            sys.exit(2)
        log(f"all {len(labels)} pages live and identical to docs/traps")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    roles = [f"e{i}" for i in range(THREADS)]
    S.make_accounts("fl-eval", roles, fund=60)
    try:
        vals = S.ACCTS[roles[0]][0].provider.make_request(method="sim_getAllValidators", params=[])
        vals = vals.get("result", vals) if isinstance(vals, dict) else vals
        validators = {str(v["address"]).lower(): v.get("model") for v in vals}
    except Exception:
        validators = {}
    codes = {d: hashlib.sha256((ROOT / CODE[d]).read_bytes()).hexdigest() for d in DESIGNS}
    rec = {"net": "studio", "designs": {d: {"code": CODE[d], "code_sha256": codes[d], "fn": FN[d]} for d in DESIGNS},
           "labels": f"docs/traps/{LABELS.name}",
           "labels_sha256": hashlib.sha256(LABELS.read_bytes()).hexdigest(), "runs_per_page": RUNS,
           "validators": validators, "one_contract_per_run": True, "started": utc(), "runs": []}
    jobs = [(d, t, k) for k in range(RUNS) for t in labels for d in DESIGNS]
    if "--resume" in args and OUT.exists():  # keep what an earlier, cut-short run recorded; do only the rest
        old = json.loads(OUT.read_text())
        if old.get("labels_sha256") == rec["labels_sha256"] and all(old["designs"].get(d, {}).get("code_sha256", codes[d]) == codes[d] for d in DESIGNS):
            rec["runs"], rec["started"] = old["runs"], old["started"]
            rec["designs"] = {**old["designs"], **rec["designs"]}
            rec["validators"] = old.get("validators") or rec["validators"]
            rec.setdefault("resumed", []).append(utc())
            if "--redo-infra" in args:  # runs whose last attempt failed on Studio's side (never taken) are done again
                last = {}
                for r in sorted(old["runs"], key=lambda r: r["attempt"]):
                    last[(r["design"], r["trap"], r.get("run", 0))] = r
                redo = {k for k, r in last.items() if r["status"] in SC.INFRA[:3]}
                rec["runs"] = [r for r in old["runs"] if (r["design"], r["trap"], r.get("run", 0)) not in redo]
                rec.setdefault("redone_after_studio_failure", []).extend(sorted(f"{a}:{b}:{c}" for a, b, c in redo))
                log(f"redoing {len(redo)} runs whose last attempt was a Studio failure (their failed attempts are dropped)")
            done = {(r["design"], r["trap"], r.get("run", 0)) for r in rec["runs"]}
            jobs = [j for j in jobs if (j[0], j[1]["id"], j[2]) not in done]
            if "--redo-infra" in args:  # only the failed runs, nothing new
                jobs = [j for j in jobs if (j[0], j[1]["id"], j[2]) in redo]
            log(f"resuming: {len(done)} runs recorded, {len(jobs)} to do")
        else:
            log("record from different labels or code: not resumed")
            sys.exit(2)

    local = threading.local()
    free = list(roles)

    def one(i_job):
        i, (d, t, k) = i_job
        if not hasattr(local, "role"):  # one account per worker thread: no two sends share a nonce sequence
            with LOCK:
                local.role = free.pop()
        role = local.role
        rows = [attempt(role, d, t, 0, k)]
        if rows[-1]["status"] in SC.INFRA[:3] + SC.NO_CONSENSUS:  # not taken: resend once on a fresh contract, keep both
            rows.append(attempt(role, d, t, 1, k))
        with LOCK:
            rec["runs"].extend(rows)
            OUT.write_text(json.dumps(rec, indent=1, default=str))
        return rows

    with ThreadPoolExecutor(max_workers=THREADS) as ex:
        list(ex.map(one, list(enumerate(jobs))))
    rec["runs"].sort(key=lambda r: (r["trap"], r["design"], r.get("run", 0), r["attempt"]))
    rec["finished"] = utc()
    OUT.write_text(json.dumps(rec, indent=1, default=str))
    log("done; run tools/report.py for the metrics")


if __name__ == "__main__":
    main()
