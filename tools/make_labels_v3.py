#!/usr/bin/env python3
"""labels-v3.json: the labels for the post-audit evaluation (frozen and hashed before its Studio runs).

Built from docs/traps/labels.json as generated now (83 pages: the 75 of v1 plus t56-t63 from the final audit),
with the label classes of labels-v2.json (independent label check) and these changes:
  t42  answerable (since the audit, a quarter column is never a candidate, so FigureLock reads the full year)
  t56, t57, t63 answerable; t58-t61 ambiguous (no safe single answer); t62 answerable, v1 abstains.
    python tools/make_labels_v3.py
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUR = ROOT / "docs" / "traps" / "labels.json"
V2 = ROOT / "docs" / "traps" / "labels-v2.json"
NEW_CLASS = {"t42": "answerable", "t56": "answerable", "t57": "answerable", "t63": "answerable", "t58": "ambiguous", "t59": "ambiguous",
             "t60": "ambiguous", "t61": "ambiguous", "t62": "answerable_v1_abstains"}


def main():
    cur = json.loads(CUR.read_text())
    v2 = {t["id"]: t for t in json.loads(V2.read_text())["traps"]}
    for t in cur["traps"]:
        o = v2.get(t["id"], {})
        for k in ("label_class", "spec_hands_over", "exclude_from_error_size", "excluded_reason", "check_note"):
            if k in o:
                t[k] = o[k]
        if t["id"] == "t53":
            t["truth"] = None
        if t["id"] in NEW_CLASS:
            t["label_class"] = NEW_CLASS[t["id"]]
        t.setdefault("spec_hands_over", "")
        t.setdefault("exclude_from_error_size", False)
        assert t.get("label_class"), t["id"]
    cur["corpus"] = "FigureLock trap corpus, labels v3 (post-audit: 83 pages; v2 classes plus the final-audit pages)"
    cur["derived_from"] = {"labels_v2_sha256": hashlib.sha256(V2.read_bytes()).hexdigest(), "generated_labels_sha256": hashlib.sha256(CUR.read_bytes()).hexdigest()}
    out = ROOT / "docs" / "traps" / "labels-v3.json"
    out.write_text(json.dumps(cur, indent=1, ensure_ascii=False) + "\n")
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    (ROOT / "docs" / "traps" / "labels-v3.sha256").write_text(h + "  docs/traps/labels-v3.json\n")
    print("labels-v3.json", h)


if __name__ == "__main__":
    main()
