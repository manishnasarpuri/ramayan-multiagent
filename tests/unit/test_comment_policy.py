"""Enforces the comment policy: every line of code carries a comment."""
import io  # wraps source text for the tokenizer
import tokenize  # splits source into tokens with line numbers
from pathlib import Path  # path handling for the file walk

ROOT = Path(__file__).resolve().parents[2]  # project root, two levels above this file
SCAN_DIRS = ("src", "eval", "tests")  # folders the policy covers
CLOSERS = {")", "]", "}"}  # tokens allowed to stand alone on a line
SKIP_TYPES = {  # token types that never count as code
    tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,  # layout tokens
    tokenize.COMMENT, tokenize.ENDMARKER, tokenize.ENCODING,  # comments and markers
}


def python_files():  # lists the files to scan
    """Return every .py file under the scanned folders."""
    found = []  # collects the matching paths
    for name in SCAN_DIRS:  # visit each covered folder
        found.extend(sorted((ROOT / name).rglob("*.py")))  # add its python files
    return [p for p in found if ".venv" not in p.parts]  # drop any virtualenv files


def docstring_lines(tokens):  # finds exempt docstring lines
    """Return line numbers occupied by docstring tokens."""
    lines = set()  # line numbers inside docstrings
    prev_significant = None  # last meaningful token seen before the current one
    for tok in tokens:  # walk all tokens in order
        starts_statement = prev_significant is None or prev_significant.type in (  # string opens a statement
            tokenize.INDENT, tokenize.NEWLINE, tokenize.DEDENT,  # after a block or line end
        )
        if tok.type == tokenize.STRING and starts_statement:  # a bare string statement is a docstring
            lines.update(range(tok.start[0], tok.end[0] + 1))  # mark every line of it
        if tok.type not in (tokenize.NL, tokenize.COMMENT):  # ignore noise tokens
            prev_significant = tok  # remember this token
    return lines  # hand back the exempt line numbers


def uncommented_lines(path):  # finds offending lines in one file
    """Return line numbers of code lines in a file that lack a comment."""
    source = path.read_text(encoding="utf-8")  # read the file text
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))  # tokenize it
    skip = docstring_lines(tokens)  # docstring lines are exempt
    code, commented = {}, set()  # code tokens per line, lines holding a comment
    for tok in tokens:  # classify each token
        if tok.type == tokenize.COMMENT:  # a comment token
            commented.add(tok.start[0])  # that line has a comment
        elif tok.type not in SKIP_TYPES:  # a real code token
            for line in range(tok.start[0], tok.end[0] + 1):  # every line it spans
                code.setdefault(line, []).append(tok)  # record it against the line
    bad = []  # lines that break the policy
    for line, toks in sorted(code.items()):  # check each code line
        if line in skip or line in commented:  # exempt or already commented
            continue  # nothing to report
        if all(t.string in CLOSERS for t in toks):  # only closing brackets
            continue  # exempt by policy
        bad.append(line)  # code with no comment
    return bad  # hand back the offending line numbers


def test_every_code_line_has_a_comment():  # the policy test
    """Fail if no files are found or any code line lacks a comment."""
    files = python_files()  # gather the files to scan
    assert files, "no Python files found under src/, eval/ and tests/"  # empty scan fails
    problems = []  # human readable failures
    for path in files:  # scan each file
        for line in uncommented_lines(path):  # each offending line
            problems.append(f"{path.relative_to(ROOT)}:{line}")  # record file and line
    assert not problems, "uncommented code lines: " + ", ".join(problems)  # report all
