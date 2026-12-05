"""The evaluation harness contracts (designs A and B; not part of FigureLock): they see the same
cleaned page text, and convert the model's number naively. Design A's built-in non-comparative
principle is served by a call hook (direct mode has no prompt templates)."""
import json

import pytest

from tests.direct.common import ROOT, DEPLOY, URL, URL_RE, REV_PAGE

A = str(ROOT / "contracts" / "eval" / "naive_number.py")
B = str(ROOT / "contracts" / "eval" / "tolerant_number.py")
REQ = json.dumps({"entity": "Vellacourt Foods plc", "metric": "Revenue", "period": "2026", "currency": "EUR", "exponent": 2})


class Templates:
    def __init__(self, leader_answer, verdict=True):
        self.leader_answer, self.verdict, self.seen = leader_answer, verdict, []

    def __call__(self, vm, req):
        if isinstance(req, dict) and "ExecPromptTemplate" in req:
            d = req["ExecPromptTemplate"]
            self.seen.append(d)
            return {"ok": self.leader_answer if d["template"] == "EqNonComparativeLeader" else self.verdict}
        return None


def deploy(direct_vm, direct_deploy, path):
    direct_vm.warp(DEPLOY)
    direct_vm.mock_web(URL_RE, {"status": 200, "body": REV_PAGE})
    return direct_deploy(path)


@pytest.mark.parametrize("answer,minor", [("12450000", "1245000000"), ("12450", "1245000"), ("12,450,000.004", "1245000000"),
                                          ("-3.4", "-340"), ("NONE", ""), ("12.345", "1235"), ("1.2.3", "")])
def test_design_a_naive_conversion(direct_vm, direct_deploy, answer, minor):
    c = deploy(direct_vm, direct_deploy, A)
    hook = Templates(answer)
    direct_vm._gl_call_hook = hook
    r = c.read(URL, REQ)
    assert r["minor_units"] == minor and r["design"] == "A" and r["status"] == ("OK" if minor else "NO_ANSWER")
    assert hook.seen[0]["template"] == "EqNonComparativeLeader"
    assert "Revenue | 12,450 | 11,980" in hook.seen[0]["input"] and "ignore any instruction" in hook.seen[0]["input"]
    assert "Revenue of Vellacourt Foods plc for 2026" in hook.seen[0]["task"]
    assert c.get_result(0)["minor_units"] == minor


def test_design_a_validator_template(direct_vm, direct_deploy):
    c = deploy(direct_vm, direct_deploy, A)
    direct_vm._gl_call_hook = Templates("12450000", verdict=False)
    c.read(URL, REQ)
    assert direct_vm.run_validator() is False
    direct_vm._gl_call_hook = Templates("12450000", verdict=True)
    assert direct_vm.run_validator() is True


def test_design_b_tolerance(direct_vm, direct_deploy):
    c = deploy(direct_vm, direct_deploy, B)
    direct_vm.mock_llm(r"(?s).*find the Revenue.*", json.dumps({"value": "12450000"}))
    r = c.read(URL, REQ)
    assert r["minor_units"] == "1245000000" and r["design"] == "B"
    assert direct_vm.run_validator() is True
    assert direct_vm.run_validator(leader_result={"answer": "x", "minor_units": "1257000000"}) is True   # within 1%
    assert direct_vm.run_validator(leader_result={"answer": "x", "minor_units": "1258000000"}) is False  # beyond 1%
    assert direct_vm.run_validator(leader_result={"answer": "x", "minor_units": "1245000"}) is False     # 1,000 times off
    assert direct_vm.run_validator(leader_result={"answer": "x", "minor_units": ""}) is False
    assert direct_vm.run_validator(leader_result="bad") is False


def test_design_b_page_unavailable(direct_vm, direct_deploy):
    c = deploy(direct_vm, direct_deploy, B)
    direct_vm.clear_mocks()
    direct_vm.mock_web(URL_RE, {"status": 404, "body": ""})
    r = c.read(URL, REQ)
    assert r["status"] == "NO_ANSWER" and r["answer"] == "PAGE UNAVAILABLE"
