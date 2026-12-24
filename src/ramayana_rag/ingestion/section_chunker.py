"""Section chunking: overlapping runs of paragraphs, long enough to hold a scene.

Not a stage of answering: used only when the index is built, fourth step.
"""
from ramayana_rag.domain.models import Chunk, Passage  # input and output records


class SectionChunker:  # implements the Chunker protocol
    """Builds sections of about size words from one chapter, each starting about step words after the last."""

    def __init__(self, size_words: int, step_words: int) -> None:  # limits are injected
        """Store the section length and the distance between section starts."""
        self._size = size_words  # words a section should reach
        self._step = step_words  # words between two section starts, so neighbours overlap

    def split(self, passages: list[Passage]) -> list[Chunk]:  # the only method of the protocol
        """Return sections in reading order; none crosses a chapter boundary."""
        chapters: dict[str, list[Passage]] = {}  # passages grouped by chapter, in order
        for passage in passages:  # walk the book
            chapters.setdefault(passage.sarga_id, []).append(passage)  # collect each chapter
        return [chunk for chapter in chapters.values() for chunk in self._sections(chapter)]  # sections of every chapter

    def _sections(self, chapter: list[Passage]) -> list[Chunk]:  # one chapter
        """Return the overlapping sections of one chapter."""
        sections, start = [], 0  # results and the first paragraph of the current section
        while start < len(chapter):  # until the chapter is used up
            end = self._advance(chapter, start, self._size)  # paragraphs that fill the section
            sections.append(self._chunk(chapter[start:end]))  # record it
            if end >= len(chapter):  # the section reached the end
                break  # a further start would only repeat it
            start = min(self._advance(chapter, start, self._step), end)  # move on, never past the text already covered
        return sections  # all sections of the chapter

    @staticmethod  # needs no instance state
    def _advance(chapter: list[Passage], start: int, words: int) -> int:  # walks forward by words
        """Return the index after enough whole paragraphs from start to reach the number of words."""
        count, position = 0, start  # words seen and the current place
        while position < len(chapter) and count < words:  # more words are needed
            count += len(chapter[position].text.split())  # add this paragraph
            position += 1  # go to the next
        return position  # first paragraph not included

    @staticmethod  # needs no instance state
    def _chunk(group: list[Passage]) -> Chunk:  # builds the record
        """Return one chunk made of the paragraphs, separated by blank lines so they can be told apart again."""
        first, last = group[0], group[-1]  # the span
        return Chunk(f"{first.sarga_id}:{first.para}-{last.para}", first.kanda, first.sarga, first.para, last.para,  # id and place
                     "\n\n".join(p.text for p in group), first.title)  # text and chapter title
