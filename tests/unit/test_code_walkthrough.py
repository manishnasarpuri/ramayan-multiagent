"""The code walkthrough points to the right lines, and its diagrams and tables belong together."""
import importlib.util  # loads a program from the docs folder
import re  # finds steps
from pathlib import Path  # locates the documents

DOCS = Path(__file__).resolve().parents[2] / "docs"  # the docs folder
_spec = importlib.util.spec_from_file_location("walkthrough_lines", DOCS / "walkthrough_lines.py")  # it is no part of the app
lines = importlib.util.module_from_spec(_spec)  # an empty module
_spec.loader.exec_module(lines)  # filled
TEXT = lines.DOCUMENT.read_text(encoding="utf-8")  # as it is read by people


def test_every_line_number_is_right():  # after every change of the code
    assert lines.refreshed(TEXT) == TEXT, "run: python docs/walkthrough_lines.py"  # one command repairs it


def test_every_step_is_in_a_diagram_and_in_a_table():  # none is forgotten
    drawn = re.findall(r"\"([A-Z]\d+) · ", TEXT)  # in the diagrams
    listed = re.findall(r"^\| ([A-Z]\d+) \|", TEXT, re.MULTILINE)  # in the tables
    assert len(drawn) > 100 and sorted(drawn) == sorted(listed) and len(set(drawn)) == len(drawn)  # each exactly once


def test_every_arrow_leads_to_a_box():  # a wrong name would draw an empty one
    for drawing in re.findall(r"```mermaid\n(.*?)```", TEXT, re.DOTALL):  # one after the other
        boxes = set(re.findall(r"^    (\w+)[\[{(]+\"", drawing, re.MULTILINE))  # names with a text
        arrows = [line for line in drawing.splitlines() if "-->" in line or ".->" in line]  # lines that connect them
        ends = {name for line in arrows for name in re.findall(r"(?:^\s*|> )(\w+)(?= -|$)", line)}  # names at both ends
        assert ends == boxes and "end" not in boxes  # every box is connected, none is unknown, and none has the forbidden name


def test_every_link_was_understood():  # a link in another form would never be refreshed
    assert TEXT.count("](../src/") == len(lines.LINK.findall(TEXT))  # all of them


def test_a_target_that_is_gone_is_noticed():  # instead of pointing somewhere else
    code = ["class A:", "    def run(self):", "        return 1", "class B:", "    def run(self):", "        if ready:", "LIMIT: int = 3"]  # two functions of one name
    assert [lines.line_of(code, target) for target in ("A.run", "B.run", "B.run > if ready", "LIMIT")] == [2, 5, 6, 7]  # each its own
    for gone in ("C.run", "A.walk", "B.run > while"):  # a class, a function and a condition
        try:  # it must not be found
            lines.line_of(code, gone)  # look for it
        except LookupError:  # as wanted
            continue  # the next one
        raise AssertionError(gone)  # it was found by mistake
