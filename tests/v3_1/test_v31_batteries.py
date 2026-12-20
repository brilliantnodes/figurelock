"""v3.1 code half on battery v1 (own traps) and the independent attack 1 traps: no false claim reaches the model or
gets MATCH-able, no true claim gets NO_MATCH; known lost true claims are listed."""
import json

import pytest

from tests.v3_1.common_v31 import pure, ROOT

N = pure()
B = json.loads((ROOT / "examples" / "v3-battery-v1.json").read_text())
_ns = {"__name__": "traps_data"}
exec(compile((ROOT / "tools" / "v3_attack1_traps.py").read_text().split("if __name__")[0], "traps", "exec"), _ns)
CASES = [(k["id"], k["truth"], (ROOT / k["page"]).read_text(), k["claim"]) for k in B["cases"]]
CASES += [("A:" + k["id"], k["truth"], k["html"], k["claim"]) for k in _ns["TRAPS"]]
LOST_TRUE = {"c09", "c10", "A:nm01", "A:nm02", "A:nm03", "A:nm04", "A:nm05", "A:ok02"}


@pytest.mark.parametrize("cid,truth,html,claim", CASES, ids=[x[0] for x in CASES])
def test_code_half(cid, truth, html, claim):
    c, p = N["claim_from"](dict(claim, url="https://example.com/a.html"))
    assert not p, p
    v = N["check_html"](html, c)["verdict"]
    if truth == "NO":
        assert v in ("UNCLEAR", "NO_MATCH")
    elif cid in LOST_TRUE:
        assert v == "UNCLEAR"
    else:
        assert v == "PASS"


def test_crash_inputs_do_not_raise():
    for h in _ns.get("CRASHES", []):
        html = h[1] if isinstance(h, (list, tuple)) else h
        N["page_text"](html)
