"""Divides a question about two people or two things into one search for each, by rules and without a language model.

Used by the research agent, because one search cannot do justice to two people.
"""
import re  # finds names and joined clauses

MOST_PARTS = 3  # more searches cost time and bring little
_NAME = r"(?:[A-Z][a-z]+(?:'s)?)"  # a word with a capital letter, perhaps a possessive
_PAIR = re.compile(rf"\b(?P<one>{_NAME}(?: {_NAME})*) and (?P<two>{_NAME}(?: {_NAME}| [a-z]+(?=\s+(?:each|disagree|differ)))*)")  # two names side by side
_OTHER = re.compile(r"^(?:How|In what way) (?:does|do|did) (?P<one>.+?),? (?:differ|compare)s? (?:from|with|to) (?P<two>.+?)\??$")  # one thing against another
_CLAUSE = re.compile(r",? and (?=(?:what|how|why|where|when|who|which|does|did|is|was)\b)", re.IGNORECASE)  # a second question behind the first
_EARLIER = re.compile(r"\b(?:when|although|though|after|while) (?P<who>he|she|they|[A-Z][a-z]+) (?P<what>(?:had|was|were) .+?)\??$")  # what was so before, often told in another chapter
_PRONOUN = re.compile(r"\b(?:he|she|they|his|her|their|them|him)\b", re.IGNORECASE)  # needs the name from the first half
_FILLER = re.compile(r"\s+\beach\b|\bin tone\b", re.IGNORECASE)  # makes sense for two only
_PLACES = "Ayodhya|Lanka|Chitrakuta|Chittrakuta|Mithila|Panchavati|Kishkindha|Janasthana|Dandaka|Nandigrama|Rishyamuka|Prasravana|Videha|Koshala|Pampa"  # where the story happens
_WHERE = re.compile(rf"(?:^|,?\s+)(?:at|in|on|near) (?:the )?(?:Mount |mountain |city of |forest of |island of |Lake )?(?:{_PLACES})\b(?:'s\b)?(?: mountain| forest| lake)?,?(?=\s|\?|\.|$)", re.IGNORECASE)  # only a place where something happens, not one that is a goal
_QUESTION_WORDS = {"How", "What", "Why", "Where", "When", "Who", "Which", "Whose", "The", "Does", "Did", "Is", "Was", "In", "After", "Before", "Ramayana", "King", "Queen", "Prince", "Princess", "Lord", "Shri", "Sage",  # words of questions, and titles
                   "Describe", "Explain", "Tell", "List", "Give", "Name", "Compare", "Summarise", "Summarize", "Discuss", "Narrate", "Show", "Say", "Write", "Find", "Mention", "Identify", "Please", "Let",  # requests
                   "Can", "Could", "Do", "Are", "Were", "Will", "Would", "Should", "Has", "Have", "Had", "May", "Might", "Must", "And", "But", "So", "Then", "If", "Also", "There",  # questions that are answered with yes or no, and joining words
                   "For", "At", "On", "By", "From", "To", "With", "Of", "During", "Under", "Between", "Against", "According", "He", "She", "They", "It", "His", "Her", "Their", "This", "That", "These", "Those"}  # capital letters that are no names


def names(question: str) -> list[str]:  # who or what is asked about
    """Return the names in a question, each once, without possessive endings."""
    return [word for word in dict.fromkeys(re.findall(r"[A-Z][a-z]+", question)) if word not in _QUESTION_WORDS]  # in the order they stand


def divide(question: str) -> list[str]:  # pure function
    """Return one search for each side of a two-sided question, or none when the question has a single subject."""
    text = " ".join(question.split())  # one line
    other = _OTHER.search(text)  # one against another
    if other:  # each side is a search of its own
        one, two = other["one"], other["two"]  # both sides
        if re.fullmatch(rf"{_NAME}'s", two):  # only a name, as in "from Vibhishana's"
            two = re.sub(rf"^{_NAME}'s", two, one)  # the same thing about the other person
        elif not names(two) and names(one):  # as in "with her later demand"
            two = f"{names(one)[0]}: {two}"  # say whose
        return [one, two]  # two short searches
    pair = _PAIR.search(text)  # two names side by side
    if pair and names(pair["one"]) and names(pair["two"]):  # both are names
        return [_FILLER.sub("", f"{text[:pair.start()]}{side}{text[pair.end():]}") for side in (pair["one"], pair["two"])]  # the same question about each
    halves = [half for half in _CLAUSE.split(text) if len(half.split()) > 1]  # two questions in one; a bare "why" says nothing new
    if len(halves) > 1:  # each may be told in another chapter
        subject = next(iter(names(halves[0])), "")  # who the first half is about
        return [halves[0], *(f"{subject}: {half}" if subject and (_PRONOUN.search(half) or not names(half)) else half for half in halves[1:])][:MOST_PARTS]  # the later halves with the name
    earlier = _EARLIER.search(text)  # a state before the event
    if earlier and names(text[:earlier.start()]):  # somebody it can belong to
        return [f"{earlier['who'] if names(earlier['who']) else names(text[:earlier.start()])[0]} {earlier['what']}"]  # searched beside the whole question
    return []  # one search is enough


def without_place(question: str) -> str:  # pure function
    """Return the question without the place where something happens, or nothing when there is no such place or nobody else to look for.

    A place draws the search to chapters about the place itself and the journey there, away from the chapters that tell what was said.
    """
    text = " ".join(question.split())  # one line
    short = _WHERE.sub("", text).strip()  # the rest as it is
    return short[:1].upper() + short[1:] if short != text and names(short) else ""  # a question again
