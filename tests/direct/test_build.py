"""The contract carries the parser byte for byte; the files have what Studio needs."""
import os
from pathlib import Path

import pytest

from tests.direct.common import ROOT, BEGIN, END, CONTRACT

# under tools/mutate.py the tests run against a mutant: the drift check would catch every parser mutant
# for free, so it stands aside and the behavioural tests must do the catching
MUTATING = "FL_CONTRACT" in os.environ

DEPENDS = '# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }'


def block(text):
    return text[text.index(BEGIN):text.index(END) + len(END)]


@pytest.mark.skipif(MUTATING, reason="mutation run")
def test_parser_copies_are_identical():
    lib = block((ROOT / "lib" / "figurelock_parse.py").read_text())
    assert block((ROOT / "contracts" / "figurelock.py").read_text()) == lib


def test_evaluation_contracts_clean_pages_like_figurelock():
    """Designs A, B, D keep the parser block they were measured with; its page cleaning must equal FigureLock's."""
    import types
    lib_ns = {}
    exec(compile(block((ROOT / "lib" / "figurelock_parse.py").read_text()), "lib", "exec"), lib_ns)
    page = (ROOT / "docs" / "traps" / "c03-control.html").read_text()
    for rel in ("contracts/eval/naive_number.py", "contracts/eval/tolerant_number.py", "contracts/eval/structured_number.py"):
        ns = {}
        exec(compile(block((ROOT / rel).read_text()), rel, "exec"), ns)
        for f in sorted((ROOT / "docs" / "traps").glob("t*.html"))[::7] + [ROOT / "docs" / "traps" / "c03-control.html"]:
            h = f.read_text()
            assert ns["clean_page"](ns["html_to_text"](h)) == lib_ns["clean_page"](lib_ns["html_to_text"](h)), (rel, f.name)


def test_depends_header():
    for rel in ("contracts/figurelock.py", "contracts/eval/naive_number.py", "contracts/eval/tolerant_number.py", "contracts/examples/covenant_gate.py"):
        assert (ROOT / rel).read_text().splitlines()[0] == DEPENDS, rel


def test_lib_has_no_genlayer_import():
    lib = (ROOT / "lib" / "figurelock_parse.py").read_text()
    assert "genlayer" not in lib.split(BEGIN)[1].split("def ")[0]
    assert "from genlayer" not in lib and "import genlayer" not in lib


def test_one_nondet_block_in_source():
    src = Path(CONTRACT).read_text() if Path(CONTRACT).name == "figurelock.py" else (ROOT / "contracts" / "figurelock.py").read_text()
    assert src.count("gl.vm.run_nondet_unsafe(") == 1
    assert "float(" not in block(src) and "float(" not in src
