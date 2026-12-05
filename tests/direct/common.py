"""Shared fixtures and builders for FigureLock's direct-mode tests.

Everything here is fictional: the companies, their pages and their figures. Only test GEN.

FL_CONTRACT points the tests at another copy of the contract (tools/mutate.py uses it).
The parser fixture `P` executes the contract's own copy of the parser block (no GenLayer
imports), so parser tests also run against a mutated contract.
"""
import json
import os
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = os.environ.get("FL_CONTRACT", str(ROOT / "contracts" / "figurelock.py"))
GATE = os.environ.get("FL_GATE", str(ROOT / "contracts" / "examples" / "covenant_gate.py"))
BEGIN = "# ==== figurelock_parse: begin"
END = "# ==== figurelock_parse: end ===="
PROMPT_RE = r"(?s).*You point at one figure on a web page.*"
URL = "https://ir.vellacourt-foods.example.com/results/2026.html"
URL_RE = r"^https://ir\.vellacourt-foods\.example\.com/"
ENTITY = "Vellacourt Foods plc"
DEPLOY = "2026-12-05T10:00:00.000000Z"


def ts(s: str) -> int:
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def iso(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def parser_namespace(path: str = CONTRACT) -> types.SimpleNamespace:
    src = Path(path).read_text()
    block = src[src.index(BEGIN):src.index(END) + len(END)]
    ns = {"__name__": "figurelock_parse_block"}
    exec(compile(block, path + ":parser", "exec"), ns)
    return types.SimpleNamespace(**ns)


@pytest.fixture(scope="session")
def P():
    return parser_namespace()


def spec(**kw) -> dict:
    s = {"entity": ENTITY, "metric": "Revenue", "period": "2026", "decimal": "."}
    s.update(kw)
    return s


def sj(**kw) -> str:
    return json.dumps(spec(**kw))


def answer(quote, value, column="", scale="", currency="", found=True) -> dict:
    return {"found": found, "quote": quote, "value": value, "column": column, "scale": scale, "currency": currency}


def table_page(rows, caption="Consolidated income statement (in € thousands)", head=("", "2026", "2025"), before="", after="",
               entity=ENTITY) -> str:
    """A small fictional results page. rows: list of row tuples (first cell = label)."""
    th = "<tr>" + "".join(f"<th>{c}</th>" for c in head) + "</tr>"
    trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    cap = f"<caption>{caption}</caption>" if caption else ""
    return (f"<html><body><div>Fictional company, for demonstration.</div><h1>{entity}</h1><h2>Annual results 2026</h2>"
            f"<p>Operating margin for the year: 14.6%.</p>{before}<table>{cap}{th}{trs}</table>{after}</body></html>")


REV_ROWS = [("Revenue", "12,450", "11,980"), ("Operating profit", "1,817", "1,690")]
REV_PAGE = table_page(REV_ROWS)
REV_OK = answer("Revenue | 12,450 | 11,980", "12,450", "2026", "in € thousands")
REV_MINOR = "1245000000"


class E:
    pass


def make_env(direct_vm, direct_deploy):
    direct_vm.warp(DEPLOY)
    c = direct_deploy(CONTRACT)
    e = E()
    e.vm, e.c, e.now = direct_vm, c, ts(DEPLOY)
    return e


@pytest.fixture
def env(direct_vm, direct_deploy):
    return make_env(direct_vm, direct_deploy)


@pytest.fixture
def mod(env):
    for m in list(sys.modules.values()):
        if getattr(m, "FigureLock", None) is not None and hasattr(m, "_consensus_read"):
            return m
    raise RuntimeError("contract module not found")


def serve(e, page=REV_PAGE, model=REV_OK, url_re=URL_RE, status=200):
    """Replace every mock: the page at url_re and the model's answer (a dict, a raw string, or None for no model)."""
    e.vm.clear_mocks()
    e.vm.mock_web(url_re, {"status": status, "body": page})
    if model is not None:
        e.vm.mock_llm(PROMPT_RE, model if isinstance(model, str) else json.dumps(model))


def warp(e, seconds: int):
    e.now += seconds
    e.vm.warp(iso(e.now))


def read_new(e, page=REV_PAGE, model=REV_OK, url=URL, **kw):
    serve(e, page, model)
    return e.c.request_and_read(url, sj(**kw))


def leader(e) -> dict:
    """The leader's packed result captured from the last non-deterministic block."""
    return dict(e.vm._captured_validators[-1][0])
