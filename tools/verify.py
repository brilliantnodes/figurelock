#!/usr/bin/env python3
"""Re-check recorded Studio runs against the chain (adapted from Brilliant Nodes' MAC Desk tools/verify.py).

    /home/claude/live-venv/bin/python tools/verify.py examples/eval-studio.json [examples/compose-studio.json ...]

For every recorded transaction: re-read it from Studio; its status and execution result must equal the
record and its decoded result must equal the recorded result. For every evaluation contract: the deployed
code must be byte for byte the design's contract file (by SHA-256 in the record), and for FigureLock the
stored value (get_value) must equal the transaction's result. Writes <record>-check.json next to each record.
"""
import base64
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from genlayer_py import create_account, create_client
from genlayer_py.abi import calldata
from genlayer_py.chains import studionet

ROOT = Path(__file__).resolve().parents[1]
C = create_client(chain=studionet, account=create_account())


def rpc(m, p):
    for i in range(6):
        try:
            return C.provider.make_request(method=m, params=p)["result"]
        except Exception:
            if i == 5:
                raise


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
            v = plain(C.read_contract(address=row["contract"], function_name="get_value", args=[0]))
            out["stored_matches"] = all(v.get(k) == row["result"].get(k) for k in ("status", "minor_units", "currency", "exponent", "reason"))
            ok &= out["stored_matches"]
    out["match"] = bool(ok)
    return out


def main():
    for path in map(Path, sys.argv[1:]):
        rec = json.loads(path.read_text())
        rows = rec.get("runs") or rec.get("steps") or []
        shas = {d: v["code_sha256"] for d, v in (rec.get("designs") or {}).items()}
        with ThreadPoolExecutor(max_workers=8) as ex:
            res = list(ex.map(lambda r: check_row(r, shas.get(r.get("design"))), rows))
        checked = [r for r in res if "match" in r]
        out = {"record": path.name, "transactions_checked": len(checked), "all_match": all(r["match"] for r in checked),
               "mismatches": [r for r in checked if not r["match"]], "rows": res}
        path.with_name(path.stem + "-check.json").write_text(json.dumps(out, indent=1, default=str))
        print(path.name, "checked", len(checked), "all match" if out["all_match"] else f"{len(out['mismatches'])} MISMATCHES")


if __name__ == "__main__":
    main()
