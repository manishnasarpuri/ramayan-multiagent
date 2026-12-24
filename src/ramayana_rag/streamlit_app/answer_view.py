"""Draws one answer: the points with the book's words beside them, the people in it and what to ask next.

Stage 9 of 9: how a finished answer is read.
"""
import html  # makes text safe inside the page
import re  # finds points, sources and names
from collections import Counter  # finds the place most sources point to

import streamlit as st  # page elements

from ramayana_rag.reasoning.prompts import INTERPRETATIONS, THOUGHTFUL_PARTS  # headings of an explanation
from ramayana_rag.streamlit_app import look, passages, story  # looks, passages of the book and the content of the start page

SOURCE = re.compile(r"\[([A-Z][a-z]+ \d+:\d+(?:-\d+)?)\]")  # one citation
POINT = re.compile(r"^\s*(?:\d+[.)]|[-*\u2022])\s+")  # the start of a point
MOST_PEOPLE = 4  # emblems below an answer
MOST_NEXT = 3  # questions offered
state = st.session_state  # kept while the browser tab is open


def take_apart(text: str) -> list[tuple[str, list[str]]]:  # pure, so it is easy to test
    """Return every line with its sources taken out of the text."""
    points = []  # nothing found yet
    for line in filter(str.strip, text.splitlines()):  # one point per line
        sources = list(dict.fromkeys(SOURCE.findall(line)))  # each once
        words = re.sub(r"\s+([.,;])", r"\1", SOURCE.sub("", POINT.sub("", line))).strip()  # punctuation belongs to the sentence
        if words and (sources or not words.endswith(":")):  # lines such as "The points are:" say nothing
            points.append((words, sources))  # words and where they come from
    return points  # in the order written


def by_chapter(sources: list[str]) -> dict[str, list[str]]:  # pure
    """Return the sources joined by chapter under a short name such as 'Aranya 42:11, 13'."""
    chapters = {}  # paragraphs of each chapter
    for source in sources:  # in the order cited
        chapters.setdefault(source.rpartition(":")[0], []).append(source.rpartition(":")[2])  # chapter, then paragraph
    ordered = {chapter: sorted(numbers, key=lambda number: int(number.split("-")[0])) for chapter, numbers in chapters.items()}  # as in the book
    return {f"{chapter}:{', '.join(numbers)}": [f"{chapter}:{number}" for number in numbers] for chapter, numbers in ordered.items()}  # short name and full places


def headed(words: str) -> tuple[str, str]:  # pure
    """Return the heading of a part of a thoughtful answer and its text; the heading is empty for a normal point."""
    heading, colon, rest = words.replace("*", "").partition(":")  # perhaps a heading
    return (heading.strip(), rest.strip()) if colon and heading.strip() in THOUGHTFUL_PARTS else ("", words)  # only the known ones


def draw(number: int, words: str) -> str:  # one point or part
    """Return a part under its heading, or a numbered point."""
    heading, rest = headed(words)  # which of the two
    return look.label(heading + (" (an interpretation, not a fact from the book)" if heading in INTERPRETATIONS else "")) + f"<p>{html.escape(rest)}</p>" if heading else look.point(number, words)  # an opinion is marked


def draft(text: str) -> str:  # while the answer is being written
    """Return the finished lines, looking as they will in the end."""
    points = take_apart(text)  # what is there so far
    return "".join(draw(number, words) for number, (words, _) in enumerate(points, 1)) + look.label("Still writing...")  # sources follow at the end


def place_of(citations: list[str]) -> int | None:  # pure
    """Return the position in story.PLACES of the place most sources happen at, or None when the map does not show it."""
    known = Counter(place for place in map(story.where, citations) if place is not None)  # sources on the map
    if not known:  # told on the road, or a tale of older times
        return None  # no mark
    place, times = known.most_common(1)[0]  # the place named most often
    return place if times * 2 > len(citations) else None  # only when it holds for most of the answer


def people_in(text: str) -> list[story.Topic]:  # pure
    """Return the people of the start page who are named in a text, the most often named first."""
    counted = [(len(re.findall(rf"\b{person.name}\b", text)), person) for person in story.PEOPLE]  # how often
    return [person for times, person in sorted(counted, key=lambda pair: -pair[0]) if times][:MOST_PEOPLE]  # sorting keeps the order of equals


def next_questions(place: int | None, people: list[story.Topic], asked: set[str]) -> list[str]:  # pure
    """Return prepared questions that were not asked before: about the place of the answer, then about its people, taking turns."""
    nearby = story.PLACES[place].questions if place is not None else ()  # the same part of the story
    longest = max((len(person.questions) for person in people), default=0)  # rounds needed
    offered = dict.fromkeys([*nearby, *(person.questions[turn] for turn in range(longest) for person in people if turn < len(person.questions))])  # one of each person, then the next
    return [question for question in offered if plain(question) not in asked][:MOST_NEXT]  # each once


def plain(question: str) -> str:  # for comparing questions
    """Return a question without capitals and punctuation."""
    return " ".join(re.findall(r"\w+", question.lower()))  # only what is said


def ask(question: str) -> None:  # buttons below an answer
    """Remember a question that was clicked; the page asks it on its next drawing."""
    state.wanted = question  # picked up by the page


def show_points(points: list[tuple[str, list[str]]], key: str) -> None:  # the body of an answer
    """Draw every point with its sources below it; a click opens the book's own words right there."""
    number = 0  # points with a source are counted
    for position, (words, sources) in enumerate(points):  # in the order written
        if not sources:  # a heading, a remark or an interpretation
            st.html(draw(0, words)) if headed(words)[0] else st.markdown(words)  # as it is
            continue  # nothing to open
        number += 1  # the next point
        places = by_chapter(sources)  # one short link for each chapter
        with st.container(key=f"point-{'part-' if headed(words)[0] else ''}{number}-{key}"):  # drawn as one block; a part has no number to stand beside
            st.html(draw(number, words))  # number or heading, and the text
            source = st.pills(f"Sources of point {number}", list(places), key=key if number == 1 else f"{key}-{position}", disabled=state.get("answering", False), label_visibility="collapsed")  # one small line of links
            if source:  # one is open; clicking it again closes it
                passages.show_pages(places[source], f"{key}-{position}")  # the words of the book


def show_more(text: str, citations: list[str], asked: set[str], key: str) -> None:  # below the answer being read
    """Draw the people of the answer and questions that lead on."""
    people, locked = people_in(text), state.get("answering", False)  # who is in it, and whether the page is locked
    if people:  # someone we have an emblem for
        with st.container(key=f"cast-{key}", horizontal=True):  # side by side
            for person in people:  # most often named first
                with st.container(key=f"face-{person.name}-{key}", width="content"):  # emblem above the name
                    st.html(look.emblem(person.name))  # sign
                    with st.popover(person.name, type="tertiary", disabled=locked):  # opens a small card
                        st.html(look.topic(person.name, person.about))  # who it is
                        for number, question in enumerate(person.questions):  # what to ask
                            st.button(question, key=f"ask-{person.name}-{number}-{key}", on_click=ask, args=(question,), width="stretch")  # one click asks it
    offered = next_questions(place_of(citations), people, asked)  # not asked yet
    if offered:  # something is left
        st.html(look.label("You could ask next"))  # small heading
        for number, question in enumerate(offered):  # one card each
            st.button(question, key=f"ask-next-{number}-{key}", on_click=ask, args=(question,), disabled=locked, width="stretch")  # one click asks it
