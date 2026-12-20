"""Fixtures for FigureLock v3 direct-mode tests. Fictional companies and pages; test GEN only."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = os.environ.get("FL3_CONTRACT", str(ROOT / "contracts" / "figurelock_v3_1.py"))
PROMPT_RE = r"(?s).*You check one claim about a web page.*"
URL = "https://ir.vellacourt-foods.example.com/results/2026.html"
URL_RE = r"^https://ir\.vellacourt-foods\.example\.com/"
ENTITY = "Vellacourt Foods plc"
REVIEWER = "0x" + "7" * 40


def pure():
    src = Path(CONTRACT).read_text().replace("from genlayer import *", "")
    src = src[:src.index("# ------------------------------------------------------------------ the non-deterministic half")]
    ns = {"__name__": "v3pure"}
    exec(compile(src, CONTRACT, "exec"), ns)
    return ns


def table_page(rows, caption="Consolidated income statement (in € thousands)", head=("", "2026", "2025"), before="", after="",
               entity=ENTITY) -> str:
    th = "<tr>" + "".join(f"<th>{c}</th>" for c in head) + "</tr>"
    trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    cap = f"<caption>{caption}</caption>" if caption else ""
    return (f"<html><body><div>Fictional company, for demonstration.</div><h1>{entity}</h1><h2>Annual results 2026</h2>"
            f"{before}<table>{cap}{th}{trs}</table>{after}</body></html>")


REV_PAGE = table_page([("Revenue", "12,450", "11,980"), ("Operating profit", "1,817", "1,690"), ("Earnings per share (€)", "0.45", "0.41")])


def claim(**kw) -> dict:
    c = {"url": URL, "entity": ENTITY, "label": "Revenue", "period": "2026", "printed": "12,450", "decimal": ".",
         "amount": "12450000", "unit": "EUR", "scale": 3}
    c.update(kw)
    return c


def cj(**kw) -> str:
    return json.dumps(claim(**kw))


class E:
    pass


@pytest.fixture
def env(direct_vm, direct_deploy):
    direct_vm.warp("2026-12-20T18:00:00.000000Z")
    e = E()
    e.vm = direct_vm
    e.c = direct_deploy(CONTRACT, REVIEWER)
    return e


def serve(e, page=REV_PAGE, answer="YES", status=200):
    e.vm.clear_mocks()
    e.vm.mock_web(URL_RE, {"status": status, "body": page})
    if answer is not None:
        e.vm.mock_llm(PROMPT_RE, answer if answer.startswith("{") or answer.startswith("garbage") else json.dumps({"answer": answer}))


def leader(e) -> dict:
    return dict(e.vm._captured_validators[-1][0])
