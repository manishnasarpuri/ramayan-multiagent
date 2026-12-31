"""Deterministic citation helpers; no model call.

Used by the checker agent: checks every citation and quotation, line by line while the writer goes on.
"""
import re  # pattern matching for tags and quotes
import unicodedata  # strips diacritics before comparing
from dataclasses import dataclass  # result record

_TAG = re.compile(r"\[([A-Za-z]+ \d+:\d+(?:-\d+)?)\]")  # matches [Kanda 12:4] and [Kanda 12:4-6]
_BRACKET = re.compile(r"\[([^\[\]]*\d+:\d+[^\[\]]*)\]")  # any bracket that holds something like 12:4, however it is written
_REFERENCE = re.compile(r"(?:([A-Za-z]+) )?(\d+):(\d+)(?:-(\d+))?")  # one reference inside a bracket; the kanda may be left out
_SPACES = re.compile(r"[\u00a0\u2000-\u200b\u202f\u2060]+")  # special spaces some models put inside a tag
_DASHES = re.compile(r"\s*[\u2010-\u2015\u2212-]\s*")  # every dash a range may be written with
_QUOTE = re.compile(r'["\u201c]([^"\u201c\u201d]{3,})["\u201d]')  # a straight or curly double-quoted phrase of three or more characters
_ELLIPSIS = re.compile(r"\u2026|\.{2,}")  # marks where a quotation skips words
_SPLIT = re.compile(r"(?<=[.!?])\s+(?!\[)")  # sentence end, but a following tag stays with its sentence
LONG_WORD = 4  # letters a word needs before it counts when comparing a near quotation
CLOSE_ENOUGH = 0.75  # share of those words a paragraph must hold for a near quotation
SHORT_PHRASE = 2  # words up to which quotation marks are only emphasis
_ITEM = re.compile(r"\s*(?:\d+[.)]|[-*\u2022])\s+")  # the start of a list item
_NUMBERS = re.compile(r"[\[\u3010]\s*(?:passages?\s+)?(\d+(?:(?:\s*(?:[-\u2010-\u2015,;&]|and|passages?)\s*)+\d+)*)\s*[\]\u3011]", re.IGNORECASE)  # passage numbers such as [3], [3, 5] or [3-5]
_HOLD = "\x00"  # stands in for a full stop inside a quotation while splitting


@dataclass(frozen=True)  # immutable result
class CheckedText:  # text after unknown tags were removed
    """The cleaned text and the tags that were removed."""

    text: str  # text without unknown citation tags
    removed: list[str]  # ids of the tags that were removed


def extract_citations(text: str) -> list[str]:  # lists citation ids in order
    """Return the ids inside citation tags, in order of appearance."""
    return _TAG.findall(text)  # group 1 of each tag, brackets excluded


def normalise_tags(text: str, known_ids: set[str]) -> str:  # one plain form for every way a model writes a tag
    """Rewrite each citation bracket as plain tags such as [Kanda 12:4], one per reference."""
    def rewrite(match: re.Match) -> str:  # handles one bracket
        """Return the plain tags for one bracket, or the bracket unchanged when it holds no usable reference."""
        inside = _DASHES.sub("-", _SPACES.sub(" ", match.group(1).replace("*", "")))  # plain spaces and hyphens, no bold marks
        tags, kanda = [], None  # tags found so far and the last kanda named
        for name, sarga, first, last in _REFERENCE.findall(inside):  # every reference in the bracket
            kanda = name or kanda  # a later reference may leave the name out
            paras = f"{first}-{last}" if last and last != first else first  # single number or a range
            if kanda is None:  # no name anywhere before it
                owners = {known.split(" ")[0] for known in known_ids if known.split(" ")[1] == f"{sarga}:{first}"}  # kandas in the evidence with this place
                if len(owners) != 1:  # none, or more than one possible
                    return match.group(0)  # do not guess
                tags.append(f"[{owners.pop()} {sarga}:{paras}]")  # only one kanda fits
            else:  # the kanda is known
                tags.append(f"[{kanda} {sarga}:{paras}]")  # plain tag
        return "".join(tags) or match.group(0)  # the plain tags in order

    text = text.replace("\u3010", "[").replace("\u3011", "]")  # accept full-width brackets the model sometimes writes
    return re.sub(r"\*\*((?:\[[^\[\]]+\])+)\*\*", r"\1", _BRACKET.sub(rewrite, text))  # plain tags, without bold marks around them


def name_numbers(text: str, hits) -> str:  # passage numbers back to places in the book
    """Replace each bracket of passage numbers with the full tags of those passages; numbers that stand for no passage are left out."""
    def rewrite(match: re.Match) -> str:  # handles one bracket
        """Return the tags of every passage the bracket names."""
        numbers: list[int] = []  # passages named so far
        for first, last in re.findall(r"(\d+)(?:\s*[-\u2010-\u2015]\s*(\d+))?", match.group(1)):  # single numbers and ranges
            numbers += [n for n in range(int(first), min(int(last or first), len(hits)) + 1) if n >= 1]  # only passages that were shown
        tags = []  # one tag per passage
        for hit in (hits[n - 1] for n in dict.fromkeys(numbers)):  # each passage once
            paras = f"{hit.para_start}" if hit.para_start == hit.para_end else f"{hit.para_start}-{hit.para_end}"  # one paragraph or a range
            tags += [f"[{hit.kanda} {hit.sarga}:{place}]" for place in hit.cites or (paras,)]  # the places in the book
        return "".join(dict.fromkeys(tags))  # in the order named, each once

    return _NUMBERS.sub(rewrite, text)  # every bracket in the text


def _is_known(cited_id: str, known_ids: set[str]) -> bool:  # is this place in the evidence
    """Return True for a known id, or a range whose first and last paragraphs are both known."""
    if cited_id in known_ids:  # exact id
        return True  # nothing more to check
    place, _, paras = cited_id.rpartition(":")  # split 'Kanda 12' from '4-6'
    first, _, last = paras.partition("-")  # a range has a dash
    return bool(last) and int(first) <= int(last) and {f"{place}:{first}", f"{place}:{last}"} <= known_ids  # both ends must be real


def drop_unknown(text: str, known_ids: set[str]) -> CheckedText:  # removes invented citations
    """Put every tag in plain form, remove tags whose place is not in known_ids and report them."""
    removed: list[str] = []  # ids dropped so far

    def keep_or_drop(match: re.Match) -> str:  # decides per tag
        """Return the tag if known, else an empty string."""
        if _is_known(match.group(1), known_ids):  # the place is real
            return match.group(0)  # keep the tag untouched
        removed.append(match.group(1))  # remember the dropped id
        return ""  # delete the tag

    cleaned = _TAG.sub(keep_or_drop, normalise_tags(text, known_ids))  # apply to every tag
    cleaned = re.sub(r" +([.,;])", r"\1", cleaned)  # close gaps left before punctuation
    return CheckedText(cleaned, removed)  # cleaned text with the report


def _covers(hit, cited_id: str) -> bool:  # does this hit hold the cited paragraph
    """Return True if the hit's paragraph span includes the cited id."""
    kanda_sarga, _, paras = cited_id.rpartition(":")  # split "Ayodhya 12" from "4" or "4-6"
    first, _, last = paras.partition("-")  # a range has a dash
    start, end = int(first), int(last or first)  # single paragraph means start equals end
    return (f"{hit.kanda} {hit.sarga}" == kanda_sarga) and hit.para_start <= end and start <= hit.para_end  # same sarga and overlapping paragraphs


def _norm(text: str) -> str:  # makes comparison forgiving
    """Lowercase, drop diacritics and punctuation, and collapse whitespace."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))  # strip accents
    return " ".join(re.sub(r"[^\w\s]", " ", plain).split())  # words only, single spaces


def _squash(text: str) -> str:  # spacing-proof form for OCR line breaks and split words
    """Return the normalised text with every space removed."""
    return _norm(text).replace(" ", "")  # compare letters only


def sentences(text: str) -> list[str]:  # splits without cutting quotations or tags apart
    """Split into sentences; full stops inside quotes and tags after a stop do not split."""
    masked = _QUOTE.sub(lambda m: m.group(0).replace(".", _HOLD), text)  # hide stops inside quotes
    return [part.replace(_HOLD, ".") for part in _SPLIT.split(masked) if part.strip()]  # split then restore


def _pieces(phrase: str) -> list[str]:  # parts of a quote that must each appear
    """Return the non-empty pieces of a quotation split at ellipses."""
    return [p for p in _ELLIPSIS.split(phrase) if _squash(p)]  # skip empty pieces


def _supported(phrase: str, haystack: str) -> bool:  # one quotation against squashed evidence
    """Return True when every piece of the phrase occurs in the evidence."""
    return all(_squash(p) in haystack for p in _pieces(phrase))  # all pieces found


def find_unquoted(text: str, hits) -> list[str]:  # catches invented quotations
    """Return quoted phrases that do not occur in the paragraphs cited beside them."""
    missing: list[str] = []  # phrases not found
    for sentence in sentences(text):  # check each sentence with its own tags
        cited = extract_citations(sentence)  # tags in this sentence
        pool = [h for h in hits if any(_covers(h, c) for c in cited)] if cited else list(hits)  # cited hits, or all if untagged
        haystack = _squash(" ".join(h.text for h in pool))  # normalised, spacing-proof evidence
        for phrase in _QUOTE.findall(sentence):  # each quoted phrase
            if not _supported(phrase, haystack):  # not in the evidence
                missing.append(phrase)  # flag it
    return missing  # all flagged phrases


def _closeness(phrase: str, text: str) -> float:  # how much of a quotation a paragraph holds
    """Return the share of the phrase's longer words that occur in the text."""
    words = {w for w in _norm(phrase).split() if len(w) >= LONG_WORD}  # short words match anywhere, so they say nothing
    return len(words & set(_norm(text).split())) / len(words) if words else 0.0  # nothing to compare counts as not close


def _append_tags(sentence: str, tags: str) -> str:  # keeps a citation with its own sentence
    """Return the sentence with the tags added before its closing punctuation."""
    body = sentence.rstrip()  # no trailing spaces
    end = len(body.rstrip(".!?"))  # where the closing punctuation starts
    return f"{body[:end]}{'' if body[:end].endswith(']') else ' '}{tags}{body[end:]}"  # beside earlier tags, or after a space


def _settle_sentence(sentence: str, hits) -> tuple[str | None, list[str]]:  # decides what happens to one sentence
    """Return the sentence with its quotations made honest, or None when one is not in the evidence, and those quotations."""
    cited = extract_citations(sentence)  # tags beside the quotations
    pool = [h for h in hits if any(_covers(h, c) for c in cited)] if cited else list(hits)  # cited paragraphs, or all when nothing is cited
    haystack = _squash(" ".join(h.text for h in pool))  # their text, spacing-proof
    chapters = {(h.kanda, h.sarga) for h in pool}  # where the cited paragraphs stand
    missing, sources = [], []  # quotations found nowhere, and paragraphs that should be cited as well or instead
    confirmed = False  # does the source in the sentence hold any of its quotations
    for phrase in _QUOTE.findall(sentence):  # every quotation
        if _supported(phrase, haystack):  # word for word in the cited paragraphs
            confirmed = True  # so the source is right and has to stay
            continue  # nothing to change
        short = len(phrase.split()) <= SHORT_PHRASE  # a word such as "overjoyed" is used of many people
        near = [h for h in hits if (h.kanda, h.sarga) in chapters] if short else hits  # so it counts only in the cited chapters
        source = next((h for h in near if _supported(phrase, _squash(h.text))), None)  # word for word somewhere else
        if source is None:  # not word for word anywhere
            source = max(list(pool) + list(near), key=lambda h: _closeness(phrase, h.text), default=None)  # closest paragraph, cited ones first
            close = source is not None and _closeness(phrase, source.text) >= CLOSE_ENOUGH  # only a word or two differs
            if not close and not short:  # a real quotation that the evidence does not hold
                missing.append(phrase)  # the sentence cannot stand
                continue  # look at the next quotation
            sentence = re.sub(r'["\u201c]' + re.escape(phrase) + r'["\u201d]', lambda _: phrase, sentence)  # reworded, so no longer shown as a quotation
            if not close:  # a single word used for emphasis
                continue  # it has no source to cite
        if source in pool:  # a near quotation of a cited paragraph
            confirmed = True  # the source is right
        else:  # it stands in another paragraph
            sources.append(f"[{source.kanda} {source.sarga}:{source.para_start}]")  # the right place
    if missing:  # at least one invented quotation
        return None, missing  # drop the sentence and report why
    if sources:  # a source is wrong or one is not enough
        fresh = "".join(dict.fromkeys(sources))  # each right place once
        sentence = _TAG.sub(lambda _: fresh, sentence, count=1) if len(cited) == 1 and not confirmed else _append_tags(sentence, fresh)  # replace a single source only when it holds none of the quotations, otherwise add
    return sentence, []  # an honest sentence


def _settle_line(line: str, hits) -> tuple[str, list[str]]:  # one paragraph or one list item
    """Return the line with every quotation made honest, and the invented ones."""
    kept: list[str] = []  # sentences that stand
    dropped: list[str] = []  # quotations that were not found
    for sentence in sentences(line):  # each sentence with its tags
        settled, bad = _settle_sentence(sentence, hits)  # check its quotations
        dropped.extend(bad)  # report the invented ones
        if settled is not None:  # the sentence stands
            kept.append(settled)  # keep it
    return " ".join(kept), dropped  # rebuilt line and the report


def drop_unquoted(text: str, hits) -> tuple[str, list[str]]:  # makes every quotation honest
    """Return the text with wrong citations corrected, near quotations unquoted and invented ones removed, and the invented ones.

    Lines are kept apart, and a numbered list is numbered again when an item had to go.
    """
    lines: list[str] = []  # finished lines
    dropped: list[str] = []  # quotations that were not found
    number = 0  # last list number used
    for line in text.split("\n"):  # each line on its own
        item = _ITEM.match(line)  # is it a list item
        settled, bad = _settle_line(line[item.end():] if item else line, hits)  # check it without its number
        dropped.extend(bad)  # report the invented quotations
        if not settled:  # an empty line, or nothing left of it
            continue  # leave it out
        number += item is not None  # count list items only
        lines.append(f"{number}. {settled}" if item else settled)  # number it again
    return "\n".join(lines), dropped  # rebuilt text and the report


def cited_sentences(text: str, cited_id: str) -> list[str]:  # where a citation is used
    """Return the sentences tagged with cited_id."""
    return [sentence for sentence in sentences(text) if cited_id in extract_citations(sentence)]  # each with all its tags


def quotes_for(text: str, cited_id: str) -> list[str]:  # quotes a citation is responsible for
    """Return the quoted phrases in sentences tagged with cited_id."""
    phrases: list[str] = []  # phrases collected
    for sentence in sentences(text):  # each sentence with its own tags
        if cited_id in extract_citations(sentence):  # this sentence cites the id
            phrases.extend(_QUOTE.findall(sentence))  # its quotes belong to the citation
    return phrases  # all quotes the citation covers


def phrases_in(phrases: list[str], paragraph: str) -> bool:  # quote support test
    """Return True when every phrase occurs in the paragraph, ignoring case and punctuation."""
    haystack = _squash(paragraph)  # normalised, spacing-proof paragraph
    return all(_supported(p, haystack) for p in phrases)  # every phrase must be found
