"""Splits the cleaned Shastri OCR text into kanda, chapter and paragraph passages.

Not a stage of answering: used only when the index is built, third step.

Heading forms handled (the same shapes were measured on the local copy):
    book:    a line holding only "BOOK" and a roman numeral, with an optional full stop, or with a dash and
             a kanda title after it; spacing and dash style vary.
    chapter: the word "CHAPTER" (any case, sometimes with a garbled letter) and a number that is
             plain digits, letters that look like digits (I, l, i, X, Z for 1; O, o for 0; S for 8),
             digits split by spaces, or a trailing full stop.
    tail:    a line "GLOSSARY" after the last chapter of a book; it ends that book until the next book heading.
Chapters are numbered from 1 in each book, so the running sequence settles any numeral the OCR misread.
"""
import re  # heading recognition

from ramayana_rag.domain.models import Passage  # the record this parser produces

KANDA_NAMES = ["Bala", "Ayodhya", "Aranya", "Kishkindha", "Sundara", "Yuddha", "Uttara"]  # book number minus one gives the name
ROMAN_BOOKS = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7}  # the seven valid book numerals
BOOK_PATTERN = re.compile(r"^\s*BOOK\s+([IVX]+)\s*[.\u2014\u2013\-\s]*(?:[A-Za-z]+\s+Kanda)?\s*$", re.IGNORECASE)  # book heading, optionally with a dash and title
CHAPTER_PATTERN = re.compile(r"^\s*CH\S{3,6}\s+([0-9IiloOxXzZSs|. \u2022]{1,12}?)\s*$", re.IGNORECASE)  # chapter heading with a loose word and a digit-like token
GLOSSARY_PATTERN = re.compile(r"^\s*GLOSSARY\s*$")  # first line of the back matter that closes a book
SUMMARY_MAX_LINES = 3  # a chapter summary wraps over at most this many lines
SUMMARY_MAX_CHARS = 200  # and is no longer than this many characters
TITLE_MAX_CHARS = 45  # a merged summary line is shorter than any wrapped story line, which run past 50 characters
SENTENCE_ENDINGS = ".:;,?!\"')\u201d\u2019"  # a real paragraph ends with one of these; a summary does not
OCR_DIGITS = str.maketrans({"I": "1", "l": "1", "i": "1", "|": "1", "X": "1", "x": "1", "Z": "1", "z": "1", "O": "0", "o": "0", "S": "8", "s": "8"})  # letters the OCR prints in place of digits


def chapter_number(token: str, expected: int | None = None) -> int:  # decodes one heading numeral
    """Return the chapter number for an OCR token, using the expected slot to settle a misread.

    A decoded value below the slot is an OCR error and the slot wins; a value above the slot means
    a heading was lost, which raises ValueError.
    """
    digits = re.sub(r"[ .\u2022]", "", token).translate(OCR_DIGITS)  # drop spacing and punctuation, read look-alike letters as digits
    if not digits.isdigit():  # nothing numeric survived
        raise ValueError(f"unreadable chapter numeral: {token!r}")  # surface the bad heading
    value = int(digits)  # the decoded number
    if expected is None or value == expected:  # no sequence to check, or the reading matches it
        return value  # trust the reading
    if value > expected:  # the text jumped ahead of the sequence
        raise ValueError(f"chapter {value} found where {expected} was expected")  # a heading was lost
    return expected  # a smaller value is a misread digit, so the slot wins


def split_paragraphs(lines: list[str]) -> list[str]:  # groups lines into blank-line separated blocks
    """Return the non-empty blocks of lines, each joined with newlines and trimmed per line."""
    blocks: list[list[str]] = []  # all blocks found so far
    current: list[str] = []  # the block being built
    for line in lines:  # walk the lines of one sarga
        if line.strip():  # a text line extends the current block
            current.append(line.strip())  # indentation is layout, not content
        elif current:  # a blank line closes a non-empty block
            blocks.append(current)  # store the finished block
            current = []  # start a new block
    if current:  # the last block may not be followed by a blank line
        blocks.append(current)  # store it
    return ["\n".join(block) for block in blocks]  # one string per paragraph


def is_summary(block: str) -> bool:  # recognises the one-line chapter summary
    """Return True for a short block with no closing punctuation, the shape of a chapter summary."""
    flat = " ".join(block.split())  # the block on one line
    return len(block.splitlines()) <= SUMMARY_MAX_LINES and len(flat) <= SUMMARY_MAX_CHARS and flat[-1] not in SENTENCE_ENDINGS  # short and unpunctuated


def strip_title_line(paragraph: str) -> str:  # removes a summary line glued to the story by a single line break
    """Return the paragraph without a short unpunctuated first line; a first line ending in punctuation is kept."""
    lines = paragraph.splitlines()  # the paragraph line by line
    if len(lines) > 1 and len(lines[0]) <= TITLE_MAX_CHARS and lines[0][-1] not in SENTENCE_ENDINGS:  # short, unpunctuated and followed by story text
        return "\n".join(lines[1:])  # drop the title line
    return paragraph  # nothing to strip


def split_summary(paras: list[str]) -> tuple[str | None, list[str]]:  # separates the summary from the story paragraphs
    """Return the chapter summary (None when there is none) and the story paragraphs, by the same rule the parser uses."""
    summary: str | None = None  # the summary line, if one is found
    paras = list(paras)  # work on a copy
    if paras and is_summary(paras[0]):  # the first block after the heading is the chapter summary
        summary = " ".join(paras[0].split())  # keep it on one line
        paras = paras[1:]  # drop it from the story
    if paras:  # a summary may also be glued to the first paragraph
        stripped = strip_title_line(paras[0])  # remove it line by line
        if summary is None and stripped != paras[0]:  # a glued title line was removed
            summary = " ".join(paras[0].splitlines()[0].split())  # that first line is the summary
        paras[0] = stripped  # the story part only
    return summary, paras  # summary and story


def chapter_records(text: str) -> list[tuple[str, int, str | None, list[str]]]:  # chapter-level view of the text
    """Return (kanda, chapter, summary, story paragraphs) for every chapter, in reading order."""
    records: list[tuple[str, int, str | None, list[str]]] = []  # the result
    kanda: str | None = None  # kanda being read; None before the first book heading
    chapter = 0  # chapter being read; 0 means none yet in this book
    reading = False  # True while lines belong to a chapter body
    body: list[str] = []  # raw lines of the current chapter

    def flush() -> None:  # records the collected lines as one chapter
        """Emit the current chapter, if there is one."""
        if kanda is None or chapter == 0:  # lines outside a chapter are not chapters
            return  # nothing to emit
        summary, paras = split_summary(split_paragraphs(body))  # summary and story
        records.append((kanda, chapter, summary, paras))  # record the chapter

    for line in text.splitlines():  # read the text line by line
        book = BOOK_PATTERN.match(line)  # is this a book heading
        if book and book.group(1).upper() in ROMAN_BOOKS:  # a valid numeral one to seven
            flush()  # emit the finished chapter
            kanda = KANDA_NAMES[ROMAN_BOOKS[book.group(1).upper()] - 1]  # name from the book number
            chapter, reading, body = 0, False, []  # chapters restart in each book
        elif kanda is None:  # still before the first book
            continue  # ignore preface lines
        elif GLOSSARY_PATTERN.match(line):  # back matter begins
            flush()  # emit the finished chapter
            reading, body = False, []  # ignore everything until the next book heading
        elif CHAPTER_PATTERN.match(line):  # a chapter heading
            flush()  # emit the finished chapter
            chapter = chapter_number(CHAPTER_PATTERN.match(line).group(1), expected=chapter + 1)  # the sequence settles misread numerals
            reading, body = True, []  # collect lines afresh
        elif reading:  # an ordinary line inside a chapter
            body.append(line)  # belongs to the current chapter
    flush()  # emit the last chapter
    return records  # all chapters in order


def parse_shastri(text: str) -> list[Passage]:  # main entry: cleaned text in, passages out
    """Return one Passage per paragraph with the kanda name, chapter number and paragraph number, in reading order."""
    return [  # one passage per story paragraph
        Passage(kanda=kanda, sarga=chapter, para=number, text=para, title=summary or "")  # record the paragraph
        for kanda, chapter, summary, paras in chapter_records(text)  # every chapter
        for number, para in enumerate(paras, start=1)  # numbering restarts at 1
    ]  # all passages in order
