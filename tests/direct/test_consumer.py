"""Composition: CovenantGate (contracts/examples/covenant_gate.py) reads FigureLock with
gl.get_contract_at(...).view().get_value(id) and pays only on an OK, fresh AMOUNT in the agreed
currency at or above the threshold.

Direct mode runs one contract per VM storage; here FigureLock and the gate each get their own
storage manager, and a call hook routes the gate's cross-contract view to the FigureLock
instance (the reply is encoded exactly as GenVM's sub-VM result: a code byte, then calldata)."""
import json

import pytest

from tests.direct.common import CONTRACT, GATE, DEPLOY, URL, REV_PAGE, REV_OK, answer, serve, sj, ts, iso
from tests.direct.conftest import to_hex

FL_ADDR = "0x" + "fa" * 20
G = 10**18


class Env:
    pass


class Hook:
    def __init__(self, fl):
        self.fl, self.calls, self.sent = fl, [], []

    def __call__(self, vm, req):
        from genlayer.py import calldata
        if not isinstance(req, dict):
            return None
        if "CallContract" in req:
            d = req["CallContract"]
            self.calls.append((d["address"].as_hex.lower(), d["calldata"]))
            if d["address"].as_hex.lower() != FL_ADDR:
                return bytes([1]) + b"no contract at that address"
            cd = d["calldata"]
            try:
                out = getattr(self.fl, cd["method"])(*cd.get("args", []))
            except Exception as e:
                return bytes([1]) + str(e).encode()
            return bytes([0]) + calldata.encode(out)
        for k in ("EmitExternalMessage", "EthSend", "PostMessage"):
            if k in req:
                d = req[k]
                self.sent.append((d["address"].as_hex.lower(), int(d.get("value", 0))))
                return {"ok": None}
        return None


@pytest.fixture
def w(direct_vm, direct_deploy, direct_alice, direct_bob, direct_charlie):
    from gltest.direct.vm import InmemManager
    direct_vm.warp(DEPLOY)
    e = Env()
    e.vm, e.now = direct_vm, ts(DEPLOY)
    e.fl = direct_deploy(CONTRACT)
    direct_vm._storage = InmemManager()  # the gate gets its own storage; each instance keeps its own manager
    import genlayer.gl.genvm_contracts as gc
    setattr(gc, "__known_contract__", None)  # GenVM allows one contract per module; direct mode loads two
    e.gate = direct_deploy(GATE, FL_ADDR)
    e.hook = Hook(e.fl)
    direct_vm._gl_call_hook = e.hook
    e.funder, e.payee, e.other = direct_alice, direct_bob, direct_charlie
    e.payee_hex = to_hex(direct_bob).lower()
    e.funder_hex = to_hex(direct_alice).lower()
    e.c = e.fl  # for serve()
    return e


def at(w, seconds):
    w.now += seconds
    w.vm.warp(iso(w.now))


def reading(w, page=REV_PAGE, model=REV_OK, **kw):
    kw.setdefault("max_age_minutes", 600)
    serve(w, page, model)
    return w.fl.request_and_read(URL, sj(**kw))["id"]


def open_gate(w, rid, threshold="1000000000", currency="EUR", minutes=60, value=5 * G, spec_sha=None):
    w.vm.sender, w.vm.value = w.funder, value
    try:
        h = spec_sha if spec_sha is not None else w.fl.get_value(rid)["spec_sha256"]
        return w.gate.open(rid, h, threshold, currency, w.payee_hex, minutes)["id"]
    finally:
        w.vm.value = 0


def test_pays_when_revenue_meets_threshold(w):
    rid = reading(w)
    g = open_gate(w, rid, threshold="1245000000")
    w.vm.sender = w.other
    out = w.gate.settle(g)
    assert out["outcome"] == "PAID" and out["to"] == w.payee_hex and out["amount"] == str(5 * G)
    assert out["reading"]["minor_units"] == "1245000000" and out["reading"]["currency"] == "EUR"
    assert w.gate.credit_of(w.payee_hex) == str(5 * G) and w.gate.totals()["escrow"] == "0"
    assert w.hook.calls and w.hook.calls[-1] == (FL_ADDR, {"method": "get_value", "args": [rid]})
    w.vm.sender = w.payee
    assert w.gate.withdraw() == {"amount": str(5 * G)}
    assert w.hook.sent[-1] == (w.payee_hex, 5 * G)
    with pytest.raises(Exception):
        w.gate.withdraw()


def test_refunds_below_threshold(w):
    rid = reading(w)
    g = open_gate(w, rid, threshold="1245000001")
    out = w.gate.settle(g)
    assert out["outcome"] == "BELOW_THRESHOLD" and out["to"] == w.funder_hex
    assert w.gate.get_gate(g)["state"] == "SETTLED"
    with pytest.raises(Exception) as e:
        w.gate.settle(g)
    assert "SETTLED" in str(e.value)


def test_abstain_waits_then_refunds_at_deadline(w):
    rid = reading(w, model=answer("Revenue | 12,450 | 11,980", "11,980", "2025"))  # ABSTAIN (the model pointed at another cell)
    g = open_gate(w, rid, minutes=30)
    with pytest.raises(Exception) as e:
        w.gate.settle(g)
    assert "ABSTAIN" in str(e.value)
    at(w, 30 * 60)
    out = w.gate.settle(g)
    assert out["outcome"] == "REFUNDED_AT_DEADLINE" and out["to"] == w.funder_hex


def test_abstain_then_reread_then_pays(w):
    rid = reading(w, model={"found": False})
    g = open_gate(w, rid, minutes=60)
    at(w, 600)
    serve(w)
    w.fl.read(rid)
    assert w.gate.settle(g)["outcome"] == "PAID"


def test_pending_reading(w):
    serve(w)
    rid = w.fl.request(URL, sj())["id"]
    g = open_gate(w, rid)
    with pytest.raises(Exception) as e:
        w.gate.settle(g)
    assert "PENDING" in str(e.value)


def test_currency_mismatch_never_pays(w):
    rid = reading(w)
    g = open_gate(w, rid, currency="USD", minutes=10)
    with pytest.raises(Exception) as e:
        w.gate.settle(g)
    assert "not USD" in str(e.value)
    at(w, 600)
    assert w.gate.settle(g)["outcome"] == "REFUNDED_AT_DEADLINE"


def test_expired_reading_never_pays(w):
    rid = reading(w, max_age_minutes=5)
    g = open_gate(w, rid, minutes=60)
    at(w, 300)
    with pytest.raises(Exception) as e:
        w.gate.settle(g)
    assert "expired" in str(e.value)
    serve(w)
    w.fl.read(rid)  # a refresh after expiry
    assert w.gate.settle(g)["outcome"] == "PAID"


def test_percent_reading_refused_at_open(w):
    from tests.direct.common import table_page
    rid = reading(w, page=table_page([("EBITDA margin", "18.4%", "17.9%")], caption="Key ratios"),
                  model=answer("EBITDA margin | 18.4% | 17.9%", "18.4%", "2026"), metric="EBITDA margin", kind="PERCENT")
    with pytest.raises(Exception) as e:
        open_gate(w, rid)
    assert "AMOUNT" in str(e.value)


def test_negative_threshold_and_negative_reading(w):
    from tests.direct.common import table_page
    page = table_page([("Operating profit (loss)", "(1,234)", "980")])
    rid = reading(w, page=page, model=answer("Operating profit (loss) | (1,234) | 980", "(1,234)", "2026", "in € thousands"),
                  metric="Operating profit (loss)")
    g = open_gate(w, rid, threshold="-200000000")
    assert w.gate.settle(g)["outcome"] == "PAID"  # -123,400,000 >= -200,000,000 (integers, sign kept)
    g2 = open_gate(w, rid, threshold="0")
    assert w.gate.settle(g2)["outcome"] == "BELOW_THRESHOLD"


@pytest.mark.parametrize("args,msg", [
    ((0, "1", "EUR", None, 60, 0), "send the escrow"),
    ((0, "1.5", "EUR", None, 60, G), "threshold_minor"),
    ((0, "01", "EUR", None, 60, G), "threshold_minor"),
    ((0, 100, "EUR", None, 60, G), "threshold_minor"),
    ((0, "1", "eur", None, 60, G), "three-letter"),
    ((0, "1", "EUR", "0x123", 60, G), "payee"),
    ((0, "1", "EUR", None, 0, G), "deadline_minutes"),
    ((0, "1", "EUR", None, 525601, G), "deadline_minutes"),
    ((7, "1", "EUR", None, 60, G), "no such reading"),
])
def test_open_checks(w, args, msg):
    reading(w)
    rid, th, cur, payee, minutes, value = args
    w.vm.sender, w.vm.value = w.funder, value
    h = w.fl.get_value(0)["spec_sha256"]
    with pytest.raises(Exception) as e:
        w.gate.open(rid, h, th, cur, payee or w.payee_hex, minutes)
    w.vm.value = 0
    assert msg in str(e.value)


def test_spec_hash_must_match(w):
    rid = reading(w)
    with pytest.raises(Exception) as e:
        open_gate(w, rid, spec_sha="0" * 64)
    assert "spec_sha256" in str(e.value)
    g = open_gate(w, rid)
    assert w.gate.get_gate(g)["spec_sha256"] == w.fl.get_value(rid)["spec_sha256"] and w.gate.get_gate(g)["url"] == URL


def test_reading_made_before_the_gate_opened_does_not_count(w):
    rid = reading(w, max_age_minutes=60)
    at(w, 120)
    g = open_gate(w, rid, minutes=180)
    with pytest.raises(Exception) as e:
        w.gate.settle(g)
    assert "before the gate opened" in str(e.value)
    at(w, 3600)
    serve(w)
    w.fl.read(rid)
    assert w.gate.settle(g)["outcome"] == "PAID"


def test_final_reading_refused_at_open(w):
    rid = reading(w, max_age_minutes=0)
    with pytest.raises(Exception) as e:
        open_gate(w, rid)
    assert "never expires" in str(e.value)


def test_payee_must_be_able_to_read(w):
    serve(w)
    rid = w.fl.request(URL, sj(readers=["0x" + "33" * 20]))["id"]
    with pytest.raises(Exception) as e:
        open_gate(w, rid)
    assert "payee cannot read" in str(e.value)
    serve(w)
    rid2 = w.fl.request(URL, sj(readers=[w.payee_hex]))["id"]
    assert open_gate(w, rid2) >= 0


def test_gate_views_and_constructor(w, direct_deploy):
    assert w.gate.totals()["figurelock"].lower() == FL_ADDR
    with pytest.raises(Exception):
        w.gate.get_gate(0)
    import genlayer.gl.genvm_contracts as gc
    setattr(gc, "__known_contract__", None)
    with pytest.raises(Exception):
        direct_deploy(GATE, "not an address")


def test_gate_makes_no_model_call(w):
    src = open(GATE).read()
    assert "exec_prompt" not in src and "nondet" not in src and "run_nondet" not in src
