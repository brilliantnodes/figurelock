"""FigureLock v3 end to end in direct mode: claims, verdicts, consensus, review."""
import json

import pytest

from tests.v3_1.common_v31 import env, serve, cj, claim, leader, table_page, REV_PAGE, REVIEWER  # noqa: F401


def test_match(env):
    serve(env)
    r = env.c.check(cj())
    assert r["verdict"] == "MATCH" and r["final"] == "MATCH" and r["minor_units"] == "1245000000" and r["exponent"] == 2
    assert r["line"] == "Revenue | 12,450 | 11,980"
    assert env.vm.run_validator() is True
    assert env.c.get_count() == 1 and env.c.get_final(0) == "MATCH"


def test_model_no_goes_to_person(env):
    serve(env, answer="NO")
    r = env.c.check(cj())
    assert r["verdict"] == "UNCLEAR" and r["reason"] == "MODEL_NO" and r["final"] == "UNCLEAR_PENDING"


@pytest.mark.parametrize("raw", ['{"answer": "yes please"}', '{"verdict": "YES"}', "garbage"])
def test_bad_model_answer_is_unclear(env, raw):
    serve(env, answer=raw)
    assert env.c.check(cj())["reason"] == "MODEL_ERROR"


def test_no_match_without_model(env):
    serve(env, answer=None)
    r = env.c.check(cj(printed="12,460", amount="12460000"))
    assert r["verdict"] == "NO_MATCH" and r["model"] == ""
    assert env.vm.run_validator() is True


def test_fetch_failure_unclear(env):
    serve(env, status=404)
    assert env.c.check(cj())["reason"] == "FETCH"


def test_refused_claims(env):
    serve(env)
    for bad in (dict(amount="1245000"), dict(unit="XYZ"), dict(scale=4), dict(printed="12,45"), dict(url="http://x.example.com/"),
                dict(unit="PERCENT", scale=3), dict(printed="1.5", amount="1500", unit="JPY", scale=0, decimal=",")):
        with pytest.raises(Exception):
            env.c.check(cj(**bad))
    with pytest.raises(Exception):
        env.c.check(json.dumps({**claim(), "extra": 1}))


def test_validator_whose_model_says_no_rejects_match(env):
    serve(env)
    env.c.check(cj())
    serve(env, answer="NO")
    assert env.vm.run_validator() is False


def test_validator_with_changed_page_rejects_match(env):
    serve(env)
    env.c.check(cj())
    serve(env, page=REV_PAGE.replace("12,450", "12,460"))
    assert env.vm.run_validator() is False


def test_unclear_agrees_with_unclear(env):
    serve(env, answer="UNCLEAR")
    env.c.check(cj())
    serve(env, answer="NO")
    assert env.vm.run_validator() is True


def test_lying_leader_match_rejected(env):
    serve(env, answer="NO")
    env.c.check(cj())
    ld = leader(env)
    assert ld["verdict"] == "UNCLEAR"
    # a validator whose model says YES does not agree with an UNCLEAR leader
    serve(env, answer="YES")
    assert env.vm.run_validator() is False


def test_review_flow(env):
    serve(env, answer="UNCLEAR")
    env.c.check(cj())
    with pytest.raises(Exception):
        env.c.review(0, "MATCH", "checked by hand")  # not the reviewer
    env.vm.sender = bytes.fromhex(REVIEWER[2:])
    r = env.c.review(0, "NO_MATCH", "the page shows the budget column")
    assert r["final"] == "REVIEWED_NO_MATCH"
    with pytest.raises(Exception):
        env.c.review(0, "MATCH", "again")


def test_review_refuses_match(env):
    serve(env)
    env.c.check(cj())
    env.vm.sender = bytes.fromhex(REVIEWER[2:])
    with pytest.raises(Exception):
        env.c.review(0, "NO_MATCH", "no")


def test_preview(env):
    r = env.c.preview(REV_PAGE, cj())
    assert r["verdict"] == "PASS"
    assert env.c.preview(REV_PAGE, cj(amount="1"))["verdict"] == "REFUSED"
