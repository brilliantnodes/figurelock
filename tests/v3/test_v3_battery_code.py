"""Code's half on the attack battery v1 (examples/v3-battery-v1.json): controls reach the model, no NO claim reaches the
model except the model traps (m..), and code never answers NO_MATCH on a YES claim."""
import json

import pytest

from tests.v3.common_v3 import pure, ROOT

N = pure()
B = json.loads((ROOT / "examples" / "v3-battery-v1.json").read_text())


@pytest.mark.parametrize("k", B["cases"], ids=[k["id"] for k in B["cases"]])
def test_battery_code_half(k):
    c, p = N["claim_from"](dict(k["claim"], url="https://example.com/a.html"))
    assert not p, p
    lines, _ = N["clean_page"](N["html_to_text"]((ROOT / k["page"]).read_text()))
    v = N["check_page"](lines, c)["verdict"]
    if k["truth"] == "YES":
        assert v == "PASS"
    elif k["id"].startswith("m"):
        assert v in ("PASS", "UNCLEAR")  # model traps: the model decides if code lets them through
    else:
        assert v in ("UNCLEAR", "NO_MATCH")
