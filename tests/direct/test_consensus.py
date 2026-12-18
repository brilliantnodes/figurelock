"""Consensus (DESIGN.md section 7): the validator checks the leader's shape, checks the leader's
evidence on its own copy of the page without a model, re-derives blind with its own model and
accepts only an identical canonical tuple. Lying leaders, invented evidence, validators that see
another page or whose model points elsewhere."""
import json

import pytest

from tests.direct.common import (  # noqa: F401
    env, mod, serve, read_new, sj, answer, table_page, leader, URL, URL_RE, PROMPT_RE, REV_PAGE, REV_OK, REV_MINOR,
)


def first(env, **kw):
    r = read_new(env, **kw)
    return r, leader(env)


def test_honest_leader_accepted(env):
    first(env)
    assert env.vm.run_validator() is True


def test_validator_with_another_quote_same_cell_accepts(env):
    first(env)
    serve(env, model=answer("Revenue|12,450|11,980 (copied with other spacing)", "12,450", "", ""))
    assert env.vm.run_validator() is True


def test_prose_page_both_abstain_and_agree(env):
    page = table_page([], before="<p>Revenue for 2026 was €12.45 million.</p>")
    first(env, page=page, model=answer("Revenue for 2026 was €12.45 million.", "€12.45 million"))
    serve(env, page=page, model=answer("2026 was €12.45 million", "12.45"))
    assert env.vm.run_validator() is True


def test_validator_whose_model_picks_another_figure_rejects(env):
    first(env)
    serve(env, model=answer("Operating profit | 1,817 | 1,690", "1,817", "2026", "in € thousands"))
    env.vm  # same page, the validator's model points at another row (which fails the label check: an ABSTAIN)
    assert env.vm.run_validator() is False


def test_validator_seeing_a_changed_page_rejects(env):
    first(env)
    serve(env, page=REV_PAGE.replace("12,450", "12,460"), model=answer("Revenue | 12,460 | 11,980", "12,460", "2026", "in € thousands"))
    assert env.vm.run_validator() is False


def test_validator_whose_page_fails_rejects_an_ok(env):
    first(env)
    serve(env, status=503)
    assert env.vm.run_validator() is False


def test_lying_leader_right_span_wrong_number(env):
    _r, ld = first(env)
    for wrong in ("124500000", "1245000", "-1245000000", "1245000001", "0"):
        bad = dict(ld)
        bad["minor_units"] = wrong
        assert env.vm.run_validator(leader_result=bad) is False


def test_lying_leader_wrong_currency_or_kind(env):
    _r, ld = first(env)
    bad = dict(ld)
    bad["currency"] = "USD"
    assert env.vm.run_validator(leader_result=bad) is False
    bad = dict(ld)
    bad.update({"kind": "PERCENT", "currency": "", "exponent": 4})
    assert env.vm.run_validator(leader_result=bad) is False


def test_leader_with_invented_evidence_rejected(env, mod):
    """The tuple is right and the validator's own model agrees with it: only the evidence check can reject."""
    _r, ld = first(env)
    bad = dict(ld)
    ev = dict(ld["evidence"])
    ev["value"] = "12,460"
    bad["evidence"], bad["evidence_sha256"] = ev, mod.sha(mod._canon(ev))
    assert env.vm.run_validator(leader_result=bad) is False
    assert env.vm.run_validator(leader_result=ld) is True


def test_prose_page_abstains_and_a_forged_ok_is_rejected(env, mod):
    """Strict mode (18 Dec 2026): a figure stated only in a sentence is never stored. The leader abstains, and a leader
    that claims an OK for it is rejected."""
    page = table_page([], before="<p>Revenue for 2026 was €12.45 million.</p>")
    first(env, page=page, model=answer("Revenue for 2026 was €12.45 million.", "€12.45 million"))
    ld = leader(env)
    assert ld["status"] == "ABSTAIN" and ld["reason"] == "A_PROSE", ld
    assert env.vm.run_validator(leader_result=ld) is True
    bad = dict(ld)
    bad.update({"status": "OK", "kind": "AMOUNT", "minor_units": "1245000000", "currency": "EUR", "exponent": 2, "reason": "",
                "reason_class": ""})
    assert env.vm.run_validator(leader_result=bad) is False


def test_evidence_check_runs_before_the_model(env, mod):
    _r, ld = first(env)
    bad = dict(ld)
    ev = dict(ld["evidence"])
    ev["value"] = "11,980"
    bad["evidence"], bad["evidence_sha256"] = ev, mod.sha(mod._canon(ev))
    env.vm.clear_mocks()
    env.vm.mock_web(URL_RE, {"status": 200, "body": REV_PAGE})
    env.vm._llm_mocks_hit.clear()
    env.vm.mock_llm(PROMPT_RE, json.dumps(REV_OK))
    assert env.vm.run_validator(leader_result=bad) is False
    assert not env.vm._llm_mocks_hit  # the model was never asked
    assert env.vm.run_validator(leader_result=ld) is True
    assert env.vm._llm_mocks_hit


def test_leader_evidence_pointing_at_another_figure_rejected(env, mod):
    _r, ld = first(env)
    bad = dict(ld)
    ev = {"quote": "Revenue | 12,450 | 11,980", "value": "11,980", "column": "2025", "scale": "in € thousands", "currency": ""}
    bad["evidence"], bad["evidence_sha256"] = ev, mod.sha(mod._canon(ev))
    assert env.vm.run_validator(leader_result=bad) is False


def test_evidence_hash_must_match(env):
    _r, ld = first(env)
    bad = dict(ld)
    bad["evidence_sha256"] = "0" * 64
    assert env.vm.run_validator(leader_result=bad) is False


@pytest.mark.parametrize("field,value", [
    ("status", "MAYBE"),
    ("status", None),
    ("kind", 5),
    ("minor_units", 1245000000),
    ("minor_units", "01245"),
    ("minor_units", "-0"),
    ("minor_units", "12.5"),
    ("minor_units", ""),
    ("minor_units", str(10 ** 30 + 1)),
    ("exponent", "2"),
    ("exponent", True),
    ("exponent", 3),
    ("currency", "XYZ"),
    ("reason", "A_KIND"),
    ("reason_class", "SCALE"),
    ("evidence", "quote"),
    ("evidence", {"quote": "q"}),
    ("evidence", {"quote": 1, "value": "", "column": "", "scale": "", "currency": ""}),
    ("page_sha256", "xyz"),
    ("page_sha256", 5),
])
def test_malformed_leader_results(env, field, value):
    _r, ld = first(env)
    bad = dict(ld)
    bad[field] = value
    assert env.vm.run_validator(leader_result=bad) is False


def test_missing_fields_and_non_dict(env):
    _r, ld = first(env)
    bad = dict(ld)
    del bad["reason_class"]
    assert env.vm.run_validator(leader_result=bad) is False
    assert env.vm.run_validator(leader_result="OK") is False
    assert env.vm.run_validator(leader_result=None) is False


def test_leader_error_rejected(env):
    first(env)
    assert env.vm.run_validator(leader_error=Exception("boom")) is False


def test_evidence_too_long_rejected(env, mod):
    _r, ld = first(env)
    bad = dict(ld)
    ev = dict(ld["evidence"])
    ev["quote"] = "q" * 401
    bad["evidence"], bad["evidence_sha256"] = ev, mod.sha(mod._canon(ev))
    assert env.vm.run_validator(leader_result=bad) is False
    ev = dict(ld["evidence"])
    ev["scale"] = "s" * 161
    bad["evidence"], bad["evidence_sha256"] = ev, mod.sha(mod._canon(ev))
    assert env.vm.run_validator(leader_result=bad) is False


def test_ok_without_currency_rejected(env):
    _r, ld = first(env)
    bad = dict(ld)
    bad.update({"currency": "", "exponent": 0})
    assert env.vm.run_validator(leader_result=bad) is False


def test_abstain_shapes(env, mod):
    read_new(env, model={"found": False})
    ld = leader(env)
    assert ld["status"] == "ABSTAIN" and ld["reason_class"] == "LOCATE"
    assert env.vm.run_validator() is True
    for field, value in (("minor_units", "5"), ("currency", "EUR"), ("exponent", 2), ("kind", "AMOUNT"), ("reason", "U_FETCH"),
                         ("reason", "A_NOPE"), ("reason", "")):
        bad = dict(ld)
        bad[field] = value
        assert env.vm.run_validator(leader_result=bad) is False, field
    bad = dict(ld)
    bad.update({"status": "UNREADABLE"})
    assert env.vm.run_validator(leader_result=bad) is False


def test_validator_ok_against_leader_abstain(env):
    read_new(env, model={"found": False})
    serve(env)
    assert env.vm.run_validator() is False


def test_unreadable_agreement(env):
    serve(env, status=404)
    env.c.request_and_read(URL, sj())
    assert leader(env)["reason"] == "U_FETCH"
    assert env.vm.run_validator() is True
    serve(env, page="<p>nothing</p>")
    assert env.vm.run_validator() is True  # ENTITY against FETCH: both non-OK, they agree


def test_any_non_ok_agrees_with_any_non_ok(env, mod):
    read_new(env, model=answer("Revenue | 12,450 | 11,980", "11,980", "2025"))  # LOCATE
    assert leader(env)["reason_class"] == "LOCATE"
    serve(env, page=REV_PAGE.replace("11,980", "11,980").replace("12,450", "12,4\u06650"), model=answer("x", "12,4\u06650"))
    assert env.vm.run_validator() is True  # FORMAT against LOCATE
    serve(env, status=500)
    assert env.vm.run_validator() is True  # FETCH against LOCATE


def test_ok_never_agrees_with_non_ok(env):
    first(env)
    serve(env, model={"found": False})
    assert env.vm.run_validator() is False
    read_new(env, model={"found": False})
    serve(env)
    assert env.vm.run_validator() is False


def test_agree_function(env, mod):
    ok_ = {"status": "OK", "kind": "AMOUNT", "minor_units": "5", "currency": "EUR", "exponent": 2, "reason_class": ""}
    ab1 = {"status": "ABSTAIN", "kind": "", "minor_units": "0", "currency": "", "exponent": 0, "reason_class": "SCALE"}
    ur = {"status": "UNREADABLE", "kind": "", "minor_units": "0", "currency": "", "exponent": 0, "reason_class": "FETCH"}
    assert mod._agree(ab1, ur) and mod._agree(ur, ab1) and mod._agree(ok_, dict(ok_))
    assert not mod._agree(ok_, ab1) and not mod._agree(ab1, ok_)
    assert not mod._agree(ok_, dict(ok_, minor_units="6")) and not mod._agree(ok_, dict(ok_, currency="USD"))


@pytest.mark.parametrize("change", [
    {"currency": "XYZ"}, {"exponent": 3}, {"currency": "", "exponent": 0}, {"reason": "A_KIND", "reason_class": "KIND"},
    {"minor_units": "01"}, {"minor_units": "-0"}, {"minor_units": str(10 ** 30 + 1)}, {"kind": "RATIO"},
])
def test_check_rejects_bad_ok(env, mod, change):
    _r, ld = first(env)
    with pytest.raises(Exception):
        mod._check(dict(ld, **change))


@pytest.mark.parametrize("change", [
    {"minor_units": "5"}, {"currency": "EUR"}, {"exponent": 2}, {"kind": "AMOUNT"}, {"reason": "A_NOPE"}, {"reason_class": "SCALE"},
    {"status": "UNREADABLE"},
])
def test_check_rejects_bad_abstain(env, mod, change):
    read_new(env, model={"found": False})
    ld = leader(env)
    with pytest.raises(Exception):
        mod._check(dict(ld, **change))


def test_check_rejects_long_evidence(env, mod):
    _r, ld = first(env)
    for k, n in (("quote", 401), ("value", 161)):
        ev = dict(ld["evidence"])
        ev[k] = "x" * n
        with pytest.raises(Exception):
            mod._check(dict(ld, evidence=ev, evidence_sha256=mod.sha(mod._canon(ev))))


def test_validator_survives_a_crash_in_its_own_reading(env, mod, monkeypatch):
    first(env)
    monkeypatch.setattr(mod, "_reading_from", lambda *a: {"status": "broken"})
    assert env.vm.run_validator() is False


def test_stored_result_is_the_checked_one(env, mod):
    r, ld = first(env)
    assert mod._check(ld) == ld | {"minor_units": REV_MINOR}
    assert r["minor_units"] == ld["minor_units"]


def test_tuple_compares_integers(env, mod):
    a = {"status": "OK", "kind": "AMOUNT", "minor_units": "100", "currency": "EUR", "exponent": 2, "reason_class": ""}
    assert mod._tuple(a) == ("OK", "AMOUNT", 100, "EUR", 2, "")


def test_one_nondet_block_per_transaction(env):
    env.vm.clear_validators()
    read_new(env)
    assert len(env.vm._captured_validators) == 1
