"""FigureLock v3 live attack on GenLayer Studio: deploy once, one check per battery case, results to a JSON file.
Usage: python tools/v3_live.py BATTERY.json COMMIT OUT.json [workers]
Throwaway Studio accounts (keys kept outside the repo by tools/studio.py); test GEN only."""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main(battery, commit, out, workers=4):
    B = json.loads(Path(battery).read_text())
    roles = ["owner"] + [f"w{i}" for i in range(workers)]
    S.make_accounts("figurelock-v3", roles)
    reviewer = S.ACCTS["owner"][1].address
    code = (ROOT / "contracts" / "figurelock_v3.py").read_text()
    tx, addr, res = S.deploy("owner", code, [reviewer])
    S.log(f"deployed {addr} tx {tx} {res}")
    base = f"https://raw.githubusercontent.com/brilliantnodes/figurelock/{commit}/"
    results, lock = [], threading.Lock()
    queue = list(B["cases"])

    def worker(role):
        while True:
            with lock:
                if not queue:
                    return
                k = queue.pop(0)
            claim = dict(k["claim"], url=base + k["page"])
            t0 = time.time()
            try:
                txh, r = S.send(role, addr, "check", [json.dumps(claim)])
                err = ""
            except Exception as e:  # recorded, never retried
                txh, r, err = "", None, repr(e)[:300]
            row = {"id": k["id"], "truth": k["truth"], "note": k["note"], "tx": str(txh), "result": r, "error": err,
                   "seconds": round(time.time() - t0)}
            with lock:
                results.append(row)
                S.log(f"{k['id']} {k['truth']} -> {json.dumps(r)[:200] if r is not None else err}")
                Path(out).write_text(json.dumps({"contract": addr, "deploy_tx": str(tx), "commit": commit, "battery": battery,
                                                 "results": sorted(results, key=lambda x: x["id"])}, indent=1, default=str))

    ts = [threading.Thread(target=worker, args=(f"w{i}",)) for i in range(workers)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    S.log("done")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 4)
