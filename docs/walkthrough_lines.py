"""Keeps the line numbers in code-walkthrough.md right: python docs/walkthrough_lines.py

Every link of the document says behind its address what stands on the line, such as "Orchestrator.stream > if not board.evidence".
This program looks that up in the code and writes the present line number into the link and into the diagrams.
"""
import re  # finds links and steps
from pathlib import Path  # locates the document and the code

HERE = Path(__file__).resolve().parent  # the docs folder
DOCUMENT = HERE / "code-walkthrough.md"  # what is kept right
CODE = HERE.parent / "src" / "ramayana_rag"  # what it points to
LINK = re.compile(r"\[`(?P<file>[\w.]+):\d+`\]\(\.\./src/ramayana_rag/(?P<path>[\w/.]+)#L\d+ \"(?P<target>[^\"]+)\"\)")  # a link to a line, with what stands there
ROW = re.compile(r"^\| (?P<step>[A-Z]\d+) \| \[`(?P<place>[\w.]+:\d+)`\]", re.MULTILINE)  # a step in a table and its line
NODE = re.compile(r"\"(?P<step>[A-Z]\d+) · [\w.]+:\d+")  # the same step in a diagram


def line_of(lines: list[str], target: str) -> int:  # pure function
    """Return the number of the line that a target such as 'Class.method > text' means; raise LookupError when it is gone."""
    names, _, text = target.partition(" > ")  # where to look, and what for
    at = 0  # from the beginning of the file
    for name in filter(None, names.split(".")):  # a class first, then its method
        kinds = (rf"\s*(?:async )?def {re.escape(name)}\b|\s*class {re.escape(name)}\b", rf"\s*{re.escape(name)}(?:: [^=]+)? = ")  # a function or class, otherwise a constant
        at = next((number for kind in kinds for number in range(at, len(lines)) if re.match(kind, lines[number])), -1)  # the first one from here on
        if at < 0:  # renamed or removed
            raise LookupError(f"there is no {name} for \"{target}\"")  # the document has to be changed by hand
    found = next((number for number in range(at, len(lines)) if text in lines[number]), -1) if text else at  # the text inside it
    if found < 0:  # changed or removed
        raise LookupError(f"nothing holds \"{text}\" for \"{target}\"")  # as above
    return found + 1  # editors count from one


def refreshed(document: str) -> str:  # reads the code, changes nothing
    """Return the document with the present line numbers in every link and diagram."""
    def look_up(match: re.Match) -> str:  # one link
        """Return the link with the line on which its target stands now."""
        number = line_of((CODE / match["path"]).read_text(encoding="utf-8").splitlines(), match["target"])  # in the present code
        return f"[`{match['file']}:{number}`](../src/ramayana_rag/{match['path']}#L{number} \"{match['target']}\")"  # the same link

    document = LINK.sub(look_up, document)  # tables and text first
    places = {row["step"]: row["place"] for row in ROW.finditer(document)}  # where each step stands
    return NODE.sub(lambda node: f"\"{node['step']} · {places[node['step']]}", document)  # then the diagrams


if __name__ == "__main__":  # after a change of the code
    before = DOCUMENT.read_text(encoding="utf-8")  # as it is
    after = refreshed(before)  # as it should be
    DOCUMENT.write_text(after, encoding="utf-8")  # keep it
    print("line numbers were changed" if after != before else "all line numbers were right")  # what happened
