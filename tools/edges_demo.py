#!/usr/bin/env python3
"""Figure-edge check on GenLayer Studio (steward review, 17 Dec 2026): a leading decimal mark is part of the number,
and what is written right against a figure is never dropped.

    LIVE_KEY_DIR=/tmp/keys-figurelock EDGES_BASE=<base url> /tmp/venv-live/bin/python tools/edges_demo.py [examples file name]

Pages (fictional, docs/edges/):
  e01  steward case: "Acme revenue was .5 EUR."                         -> OK, EUR 0.50 (minor_units 50)
       then CovenantGate with a 100-cent threshold and a fresh reading -> BELOW_THRESHOLD (refund), not PAID
  e02  "... revenue was EUR 5 m."  (a scale letter after a space)        -> ABSTAIN, never EUR 5
  e03  "... revenue (EUR 5 million) was flat."  (an aside in brackets)  -> ABSTAIN, never minus EUR 5 million
  e04  "... revenue was EUR 5 million or more."  (a bound)               -> ABSTAIN, never exactly EUR 5 million
  independent check of the fix (17 Dec 2026):
  e05  "... revenue – EUR 5 million."  (a spaced dash)                   -> ABSTAIN, never minus EUR 5 million
  e06  "... revenue was EUR 5 Millionen."  (a scale word not listed)     -> ABSTAIN, never EUR 5
  e07  "... revenue rose by EUR 5 million."  (a change, not the level)   -> ABSTAIN, never revenue of EUR 5 million
  e08  "... revenue was ₺5 million."  (a currency sign not listed), the request asks for EUR -> ABSTAIN, never EUR 5 million
Deploys contracts/figurelock.py and contracts/examples/covenant_gate.py as they are in the repository. Every write is
sent once with consensus_max_rotations=0, so a leader rotation is never a hidden retry. Writes the record with every
transaction hash to examples/. Throwaway accounts, test GEN only.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BASE = os.environ.get("EDGES_BASE", "https://brilliantnodes.github.io/figurelock/edges/")
G = 10**18
PAGES = [
    ("e01", "e01-leading-decimal.html", "Acme", {"status": "OK", "kind": "AMOUNT", "minor_units": "50", "currency": "EUR", "exponent": 2}),
    ("e02", "e02-spaced-scale-letter.html", "Fenwick Lowe Holdings plc", {"status": "ABSTAIN"}),
    ("e03", "e03-bracketed-aside.html", "Tallis Reach Foods AG", {"status": "ABSTAIN"}),
    ("e04", "e04-bound.html", "Corrin Vale Energy SE", {"status": "ABSTAIN"}),
    ("e05", "e05-spaced-dash.html", "Harrow Pell Logistics AG", {"status": "ABSTAIN"}),
    ("e06", "e06-unknown-scale-word.html", "Brisk Antler Mobility SE", {"status": "ABSTAIN"}),
    ("e07", "e07-change-not-level.html", "Quayle Marsh Foods plc", {"status": "ABSTAIN"}),
    ("e08", "e08-unknown-currency-sign.html", "Ostrel Vane Retail SE", {"status": "ABSTAIN"}, {"currency": "EUR"}),
]


def send0(role, addr, fn, fargs, value=0):
    """One send, no leader rotation (consensus_max_rotations=0); rate-limit refusals excepted, never resent."""
    c, a = S.ACCTS[role]
    fees = S._backoff(lambda: S._fees(c, a, addr, fn, fargs, value), "fee estimate")
    tx = S._backoff(lambda: c.write_contract(address=addr, function_name=fn, args=fargs, value=value, fees=fees,
                                             consensus_max_rotations=0), fn)
    return tx, S.result(S.wait(c, tx))


def main():
    out = ROOT / "examples" / (sys.argv[1] if len(sys.argv) > 1 else "edges-studio.json")
    code = (ROOT / "contracts" / "figurelock.py").read_text()
    gate_code = (ROOT / "contracts" / "examples" / "covenant_gate.py").read_text()
    acc = S.make_accounts("fl-edges", ["reader", "funder"], fund=30)
    rec = {"net": "studio", "base": BASE, "started": utc(), "consensus_max_rotations": 0,
           "contract_sha256": hashlib.sha256(code.encode()).hexdigest(),
           "gate_sha256": hashlib.sha256(gate_code.encode()).hexdigest(), "steps": [], "pages": []}

    def save():
        out.write_text(json.dumps(rec, indent=1, default=str))

    def step(name, tx, res, **kw):
        row = {"step": name, "tx": tx, "status": res.get("status"), "execution": res.get("execution"), "result": res.get("result"),
               "votes": res.get("votes") or {}, **kw}
        rec["steps"].append(row)
        log(f"{name}: {row['status']} {row['execution']} {str(row['result'])[:160]}")
        save()
        return row

    tx, fl, r = S.deploy("reader", code, [])
    rec["contract"] = fl
    step("deploy FigureLock (figure-edge fix)", tx, r, address=fl)
    for rid, (pid, file, entity, want, *extra) in enumerate(PAGES):
        spec = {"entity": entity, "metric": "Revenue", "period": "", "max_age_minutes": 5, **(extra[0] if extra else {})}
        tx, r = send0("reader", fl, "request", [BASE + file, json.dumps(spec)])
        step(f"request {pid}", tx, r, page=BASE + file, spec=spec)
        tx, r = send0("reader", fl, "read", [rid])
        step(f"read {pid} (validators agree)", tx, r)
        value = S.view(fl, "get_value", [rid])
        got = {k: value.get(k) for k in ("status", "kind", "minor_units", "currency", "exponent", "reason")}
        match = all(str(got.get(k)) == str(v) for k, v in want.items())
        rec["pages"].append({"page": pid, "url": BASE + file, "request_id": rid, "expected": want, "value": value, "match": match})
        log(f"{pid}: {json.dumps(got)} expected {json.dumps(want)} -> {'MATCH' if match else 'MISMATCH'}")
        save()
    # the steward's consequence: a gate with a 100-cent threshold, settled on a fresh reading made after it opened
    v = S.view(fl, "get_value", [0])
    tx, gate, r = S.deploy("funder", gate_code, [fl])
    step("deploy CovenantGate", tx, r, address=gate)
    rec["gate"] = gate
    tx, r = send0("funder", gate, "open", [0, v["spec_sha256"], "100", "EUR", acc["reader"], 60], value=G)
    step("open gate (1 GEN, threshold EUR 1.00 = 100 cents)", tx, r)
    import time
    time.sleep(330)  # past the reading's 5-minute max age: the gate needs a reading made after it opened
    tx, r = send0("reader", fl, "read", [0])
    step("fresh read e01 (validators agree)", tx, r)
    tx, r = send0("funder", gate, "settle", [0])
    step("settle (expected BELOW_THRESHOLD: refund to the funder)", tx, r)
    rec["gate_outcome"] = (r.get("result") or {}).get("outcome") if isinstance(r.get("result"), dict) else r.get("result")
    rec["final"] = {"e01_value": S.view(fl, "get_value", [0]), "gate": S.view(gate, "get_gate", [0]), "gate_totals": S.view(gate, "totals", [])}
    rec["finished"] = utc()
    rec["all_match"] = all(p["match"] for p in rec["pages"]) and rec["gate_outcome"] == "BELOW_THRESHOLD"
    save()
    log(f"all_match={rec['all_match']} gate={rec['gate_outcome']}")


if __name__ == "__main__":
    main()
