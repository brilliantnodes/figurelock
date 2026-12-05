#!/usr/bin/env python3
"""Copy lib/figurelock_parse.py (the pure parser and verifier) into contracts/figurelock.py
between its markers, byte for byte. tests/direct/test_build.py fails if the two drift.

    python tools/sync_parser.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BEGIN = "# ==== figurelock_parse: begin"
END = "# ==== figurelock_parse: end ===="


def block(text: str) -> str:
    a = text.index(BEGIN)
    b = text.index(END) + len(END)
    return text[a:b]


def main():
    lib = (ROOT / "lib" / "figurelock_parse.py").read_text()
    c = ROOT / "contracts" / "figurelock.py"
    src = c.read_text()
    new = src.replace(block(src), block(lib))
    if new != src:
        c.write_text(new)
        print("contracts/figurelock.py updated from lib/figurelock_parse.py")
    else:
        print("already in sync")


if __name__ == "__main__":
    main()
