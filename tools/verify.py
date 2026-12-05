#!/usr/bin/env python3
"""Re-check recorded Studio runs against the chain (adapted from Brilliant Nodes' MAC Desk tools/verify.py).

    /home/claude/live-venv/bin/python tools/verify.py examples/eval-studio.json [examples/compose-studio.json ...] [--sample 30] [--seed 7]

Studio's API allows about 500 requests an hour; a full check of the 900-run evaluation needs ~2,500. --sample N checks
N final runs per design (fixed seed, every page category represented in expectation); without it, every row is checked.
Rate-limit refusals are waited out.

For every recorded transaction: re-read it from Studio; its status and execution result must equal the
record and its decoded result must equal the recorded result. For every evaluation contract: the deployed
code must be byte for byte the design's contract file (by SHA-256 in the record), and for FigureLock the
stored value (get_value) must equal the transaction's result. Writes <record>-check.json next to each record.
"""
import base64
import hashlib
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from genlayer_py import create_account, create_client
from genlayer_py.abi import calldata
from genlayer_py.chains import studionet

ROOT = Path(__file__).resolve().parents[1]
C = create_client(chain=studionet, account=create_account())


def _limited(e):
    return "rate limit" in str(e).lower() or "-32029" in str(e)


def rpc(m, p):
    for i in range(40):
        try:
            return C.provider.make_request(method=m, params=p)["result"]
        except Exception as e:
            if i == 39:
                raise
            time.sleep(90 if _limited(e) else 5)


def view(addr, fn, args):
    for i in range(40):
        try:
            return C.read_contract(address=addr, function_name=fn, args=args)
        except Exception as e:
            if i == 39:
                raise
            time.sleep(90 if _limited(e) else 5)


def decoded(t):
    lr = (t.get("consensus_data") or {}).get("leader_receipt")
    lr = lr[0] if isinstance(lr, list) and lr else (lr or {})
    res = lr.get("result")
    if isinstance(res, dict):
        res = res.get("payload")
    try:
        raw = base64.b64decode(res)
        out = calldata.decode(raw[1:]) if raw[:1] == b"\x00" else raw[1:].decode("utf-8", "replace")
    except Exception:
        out = res
    if isinstance(out, dict) and "readable" in out:
        try:
            out = json.loads(out["readable"])
        except Exception:
            pass
    return plain(out), lr.get("execution_result")


def plain(v):
    if isinstance(v, dict):
        return {k: plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    return v


def check_row(row, code_sha):
    out = {"design": row.get("design"), "trap": row.get("trap"), "run": row.get("run"), "attempt": row.get("attempt"), "step": row.get("step"), "tx": row.get("tx")}
    if not row.get("tx"):
        out["skipped"] = "no transaction"
        return out
    t = rpc("eth_getTransactionByHash", [row["tx"]])
    res, ex = decoded(t)
    st = t.get("status_name") or t.get("status")
    out["status"], out["execution"] = st, ex
    ok = st == row["status"] or (row["status"] == "ACCEPTED" and st == "FINALIZED")
    if row.get("execution") is not None:
        ok &= ex == row["execution"]
    if isinstance(row.get("result"), dict):
        out["result_matches"] = res == row["result"]
        ok &= out["result_matches"]
    if code_sha and row.get("contract"):
        code = base64.b64decode(rpc("gen_getContractCode", [row["contract"]]))
        out["code_matches"] = hashlib.sha256(code).hexdigest() == code_sha
        ok &= out["code_matches"]
        if row.get("design") == "C" and isinstance(row.get("result"), dict) and st in ("ACCEPTED", "FINALIZED"):
            v = plain(view(row["contract"], "get_value", [0]))
            out["stored_matches"] = all(v.get(k) == row["result"].get(k) for k in ("status", "minor_units", "currency", "exponent", "reason"))
            ok &= out["stored_matches"]
    out["match"] = bool(ok)
    return out


def main():
    args = sys.argv[1:]
    sample = int(args[args.index("--sample") + 1]) if "--sample" in args else 0
    seed = int(args[args.index("--seed") + 1]) if "--seed" in args else 7
    files = [a for i, a in enumerate(args) if a.endswith(".json")]
    for path in map(Path, files):
        rec = json.loads(path.read_text())
        rows = rec.get("runs") or rec.get("steps") or []
        if sample and rec.get("runs"):
            last = {}
            for r in sorted(rows, key=lambda r: r["attempt"]):
                last[(r["design"], r["trap"], r.get("run", 0))] = r
            rng = random.Random(seed)
            picked = []
            for d in sorted({k[0] for k in last}):
                ks = sorted(k for k in last if k[0] == d and last[k].get("tx"))
                picked += [last[k] for k in rng.sample(ks, min(sample, len(ks)))]
            rows = picked
        shas = {d: v["code_sha256"] for d, v in (rec.get("designs") or {}).items()}
        with ThreadPoolExecutor(max_workers=4) as ex:
            res = list(ex.map(lambda r: check_row(r, shas.get(r.get("design"))), rows))
        checked = [r for r in res if "match" in r]
        out = {"record": path.name, "sample_per_design": sample or None, "seed": seed if sample else None, "transactions_checked": len(checked), "all_match": all(r["match"] for r in checked),
               "mismatches": [r for r in checked if not r["match"]], "rows": res}
        path.with_name(path.stem + "-check.json").write_text(json.dumps(out, indent=1, default=str))
        print(path.name, "checked", len(checked), "all match" if out["all_match"] else f"{len(out['mismatches'])} MISMATCHES")


if __name__ == "__main__":
    main()
