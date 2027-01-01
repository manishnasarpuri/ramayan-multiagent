"""The start page: scene, question box, journey, people, riddles and the leaf of the day.

On the page: offers questions before one is typed.
"""
import random  # order of the riddles and their answers
from datetime import date  # today

import streamlit as st  # page elements

from ramayana_rag.config.settings import LONGEST_QUESTION  # of the box
from ramayana_rag.streamlit_app import client, look, passages, story  # book text, looks, chapter window and content

state = st.session_state  # kept while the browser tab is open
PICTURES = ["png", "jpg", "jpeg"]  # kinds of pictures the engine understands
MOST_POINTS = 3  # for a riddle solved with one clue


def prepare() -> None:  # first visit
    """Set what is open at first and shuffle the riddles."""
    state.place, state.person, state.step, state.came_from, state.turned = 0, 0, None, 0, 0  # first place and person, no walk, today's leaf
    state.order = random.sample(range(len(story.RIDDLES)), len(story.RIDDLES))  # another order for every visit
    state.round, state.points = 0, 0  # nothing solved yet
    new_riddle()  # the first one


def new_riddle() -> None:  # a new round
    """Show one clue and mix the names."""
    riddle = story.RIDDLES[state.order[state.round % len(state.order)]]  # whose turn it is
    state.shown, state.wrong, state.solved = 1, [], False  # one clue, no guesses
    state.names = random.sample([riddle.name, *riddle.others], len(riddle.others) + 1)  # mixed


def choose(kind: str, number: int) -> None:  # a place or a person was clicked
    """Open a place or person; clicking the map ends the walk."""
    state[kind] = number  # its position in the list
    if kind == "place":  # the map
        state.step = None  # back to exploring


def walk_to(step: int | None) -> None:  # buttons of the walk
    """Go to a step of the walk, or end it."""
    state.came_from = state.place  # where the traveller starts
    state.step = step  # which scene
    if step is not None:  # still walking
        state.place = story.WALK[step].place  # where the traveller goes


def guess(name: str) -> None:  # a name was clicked
    """Check the guess: a right one earns points, a wrong one gives the next clue."""
    riddle = story.RIDDLES[state.order[state.round % len(state.order)]]  # whose turn it is
    if name == riddle.name:  # solved
        state.points += max(MOST_POINTS + 1 - state.shown, 1)  # fewer clues, more points
        state.solved, state.shown = True, len(riddle.clues)  # show everything
    else:  # not this one
        state.wrong.append(name)  # cannot be chosen again
        state.shown = min(state.shown + 1, len(riddle.clues))  # a little help


def another_clue() -> None:  # button below the clues
    """Show the next clue."""
    state.shown += 1  # one more


def next_riddle() -> None:  # button after a solved riddle
    """Go to the next riddle."""
    state.round += 1  # further in the mixed order
    new_riddle()  # start it


def turn_leaf(by: int) -> None:  # buttons below the leaf
    """Turn to another leaf."""
    state.turned += by  # forwards or backwards


def show_topic(topic: story.Topic, kind: str) -> str | None:  # below the map or the emblems
    """Draw a place or person with its questions, and return the one that was clicked."""
    st.html(look.topic(topic.name, topic.about))  # name and line
    clicked = [question for number, question in enumerate(topic.questions) if st.button(question, key=f"ask-{kind}-{number}", width="stretch")]  # one card each
    return clicked[0] if clicked else None  # at most one is clicked at a time


def show_journey() -> str | None:  # first tab
    """Draw the map, and beside it the open place or the present step of the walk."""
    walking = state.step is not None  # on the way, or exploring
    if walking:  # movement on the map
        st.html(look.walking(state.came_from, state.place, {stop.place for stop in story.WALK[:state.step + 1]}))  # traveller and places seen
    left, right = st.columns([3, 2], gap="medium")  # map and words side by side, so neither is out of sight
    with left, st.container(key="map"):  # the picture is its background
        for number, place in enumerate(story.PLACES):  # each at its own spot
            st.button(place.name, key=f"place-{number}", on_click=choose, args=("place", number), type="primary" if number == state.place else "secondary")  # opens it beside the map
        if walking:  # someone is on the way
            with st.container(key="traveller"):  # moves over the map
                st.html(look.emblem(story.WALK[state.step].traveller))  # who
    with right:  # beside the map
        if walking:  # a scene of the walk
            return show_step()  # no question
        st.button("Walk the journey", key="walk", icon=":material/hiking:", type="primary", on_click=walk_to, args=(0,), width="stretch")  # an invitation
        return show_topic(story.PLACES[state.place], "place")  # the open place


def show_step() -> None:  # one scene of the walk
    """Draw the present step, then buttons to the others and to its passage."""
    stop, last = story.WALK[state.step], len(story.WALK) - 1  # scene and end
    st.html(look.stop(stop.picture, stop.heading, stop.text, state.step, len(story.WALK)))  # picture and text
    with st.container(key="steps", horizontal=True):  # always at the same height
        st.button("Back", key="walk-back", icon=":material/arrow_back:", on_click=walk_to, args=(state.step - 1,), disabled=state.step == 0)  # one step back
        st.button("Next" if state.step < last else "Start again", key="walk-on", icon=":material/arrow_forward:", type="primary", on_click=walk_to, args=((state.step + 1) % len(story.WALK),))  # one step on
        st.button("End the walk", key="walk-end", on_click=walk_to, args=(None,))  # back to exploring
    passages.chapter_button(stop.source, "walk")  # where it is told


def show_people() -> str | None:  # second tab
    """Draw the characters and return a clicked question."""
    with st.container(key="people"):  # styled for narrow screens
        for column, (number, person) in zip(st.columns(len(story.PEOPLE)), enumerate(story.PEOPLE)):  # side by side
            with column:  # emblem above the name
                st.html(look.emblem(person.name))  # sign
                st.button(person.name, key=f"person-{number}", on_click=choose, args=("person", number), type="primary" if number == state.person else "tertiary", width="stretch")  # opens it below
    return show_topic(story.PEOPLE[state.person], "person")  # the open one


def show_riddle() -> str | None:  # third tab
    """Draw the present riddle and return a question about its answer when it is clicked."""
    riddle = story.RIDDLES[state.order[state.round % len(state.order)]]  # whose turn it is
    asked = None  # nothing yet
    st.html(look.riddle([clue for clue, _ in riddle.clues[:state.shown]], riddle.name if state.solved else None))  # clues, and the face when solved
    if not state.solved:  # still guessing
        with st.container(key="guesses"):  # styled as cards
            for column, name in zip(st.columns(len(state.names)), state.names):  # side by side
                column.button(name, key=f"guess-{name}", on_click=guess, args=(name,), disabled=name in state.wrong, width="stretch")  # one try each
        if state.shown < len(riddle.clues):  # help is left
            st.button("Another clue", key="clue", icon=":material/lightbulb:", on_click=another_clue)  # costs a point
    else:  # solved
        st.html(look.PETALS)  # a small celebration
        with st.container(horizontal=True):  # side by side
            st.button("Next riddle", key="next-riddle", icon=":material/arrow_forward:", type="primary", on_click=next_riddle)  # go on
            if st.button(f"Ask about {riddle.name}", key="ask-riddle"):  # learn more
                asked = f"Who is {riddle.name}, and what does {riddle.name} do in the story?"  # an open question
            passages.chapter_button(riddle.clues[-1][1], "riddle")  # where the last clue comes from
    st.caption(f"Points: {state.points}. A riddle solved with one clue earns {MOST_POINTS}.")  # score of this visit
    return asked  # nothing when nothing was clicked


def show_leaf() -> str | None:  # fourth tab
    """Draw the leaf of the day, or another one, and return its question when it is clicked."""
    leaf = story.leaf_for(date.today(), state.turned)  # today's, until it is turned
    st.html(look.leaf(leaf.scene, leaf.heading, leaf.place, client.fetch_passage(passages.API, leaf.place) or "Passage not found."))  # leaf over its scene
    asked = None  # nothing yet
    with st.container(horizontal=True):  # side by side
        st.button("Previous leaf", key="leaf-back", icon=":material/arrow_back:", on_click=turn_leaf, args=(-1,))  # one back
        st.button("Turn the leaf", key="leaf-on", icon=":material/arrow_forward:", type="primary", on_click=turn_leaf, args=(1,))  # one on
        passages.chapter_button(leaf.place, "leaf")  # reading on
    if st.button(leaf.question, key="ask-leaf-0", width="stretch"):  # its question
        asked = leaf.question  # ask it
    return asked  # nothing when nothing was clicked


def show(book: str | None, microphone: bool = True):  # an empty conversation
    """Draw the whole start page and return the question that was clicked, or what was typed, perhaps with a picture."""
    if state.step is None:  # not walking
        st.html(look.hero(book, story.ABOUT.get(book, "Answers from Valmiki's epic, each with the passage it comes from.")))  # picture with the name
    else:  # the walk needs the room
        st.html(look.strip(book))  # a low picture
    with st.container():  # inside the page, because a box at the bottom makes the page open scrolled down
        typed = st.chat_input("Ask about the Ramayana, speak, or add a picture" if microphone else "Ask about the Ramayana, or add a picture", key="first-question", max_chars=LONGEST_QUESTION, accept_file=True, file_type=PICTURES, accept_audio=microphone)  # right below the picture
    names = [":material/map: The journey", ":material/groups: The people", ":material/psychology_alt: Who am I?", ":material/history_edu: Leaf of the day"]  # one at a time
    asked = None  # nothing yet
    for tab, draw in zip(st.tabs(names), (show_journey, show_people, show_riddle, show_leaf)):  # each with its own drawing
        with tab:  # inside it
            asked = draw() or asked  # maybe a question
    return typed or asked  # nothing when nothing was asked
