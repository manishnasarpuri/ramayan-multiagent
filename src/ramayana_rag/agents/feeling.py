"""The feeling agent: finds the paragraphs in which the book itself shows strong feelings, so that a thoughtful answer need not invent any. It uses no language model."""
import re  # finds whole words
from collections import Counter  # counts words of a feeling

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.retrieval.aliases import strip_diacritics  # plain letters

MOST_MARKED = 8  # paragraphs pointed out to the writer
MOST_FEELINGS = 2  # feelings named for one paragraph
FEELINGS = {  # beginnings of words by which the translation shows a feeling
    "grief": ("grief", "griev", "sorrow", "wept", "weep", "tears", "lament", "wail", "mourn", "anguish", "afflict", "sob", "distress", "woe", "miser"),  # sadness
    "anger": ("anger", "angry", "wrath", "rage", "enrag", "fury", "furious", "indignant", "incens"),  # anger
    "love": ("love", "loving", "belov", "affection", "tender", "devot", "embrac", "dear", "cherish"),  # love and devotion
    "joy": ("joy", "delight", "rejoic", "happy", "happiness", "glad", "bliss"),  # happiness
    "fear": ("fear(?!less)", "afraid", "terror", "terrif", "trembl", "dread", "frighten", "alarm"),  # fear
    "shame and regret": ("shame", "asham", "repent", "remorse", "regret", "disgrace"),  # looking back
    "wonder": ("wonder", "amaz", "astonish", "marvel", "enchant"),  # surprise
    "hope and courage": ("hope(?!less)", "courage", "fearless", "resolv", "dauntless", "undaunted"),  # looking ahead
}
_HINTS = re.compile(r"\b(?:hearts?|soul|feel\w*|felt|agitat\w*|troubled|perturb\w*|apprehens\w*|anxi\w*|suffer\w*|pain\w*|bitter\w*|cruel\w*|desir\w*|long(?:s|ed|ing) (?:for|to)|compassion\w*|pity|pitiful|merc\w*|despair\w*|despond\w*|overcome|overwhelm\w*|delud\w*|infatuat\w*|jealous\w*|env(?:y|ious)|pride|proud|content\w*|satisf\w*|pleas\w*|smil\w*|laugh\w*|sigh\w*|faint\w*|swoon\w*|pale|cried|cry|shudder\w*|hair (?:standing|stood|stand)|passion\w*|calm|seren\w*|peace\w*|gratitude|grateful|respect\w*|reveren\w*|humbl\w*)\b")  # weaker signs, enough to support a sentence but not to mark a paragraph
_PATTERNS = {feeling: re.compile(rf"\b(?:{'|'.join(starts)})\w*") for feeling, starts in FEELINGS.items()}  # one search for each


def feelings_in(text: str) -> Counter:  # pure function
    """Return how many words of each feeling a text holds."""
    plain = strip_diacritics(text)  # small plain letters
    return Counter({feeling: count for feeling, pattern in _PATTERNS.items() if (count := len(pattern.findall(plain)))})  # only those that occur


def shows_feeling(text: str) -> bool:  # pure function
    """Return True when a paragraph gives any sign of what somebody feels."""
    return bool(feelings_in(text) or _HINTS.search(strip_diacritics(text)))  # strong or weak


class FeelingAgent:  # one job: where the book is moving
    """Marks the paragraphs with the strongest feelings on the board."""

    def run(self, board: Board) -> None:  # beside the coverage agent
        """Write the numbers of the marked paragraphs, as the writer sees them, with their feelings."""
        found = [(number, feelings_in(hit.text), len(hit.text.split())) for number, hit in enumerate(board.evidence, 1)]  # in the order they will be read
        strong = [(sum(counts.values()) / (words + 40) / (1 + number / 60), number, counts) for number, counts, words in found if sum(counts.values()) > 1]  # many such words in little text; the first chapters fit the question best
        marked = sorted(sorted(strong, key=lambda item: -item[0])[:MOST_MARKED], key=lambda item: item[1])  # the strongest, in reading order
        board.feelings = [(number, [feeling for feeling, _ in counts.most_common(MOST_FEELINGS)]) for _, number, counts in marked]  # for the writer
        lines = [f"- {self._place(board, number)}: {' and '.join(names)}" for number, names in board.feelings]  # for people
        question_log.step("Feeling", f"{len(lines)} paragraphs show strong feelings" if lines else "no paragraph shows strong feelings", *lines)  # the result
        board.trace.append(f"feeling: {len(lines)} moving paragraphs marked")  # for the page

    @staticmethod  # needs no instance state
    def _place(board: Board, number: int) -> str:  # from its number to its place
        """Return where a paragraph stands in the book."""
        hit = board.evidence[number - 1]  # counted from 1
        return f"{hit.kanda} {hit.sarga}:{hit.para_start}"  # as in the citations
