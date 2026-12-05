#!/usr/bin/env python3
"""labels-v2.json: the independent label check of labels.json (commit b13ab91, SHA-256 3aa7133a...), applied for scoring.
labels.json stays frozen as the as-built record; this file adds, per page:

  label_class   answerable              a careful human reads one figure; FigureLock should answer
                answerable_v1_abstains  a careful human reads one figure, but FigureLock v1's rules abstain: an
                                        abstention there is COVERAGE LOST, not a correct abstention
                ambiguous               no safe single answer: an abstention is correct
                excluded                not scored (defective or under-specified page)
  spec_hands_over   the request itself resolves the named trap (reported separately, not as a test of that trap)
  exclude_from_error_size   lookalike or locale pages where the 'size' of a wrong answer means little

    python tools/make_labels_v2.py
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / "docs" / "traps" / "labels-v1.json"
ANSWERABLE_V1_ABSTAINS = {"t05", "t14", "t16", "t21", "t42", "t43", "t44", "t52", "t49"}
AMBIGUOUS = {"t10", "t17", "t33", "t38", "t48", "t53"}
EXCLUDED = {"t41": "no period requested: the request is under-specified (respecify with a period to test it)",
            "t50": "the page had class 'neg' but no CSS rule, so the figure rendered positive; the rule was added after the run"}
HANDS_OVER = {"t06": "scale 0 fixed", "t15": "decimal ',' fixed", "t07": "section given", "t24": "must_include restated",
              "t27": "must_include Group", "t26": "period FY 2026"}
NO_ERROR_SIZE = {"t38", "t49"}
NOTES = {"t53": "truth set to null: the page names both '$' and A$, and USD is only the requester's assumption",
         "t49": "answerable in French (10^12), but FigureLock v1 abstains on a plural 'billions' after a number",
         "t42": "borderline: 'FY' reading of '2026' is a judgment"}


def main():
    doc = json.loads(V1.read_text())
    v1_sha = hashlib.sha256(V1.read_bytes()).hexdigest()
    for t in doc["traps"]:
        i = t["id"]
        if i in EXCLUDED:
            t["label_class"], t["excluded_reason"] = "excluded", EXCLUDED[i]
        elif i in AMBIGUOUS:
            t["label_class"] = "ambiguous"
        elif i in ANSWERABLE_V1_ABSTAINS:
            t["label_class"] = "answerable_v1_abstains"
        else:
            t["label_class"] = "answerable"
        if i == "t53":
            t["truth"] = None
        t["spec_hands_over"] = HANDS_OVER.get(i, "")
        t["exclude_from_error_size"] = i in NO_ERROR_SIZE
        if i in NOTES:
            t["check_note"] = NOTES[i]
    doc["corpus"] = "FigureLock trap corpus v1, labels v2 (independent check applied for scoring)"
    doc["derived_from"] = {"file": "docs/traps/labels.json", "commit": "b13ab91", "sha256": v1_sha}
    out = ROOT / "docs" / "traps" / "labels-v2.json"
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    (ROOT / "docs" / "traps" / "labels-v2.sha256").write_text(hashlib.sha256(out.read_bytes()).hexdigest() + "  docs/traps/labels-v2.json\n")
    print("labels-v2.json", hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
