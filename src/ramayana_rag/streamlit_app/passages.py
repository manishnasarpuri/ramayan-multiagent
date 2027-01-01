"""One passage of the book and the window with its whole chapter, used by the start page and below answers.

On the page: opens the sources, the leaf of the day and the passages of the riddles.
"""
import os  # address of the API

import streamlit as st  # page elements

from ramayana_rag.config.settings import get_settings  # is the app on the internet
from ramayana_rag.streamlit_app import client, door, look  # talks to the API, who may read, and how things look

API = os.environ.get("RAG_API_URL", "http://127.0.0.1:8001")  # where the engine runs
state = st.session_state  # kept while the browser tab is open


def turn_to(number: int) -> None:  # buttons in the chapter window
    """Show another chapter of the same book, without a mark."""
    state.chapter = (f"{state.chapter[0].rsplit(' ', 1)[0]} {number}", 0, 0)  # nothing is cited there


@st.dialog("Read the chapter", width="large")  # opens over the page
def show_chapter() -> None:  # a whole chapter
    """Draw the open chapter from the cited lines on, with buttons to the chapters beside it."""
    if get_settings().hosted and not door.inside():  # a click in this window does not run the page, so the page cannot notice it
        st.rerun()  # closes the window and draws the sign-in page
    place, first, last = state.chapter  # which one and what to mark
    number = int(place.rsplit(" ", 1)[1])  # its place in the book
    st.subheader(place)  # book and chapter
    paragraphs = client.fetch_chapter(API, place)  # its text
    if paragraphs:  # found
        st.html(look.chapter(paragraphs, first, last))  # cited lines first
        if not first:  # another chapter was chosen with the buttons at the end
            st.html(look.to_top(place), unsafe_allow_javascript=True)  # start reading at its beginning
    else:  # past the end of the book
        st.info("There is no such chapter in this book.")  # say so
    before, after = st.columns(2)  # side by side
    before.button("Previous chapter", on_click=turn_to, args=(number - 1,), disabled=number == 1, width="stretch")  # back
    after.button("Next chapter", on_click=turn_to, args=(number + 1,), disabled=not paragraphs, width="stretch")  # on


def chapter_button(place: str, key: str) -> None:  # below every passage
    """Draw a button that opens the chapter of a passage at its lines."""
    if st.button("Read the whole chapter", key=f"chapter-{key}", icon=":material/menu_book:", disabled=state.get("answering", False)):  # clicked
        chapter, _, paragraphs = place.rpartition(":")  # 'Bala 2' and '4' or '4-6'
        first, _, last = paragraphs.partition("-")  # a range has a dash
        state.chapter = (chapter, int(first), int(last or first))  # what to open and mark
        show_chapter()  # over the page


def show_pages(places: list[str], key: str) -> None:  # below a point of an answer
    """Draw passages of one chapter as pages of the book and one button that opens the chapter at the first."""
    for place in places:  # usually one to three
        st.html(look.page(place, client.fetch_passage(API, place) or "Passage not found."))  # its text and place
    chapter_button(places[0], key)  # reading on


def show_passage(place: str, key: str) -> None:  # one passage
    """Draw a passage and a button that opens its chapter."""
    with st.container(border=True):  # set apart from the answer
        st.html(look.passage(place, client.fetch_passage(API, place) or "Passage not found."))  # its place and text
        chapter_button(place, key)  # reading on
