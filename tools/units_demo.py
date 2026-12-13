#!/usr/bin/env python3
"""Units check on GenLayer Studio (steward request, 13 Dec 2026): a percent unit stated only by a table
header or row label is kept as percent or basis points, and conflicting units abstain.

    LIVE_KEY_DIR=/tmp/keys-figurelock /tmp/venv-live/bin/python tools/units_demo.py

Pages (fictional, docs/units/ on GitHub Pages):
  u01  "Net interest spread" = 100 under "2026 (basis points)"  -> OK, 1%   (minor_units 10000, exponent 4)
  u02  "Payout ratio" = 100 under "2026 (%)"                     -> OK, 100% (minor_units 1000000, exponent 4)
  u03  "Net interest spread" = 1.00% under "2026 (basis points)" -> ABSTAIN A_UNIT_CONFLICT
Deploys contracts/figurelock.py as it is in the repository, requests and reads each page once, and writes
examples/units-studio.json with every transaction hash. Throwaway account, test GEN only.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://brilliantnodes.github.io/figurelock/units/"
PAGES = [
    ("u01", "u01-header-basis-points.html", "Harrowgate Mutual Bank plc", "Net interest spread",
     {"status": "OK", "kind": "PERCENT", "minor_units": "10000", "exponent": 4}),
    ("u02", "u02-header-percent.html", "Brackenmoor Insurance plc", "Payout ratio",
     {"status": "OK", "kind": "PERCENT", "minor_units": "1000000", "exponent": 4}),
    ("u03", "u03-unit-conflict.html", "Ostrava Lane Capital plc", "Net interest spread",
     {"status": "ABSTAIN", "reason": "A_UNIT_CONFLICT"}),
]


def main():
    out = ROOT / "examples" / "units-studio.json"
    code = (ROOT / "contracts" / "figurelock.py").read_text()
    S.make_accounts("fl-units", ["reader"], fund=30)
    rec = {"net": "studio", "started": utc(), "contract_sha256": hashlib.sha256(code.encode()).hexdigest(), "steps": [], "pages": []}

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
    step("deploy FigureLock (units fix)", tx, r, address=fl)
    for rid, (pid, file, entity, metric, want) in enumerate(PAGES):
        spec = {"entity": entity, "metric": metric, "period": "2026", "kind": "PERCENT"}
        tx, r = S.send("reader", fl, "request", [BASE + file, json.dumps(spec)])
        step(f"request {pid}", tx, r, page=BASE + file, spec=spec)
        tx, r = S.send("reader", fl, "read", [rid])
        step(f"read {pid} (validators agree)", tx, r)
        value = S.view(fl, "get_value", [rid])
        got = {k: value.get(k) for k in ("status", "kind", "minor_units", "exponent", "reason")}
        match = all(str(got.get(k)) == str(v) for k, v in want.items())
        rec["pages"].append({"page": pid, "url": BASE + file, "request_id": rid, "expected": want, "value": value, "match": match})
        log(f"{pid}: {json.dumps(got)} expected {json.dumps(want)} -> {'MATCH' if match else 'MISMATCH'}")
        save()
    rec["finished"] = utc()
    rec["all_match"] = all(p["match"] for p in rec["pages"])
    save()
    log(f"all_match={rec['all_match']}")


if __name__ == "__main__":
    main()
