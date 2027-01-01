"""The research agent: which searches it makes."""
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.agents.research import ResearchAgent  # class under test
from ramayana_rag.retrieval.hierarchical import Look  # what a search returns


class Search:  # stands in for the real one
    """Remembers what was searched and finds nothing."""

    def __init__(self):  # nothing asked yet
        """Begin with an empty list."""
        self.asked = []  # filled by the searches

    def look(self, query, kanda=None):  # one search
        """Remember the words."""
        self.asked.append(query)  # as they came
        return Look([], [], [])  # nothing found

    def collect(self, looks):  # reading list
        """Return no paragraphs."""
        return []  # nothing to read


def searched(question: str) -> tuple[list[str], Board]:  # one run
    """Return the searches made for a question, and the board."""
    search, board = Search(), Board(question)  # nothing real
    ResearchAgent(search).run(board)  # as the orchestrator does
    return sorted(search.asked), board  # searches run side by side, so their order is not fixed


def test_a_question_with_a_place_is_also_searched_without_it():  # the place drew the search away from the argument
    asked, board = searched("How do Rama and Bharata argue at Chitrakuta?")  # two people and a place
    assert asked == sorted(["How do Rama and Bharata argue at Chitrakuta?", "How do Rama and Bharata argue?", "How do Rama argue?", "How do Bharata argue?"])  # with the place, without it, and for each
    assert board.sides == ["How do Rama argue at Chitrakuta?", "How do Bharata argue at Chitrakuta?"]  # the writer is told the whole question


def test_other_questions_are_searched_as_before():  # no needless search
    assert searched("Why did King Dasaratha die?")[0] == ["Why did King Dasaratha die?"]  # one subject
    assert len(searched("How do Sita and Lakshmana each persuade Rama?")[0]) == 3  # the question and both sides
