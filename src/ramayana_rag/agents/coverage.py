"""The coverage agent: checks whether everybody the question names appears in what was found. It uses no language model."""
import re  # finds whole words

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.retrieval.aliases import canonical_name, strip_diacritics, variants_of  # spellings of names
from ramayana_rag.retrieval.parts import names  # who the question is about


class CoverageAgent:  # one job: finding gaps before anything is written
    """Compares the names in the question with the paragraphs on the board."""

    def __init__(self, known: set[str], named: set[str] | None = None) -> None:  # injected
        """Keep the words of the book and those that are names, in plain small letters, so that nothing else is searched for again."""
        self._known = known  # words that occur somewhere in the book
        self._named = known if named is None else named  # a capital letter in the question does not make a name

    def run(self, board: Board) -> list[str]:  # called after every search
        """Return the names that occur in the book but not in the paragraphs found."""
        words = set(re.findall(r"\w+", strip_diacritics(" ".join(hit.search_text for hit in board.evidence))))  # everything that will be read
        asked = [(name, set(variants_of(canonical_name(name)))) for name in names(board.question)]  # with other spellings
        asked = [(name, spellings) for name, spellings in asked if spellings & self._named or not spellings & self._known]  # without ordinary words such as "Ferryman"
        missing = [name for name, spellings in asked if spellings & self._known and not spellings & words]  # in the book, but not found
        unknown = [name for name, spellings in asked if not spellings & self._known]  # nowhere in the book
        found = [name for name, _ in asked if name not in missing and name not in unknown]  # all is well
        question_log.step("Coverage", f"found in the paragraphs: {', '.join(found) or 'no name to look for'}", *([f"! not found yet: {', '.join(missing)}"] if missing else []), *([f"! not in this book at all: {', '.join(unknown)}"] if unknown else []))  # the verdict
        board.trace.append(f"coverage: {'missing ' + ', '.join(missing) if missing else 'every name was found'}")  # for the page
        return missing  # the research agent looks again
