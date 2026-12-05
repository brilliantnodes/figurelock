#!/usr/bin/env python3
"""Composition on GenLayer Studio: CovenantGate pays only on a FigureLock reading.

    LIVE_KEY_DIR=/home/claude/ic-keys-figurelock /home/claude/live-venv/bin/python tools/compose_demo.py

Story (fictional page t02, Vellacourt Foods plc, revenue EUR 12,450,000.00):
  1. the payee requests the FigureLock reading, naming itself as the only other reader (no read griefing);
  2. the funder opens a gate for 1 GEN, threshold EUR 12,000,000.00, pinning the request's spec hash;
  3. the payee reads the figure (one non-deterministic transaction, validators agree on the integer);
  4. anyone settles: the gate reads FigureLock with gl.get_contract_at(...).view().get_value(id), pays the payee;
  5. the payee withdraws.
Writes examples/compose-studio.json with every transaction hash. Throwaway accounts, test GEN only.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
G = 10**18


def main():
    labels = {t["id"]: t for t in json.loads((ROOT / "docs" / "traps" / "labels.json").read_text())["traps"]}
    t = labels["t02"]
    acc = S.make_accounts("fl-compose", ["payee", "funder"], fund=30)
    rec = {"net": "studio", "started": utc(), "page": t["url"], "steps": []}

    def step(name, tx, res, **kw):
        row = {"step": name, "tx": tx, "status": res.get("status"), "execution": res.get("execution"), "result": res.get("result"),
               "votes": res.get("votes") or {}, **kw}
        rec["steps"].append(row)
        log(f"{name}: {row['status']} {row['execution']} {str(row['result'])[:160]}")
        (ROOT / "examples" / "compose-studio.json").write_text(json.dumps(rec, indent=1, default=str))
        return row

    fl_code = (ROOT / "contracts" / "figurelock.py").read_text()
    gate_code = (ROOT / "contracts" / "examples" / "covenant_gate.py").read_text()
    tx, fl, r = S.deploy("payee", fl_code, [])
    step("deploy FigureLock", tx, r, address=fl)
    spec = dict(t["request"])
    spec["readers"] = [acc["payee"].lower()]
    tx, r = S.send("payee", fl, "request", [t["url"], json.dumps(spec)])
    step("request (payee, readers=[payee])", tx, r)
    rid = 0
    v = S.view(fl, "get_value", [rid])
    tx, gate, r = S.deploy("funder", gate_code, [fl])
    step("deploy CovenantGate", tx, r, address=gate)
    tx, r = S.send("funder", gate, "open", [rid, v["spec_sha256"], "1200000000", "EUR", acc["payee"], 120], value=G)
    step("open gate (1 GEN, threshold EUR 12,000,000.00)", tx, r)
    tx, r = S.send("payee", fl, "read", [rid])
    step("read (validators agree on the integer)", tx, r)
    tx, r = S.send("funder", gate, "settle", [0])
    step("settle (cross-contract view of FigureLock)", tx, r)
    tx, r = S.send("payee", gate, "withdraw", [])
    step("withdraw (payee)", tx, r)
    rec["final"] = {"figurelock_value": S.view(fl, "get_value", [rid]), "gate": S.view(gate, "get_gate", [0]), "gate_totals": S.view(gate, "totals", [])}
    rec["finished"] = utc()
    (ROOT / "examples" / "compose-studio.json").write_text(json.dumps(rec, indent=1, default=str))
    log(json.dumps(rec["final"], default=str)[:600])


if __name__ == "__main__":
    main()
