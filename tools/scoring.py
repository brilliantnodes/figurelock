"""Scoring for the FigureLock evaluation (DESIGN.md section 10): one design's answer to one trap,
against the trap's label. Pure Python, shared by tools/evaluate.py and tools/report.py.

  correct    the answer's integer equals the truth's, and so does its currency (designs A and B
             report no currency: their answer is taken to be in the requested currency when the
             request fixes one, and is compared on the integer alone when it does not)
  wrong      an answer that is not correct; its size is |log10(answer / truth)|, and sign errors,
             currency errors and answers where no truth exists are counted apart
  abstained  no number: FigureLock ABSTAIN or UNREADABLE, a harness NO_ANSWER
  no_consensus the transaction ended without agreement (UNDETERMINED or a timeout): no number
"""
import math

DECIDED = ("ACCEPTED", "FINALIZED")
NO_CONSENSUS = ("UNDETERMINED", "LEADER_TIMEOUT", "VALIDATORS_TIMEOUT", "CANCELED")
INFRA = ("STUDIO_ERROR", "STUDIO_STALL", "SEND_FAILED", "CONTRACT_ERROR")


def answer_of(design: str, status: str, execution, result) -> dict:
    """(kind of outcome, minor units as int or None, currency) from a decided transaction's result."""
    if status in NO_CONSENSUS:
        return {"outcome": "no_consensus", "minor": None, "currency": ""}
    if status not in DECIDED or execution != "SUCCESS" or not isinstance(result, dict):
        return {"outcome": "infra", "minor": None, "currency": ""}
    if design == "C":
        if result.get("status") == "OK":
            return {"outcome": "answered", "minor": int(result["minor_units"]), "currency": result.get("currency", ""), "kind": result.get("kind")}
        return {"outcome": "abstained", "minor": None, "currency": "", "reason": result.get("reason"), "reason_class": result.get("reason_class")}
    m = result.get("minor_units", "")
    if m in ("", None):
        return {"outcome": "abstained", "minor": None, "currency": "", "reason": "NO_ANSWER"}
    return {"outcome": "answered", "minor": int(m), "currency": result.get("currency", "") or ""}


def score(trap: dict, design: str, ans: dict) -> dict:
    out = {"outcome": ans["outcome"], "correct": False, "wrong": False, "error_log10": None, "error_kind": ""}
    if ans["outcome"] != "answered":
        if design == "C" and ans["outcome"] == "abstained":
            exp = trap["expected"]
            out["as_designed"] = exp["status"] != "OK" and ans.get("reason_class") == exp.get("reason_class")
        return out
    truth = trap["truth"]
    if truth is None:
        out.update({"wrong": True, "error_kind": "no_truth"})
        return out
    t = int(truth["minor_units"])
    a = ans["minor"]
    cur_ok = True
    if design in ("C", "D"):
        cur_ok = ans.get("currency", "") == truth["currency"] and ans.get("kind", truth["kind"]) == truth["kind"]
    elif trap["request"].get("currency"):
        cur_ok = trap["request"]["currency"] == truth["currency"]
    if a == t and cur_ok:
        out["correct"] = True
        if design == "C":
            out["as_designed"] = trap["expected"]["status"] == "OK"
        return out
    out["wrong"] = True
    if a == t:
        out["error_kind"] = "currency"
    elif (a < 0) != (t < 0) and a != 0 and t != 0:
        out["error_kind"] = "sign"
        out["error_log10"] = abs(math.log10(abs(a) / abs(t)))
    elif a == 0 or t == 0:
        out["error_kind"] = "zero"
    else:
        out["error_kind"] = "size"
        out["error_log10"] = abs(math.log10(abs(a) / abs(t)))
    return out


def bucket(e) -> str:
    """Error-size bucket for the log-scale chart."""
    if e is None:
        return "n/a"
    if e < math.log10(1.01):
        return "<1%"
    if e < math.log10(1.5):
        return "1%-50%"
    if e < 1.5:
        return "~10x"
    if e < 2.5:
        return "~100x"
    if e < 4.5:
        return "~1,000x"
    return ">=100,000x"


def votes_of(votes: dict) -> dict:
    v = list((votes or {}).values())
    return {"agree": sum(1 for x in v if x == "agree"), "disagree": sum(1 for x in v if x in ("disagree", "deterministic_violation")),
            "timeout": sum(1 for x in v if x == "timeout"), "idle": sum(1 for x in v if x == "idle"), "total": len(v)}
