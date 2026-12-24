"""The wisdom agent: finds the paragraphs in which the book itself teaches something, so that the learnings of a thoughtful answer come from the book. It uses no language model."""
import re  # finds the wording of a teaching

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.retrieval.aliases import strip_diacritics  # plain letters

MOST_MARKED = 5  # paragraphs pointed out to the writer
MOST_WORDS = 14  # of a teaching shown in the log
_PERSON = r"(?:man|men|woman|women|wife|wives|husband|kings?|monarch|prince|sons?|father|mother|brothers?|friends?|warrior|hero|sages?|servant|minister|messenger|guest|enemy|foe|people|person)"  # people in general
_THING = r"(?:duty|virtue|truth|righteousness|dharma|anger|grief|sorrow|fate|destiny|patience|forgiveness|happiness|prosperity|success|friendship|courage|despair|wrath|desire|pride|fortune)"  # what teachings are about
_TEACHING = re.compile(  # a sentence that holds for everybody, not only for the people of the story
    r"\b(?:(?:he|she|those|they|one|whoever|whosoever) who(?:se)?\b(?! (?:have|has|had) been)[^.;?!]{3,160}\b(?:is|are|does|do|will|shall|should|must|never|obtains?|attains?|falls?|goes|suffers?|reaps?|becomes?|has|have|perish(?:es)?|enjoys?)\b"  # he who ... obtains
    rf"|(?:an?|every|no|wise|virtuous) (?:\w+ )?{_PERSON} (?:who|should|must|is|are|does|do|never|always|ought|cannot|can|may)\b"  # a son must
    r"|(?:the )?(?:wise|virtuous|good) (?:should|must|never|always|do|are|hold|say|declare)\b"  # the wise say
    rf"|{_THING} (?:is|are|destroys?|brings?|leads?|robs?|consumes?|conquers?|makes?)\b"  # grief destroys
    r"|there is (?:no|nothing)\b[^.;?!]{0,80}\b(?:greater|higher|more|equal|like|than|superior)\b"  # there is no greater sin
    r"|one should|it is (?:the|an?|our|thy|my) (?:\w+ )?duty)")  # rules
_VALUES = re.compile(r"\b(?:duty|duties|virtue|virtuous|truth|righteous\w*|dharma|wise|wisdom|fate|destiny|sin|sinful|honou?r|patience|forgive\w*|promise|vow|obedience|loyal\w*|friendship|compassion|justice|proverb|saying)\b")  # what is valued


def teachings_in(text: str) -> list[str]:  # pure function
    """Return the beginnings of the general teachings in a text, in small plain letters."""
    plain = " ".join(re.sub(r"-\s*\n\s*(?=[a-z])", "", strip_diacritics(text)).split())  # split words joined, one line
    return [" ".join(plain[match.start():].split()[:MOST_WORDS]) for match in _TEACHING.finditer(plain)]  # with what follows


class WisdomAgent:  # one job: where the book teaches
    """Marks the paragraphs with the clearest teachings on the board."""

    def run(self, board: Board) -> None:  # beside the coverage and feeling agents
        """Write the numbers of the marked paragraphs, as the writer sees them."""
        found = []  # weight, number and first teaching
        for number, hit in enumerate(board.evidence, 1):  # in the order they will be read
            teachings = teachings_in(hit.text)  # none in most paragraphs
            if teachings:  # something general is said
                values = min(len(_VALUES.findall(strip_diacritics(hit.text))), 4)  # a list of virtues is not more of a teaching
                found.append(((2 * len(teachings) + values) / (len(hit.text.split()) + 60) / (1 + number / 60), number, teachings[0]))  # much in little text; the first chapters fit the question best
        marked = sorted(sorted(found, reverse=True)[:MOST_MARKED], key=lambda item: item[1])  # the clearest, in reading order
        board.teachings = [number for _, number, _ in marked]  # for the writer
        lines = [f"- {hit.kanda} {hit.sarga}:{hit.para_start}: \"{words} ...\"" for _, number, words in marked for hit in [board.evidence[number - 1]]]  # for people
        question_log.step("Wisdom", f"{len(lines)} paragraphs teach something" if lines else "no paragraph teaches something in general words", *lines)  # the result
        board.trace.append(f"wisdom: {len(lines)} teaching paragraphs marked")  # for the page
