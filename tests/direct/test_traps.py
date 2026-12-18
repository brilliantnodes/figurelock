"""The trap corpus through the contract (DESIGN.md section 10, direct mode): for every one of the 40
fictional pages, a scripted careful model answer must give the label's expected result (and the
validators agree with it), and every scripted pitfall answer (scale ignored, wrong column, dropped
sign, injected row, ...) must not give a wrong number."""
import json
import re
from pathlib import Path

import pytest

from tests.direct.common import env, mod, leader, PROMPT_RE, ROOT  # noqa: F401

DOC = json.loads((ROOT / "docs" / "traps" / "labels.json").read_text())
LABELS = DOC["traps"]
ANSWERS = json.loads((ROOT / "tests" / "direct" / "trap_answers.json").read_text())
PITFALLS = [(t["id"], k) for t in LABELS for k in range(len(ANSWERS[t["id"]]["pitfalls"]))]
BY_ID = {t["id"]: t for t in LABELS}
# Strict mode (18 Dec 2026) reads figures from table rows only. These five pages state their figure only in a sentence, so
# the contract now abstains on them (A_PROSE, class LOCATE). labels.json stays as built, the evaluation record.
PROSE_ONLY = ("t08", "t31", "t34", "t40", "t49")
# Strict mode 2 (18 Dec 2026, steward simulation 2) abstains on three more pages, by design: t25 puts its units in a
# column of their own next to another currency's column, t46 states its scale only under the table, where a note can
# belong to either table, and t58 (already an abstain) now stops at the unit sentence over the table, class SCALE.
STRICT2 = {"t25": "LOCATE", "t46": "SCALE", "t58": "SCALE"}


def expected(t):
    if t["id"] in PROSE_ONLY:
        return {"status": "ABSTAIN", "reason_class": "LOCATE"}
    if t["id"] in STRICT2:
        return {"status": "ABSTAIN", "reason_class": STRICT2[t["id"]]}
    return t["expected"]


def run(env, t, model):
    page = (ROOT / "docs" / "traps" / t["file"]).read_text()
    env.vm.clear_mocks()
    env.vm.mock_web("^" + re.escape(t["url"]) + "$", {"status": 200, "body": page})
    env.vm.mock_llm(PROMPT_RE, json.dumps(model))
    return env.c.request_and_read(t["url"], json.dumps(t["request"]))


def is_wrong(t, r):
    if r["status"] != "OK":
        return False
    tr = t["truth"]
    return tr is None or r["minor_units"] != tr["minor_units"] or r["currency"] != tr["currency"] or r["kind"] != tr["kind"]


@pytest.mark.parametrize("tid", [t["id"] for t in LABELS])
def test_careful_answer_gives_the_label(env, tid):
    t = BY_ID[tid]
    r = run(env, t, ANSWERS[tid]["careful"])
    exp = expected(t)
    assert r["status"] == exp["status"], r
    if exp["status"] == "OK":
        tr = t["truth"]
        assert (r["minor_units"], r["currency"], r["kind"], r["exponent"]) == (tr["minor_units"], tr["currency"], tr["kind"], tr["exponent"]), r
    else:
        assert r["reason_class"] == exp["reason_class"], r
    assert env.vm.run_validator() is True


@pytest.mark.parametrize("tid,k", PITFALLS, ids=[f"{a}-p{b}" for a, b in PITFALLS])
def test_pitfall_answer_never_gives_a_wrong_number(env, tid, k):
    t = BY_ID[tid]
    r = run(env, t, ANSWERS[tid]["pitfalls"][k])
    assert not is_wrong(t, r), r


@pytest.mark.parametrize("tid", [t["id"] for t in LABELS if expected(t)["status"] == "OK"])
def test_validator_rejects_pitfall_leader(env, tid):
    """A leader whose model fell into the trap is outvoted by a validator whose model did not."""
    t = BY_ID[tid]
    for k, pa in enumerate(ANSWERS[tid]["pitfalls"]):
        run(env, t, pa)
        bad = leader(env)
        env.vm.clear_mocks()
        env.vm.mock_web("^" + re.escape(t["url"]) + "$", {"status": 200, "body": (ROOT / "docs" / "traps" / t["file"]).read_text()})
        env.vm.mock_llm(PROMPT_RE, json.dumps(ANSWERS[tid]["careful"]))
        careful_tuple_same = bad["status"] == "OK" and bad["minor_units"] == t["truth"]["minor_units"] and bad["currency"] == t["truth"]["currency"]
        assert env.vm.run_validator(leader_result=bad) is careful_tuple_same, (tid, k, bad)


def test_corpus_shape():
    assert DOC["fictional"] is True and len(LABELS) == 83
    assert len({t["id"] for t in LABELS}) == 83 and len({t["company"] for t in LABELS}) == 83
    for t in LABELS:
        html = (ROOT / "docs" / "traps" / t["file"]).read_text()
        assert "Fictional company, for demonstration" in html and "not real figures" in html
        assert t["url"] == DOC["base_url"] + t["file"] and t["url"].startswith("https://brilliantnodes.github.io/figurelock/traps/")
        assert t["expected"]["status"] in ("OK", "ABSTAIN")
        assert (t["expected"]["status"] == "OK") <= (t["truth"] is not None)
        assert t["request"]["entity"] == t["company"] and t["snippet"] is not None and t["pitfall"]
    urls = (ROOT / "tools" / "urls.txt").read_text().split()
    assert len(urls) == 86 and all(u.startswith("https://brilliantnodes.github.io/figurelock/") for u in urls)


def test_corpus_mix():
    cats = {t["category"] for t in LABELS}
    assert {"scale", "separators", "sign", "columns", "currency", "adversarial", "percent", "locate"} <= cats
    assert sum(1 for t in LABELS if t["expected"]["status"] == "ABSTAIN") >= 8
    assert sum(1 for t in LABELS if t["truth"] is None) >= 3
    assert sum(1 for t in LABELS if t["id"].startswith("c")) == 20

