"""Runs the Streamlit page without a browser, with a fake engine."""
import base64  # an invented picture
import time  # waits for work in the background
from pathlib import Path  # locates the page
from types import SimpleNamespace  # stands in for what the box returns

import httpx  # raises a connection error
import pytest  # fixtures
from streamlit.testing.v1 import AppTest  # runs a page in the test

from ramayana_rag.voice.storyteller import Storyteller  # must not speak in a test
from ramayana_rag.streamlit_app import client, look, speech, start, story  # replaced by fakes, and the questions on the cards

PAGE = Path(client.__file__).with_name("page.py")  # script under test
PIXEL = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")  # the smallest picture
FINAL = {"text": "1. Rama left [Ayodhya 12:4].", "citations": ["Ayodhya 12:4"], "rounds": 1, "subqueries": [], "missing": None, "trace": ["route: causal"]}  # invented answer


def said(part) -> str:  # text and HTML of the page or a part of it
    """Return everything that is written there."""
    return " ".join([*(m.value for m in part.markdown), *(h.proto.body for h in part.get("html"))])  # both kinds


@pytest.fixture  # a page with a working engine
def page(monkeypatch):  # replaces everything that needs the network
    """Return the page and the list of questions the engine received."""
    asked = []  # filled by the fake
    def stream(base, question, kanda, conversation, quick, thoughtful, picture, language=None):  # stands in for the engine
        asked.append((question, kanda, conversation, quick, thoughtful, picture))  # remember the request
        yield "status", {"text": "Searching"}  # progress
        yield "partial", {"text": "1. Rama left [Ayodhya 12:4]."}  # growing answer
        yield "final", FINAL  # result
    monkeypatch.setattr(Storyteller, "ready", lambda self: False)  # no voice model
    monkeypatch.setattr(client, "stream_answer", stream)  # no model
    monkeypatch.setattr(client, "problems", lambda base: [])  # all is well
    monkeypatch.setattr(client, "running", lambda base: True)  # the engine answers
    monkeypatch.setattr(client, "model_state", lambda base: ("local", "gemma"))  # the usual model
    monkeypatch.setattr(client, "quick_state", lambda base: (True, "ready"))  # notes are there
    monkeypatch.setattr(client, "fetch_passage", lambda base, place: f"Text of {place}")  # no book
    return AppTest.from_file(str(PAGE), default_timeout=10).run(), asked  # first drawing


def test_question_answer_and_source(page):  # the main use
    app, asked = page  # page and record
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    assert not app.exception and "Rama left" in said(app)  # question answered
    app.button_group[0].set_value("Ayodhya 12:4").run()  # click the source
    assert not app.exception and "Text of Ayodhya 12:4" in str([e.proto for e in app.get("html")])  # passage below the answer
    assert asked[0][:2] == ("Why did Rama leave?", None)  # no book filter


def test_follow_up_keeps_the_conversation_and_a_new_one_does_not(page):  # the engine needs the same id
    app, asked = page  # page and record
    app.chat_input[0].set_value("Why did Rama leave?").run()  # first question
    app.selectbox[0].set_value("Bala").run()  # choose a book
    app.chat_input[0].set_value("Why did he do that?").run()  # follow-up
    app.sidebar.button[0].click().run()  # new conversation
    app.chat_input[0].set_value("Who was Manthara?").run()  # another topic
    ids = [conversation for _, _, conversation, *_ in asked]  # one per question
    assert ids[0] == ids[1] != ids[2] and asked[1][1] == "Bala"  # same, same, new; filter passed on


def test_failure_is_shown(page, monkeypatch):  # engine stopped
    app, _ = page  # page only
    def broken(*args):  # cannot connect
        raise httpx.ConnectError("refused")  # as httpx does
        yield  # makes it a generator
    monkeypatch.setattr(client, "stream_answer", broken)  # from now on
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    assert not app.exception and "not reachable" in app.error[0].value  # clear message, no crash


@pytest.mark.parametrize("failure, words", [(client.NotAccepted("The question is too long."), "too long"), (ValueError("broken"), "could not be read")])  # refused, and unreadable
def test_every_failure_has_its_own_words(page, monkeypatch, failure, words):  # the engine is running
    app, _ = page  # page only
    def broken(*args):  # cannot be answered
        raise failure  # as the client does
        yield  # makes it a generator
    monkeypatch.setattr(client, "stream_answer", broken)  # from now on
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    assert not app.exception and words in app.error[0].value and "not reachable" not in app.error[0].value  # the real reason
    assert not app.chat_input[0].disabled  # the page can be used again


def test_signs_of_life_are_not_shown(page, monkeypatch):  # they only let the page notice a click on Stop
    app, _ = page  # page only
    monkeypatch.setattr(client, "stream_answer", lambda *args: (event for event in [("wait", {}), ("status", {"text": "Searching"}), ("wait", {}), ("final", FINAL)]))  # a slow model
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    assert not app.exception and "Rama left" in said(app)  # answered as always


def test_a_picture_that_cannot_be_opened_is_refused(page, monkeypatch):  # before anything is sent
    app, asked = page  # page and record
    monkeypatch.setattr("ramayana_rag.streamlit_app.pictures.fitting", lambda data: None)  # broken
    once = [SimpleNamespace(text="", files=[SimpleNamespace(getvalue=lambda: b"x")])]  # the test tool cannot attach files
    monkeypatch.setattr("ramayana_rag.streamlit_app.start.show", lambda book, microphone=True: once.pop() if once else None)  # dropped once
    app.run()  # as if a picture had just been dropped
    assert not app.exception and asked == [] and "cannot be opened" in app.warning[0].value  # with a reason


def test_question_of_a_place_is_asked(page):  # map, then a card
    app, asked = page  # page and record
    app.button(key="place-4").click().run()  # open Kishkindha
    app.button(key="ask-place-0").click().run()  # its first question
    assert not app.exception and asked[0][0] == story.PLACES[4].questions[0]  # the question on the card was sent
    assert not [b for b in app.button if (b.key or "").startswith("place")]  # the map makes room for the answer


def test_question_of_a_person_is_asked(page):  # emblem, then a card
    app, asked = page  # page and record
    app.button(key="person-3").click().run()  # open Hanuman
    app.button(key="ask-person-1").click().run()  # the second question
    assert not app.exception and asked[0][0] == story.PEOPLE[3].questions[1]  # sent as written


def test_evening_mode_changes_the_style(page):  # a switch in the sidebar
    app, _ = page  # page only
    before = str([e.proto for e in app.get("html")])  # by day
    app.toggle(key="evening").set_value(True).run()  # switch it on
    assert not app.exception and str([e.proto for e in app.get("html")]) != before  # other colours


def test_chapters_being_read_are_shown(page, monkeypatch):  # the longest wait
    app, _ = page  # page only
    shown = []  # filled by the fake
    monkeypatch.setattr(look, "reading", lambda chapters: shown.append(chapters) or "<i></i>")  # record instead of drawing
    def stream(*args):  # an engine that says what it reads
        yield "reading", {"text": ["Bala 2", "Bala 3"]}  # chapters
        yield "final", FINAL  # result
    monkeypatch.setattr(client, "stream_answer", stream)  # from now on
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    assert not app.exception and shown == [["Bala 2", "Bala 3"]]  # passed on once


def test_quick_answer_is_asked_for_and_marked(page):  # the switch
    app, asked = page  # page and record
    app.chat_input[0].set_value("Why did Rama leave?").run()  # switched off at first
    app.toggle(key="quick").set_value(True).run()  # switch it on
    app.chat_input[0].set_value("Who was Manthara?").run()  # next question
    assert not app.exception and [request[3] for request in asked] == [False, True]  # only the second one
    assert sum("Quick answer, from the chapter notes" in c.value for c in app.caption) == 1  # said once, below that answer


def test_quick_answer_waits_for_the_notes(page, monkeypatch):  # notes still being written
    app, _ = page  # page only
    monkeypatch.setattr(client, "quick_state", lambda base: (False, "Getting ready: 1 of 2 chapters"))  # not yet
    assert app.run().toggle(key="quick").disabled  # cannot be used


def test_the_walk_goes_from_step_to_step(page):  # from the first scene to the end
    app, _ = page  # page only
    app.button(key="walk").click().run()  # begin
    for step in range(len(story.WALK)):  # every scene
        assert not app.exception and story.WALK[step].heading in str([e.proto for e in app.get("html")])  # shown
        app.button(key="walk-on").click().run()  # go on; the last one starts again
    app.button(key="walk-end").click().run()  # stop walking
    assert not app.exception and app.button(key="ask-place-0")  # questions are back


def test_a_riddle_gives_clues_and_points(page):  # wrong, then right
    app, asked = page  # page and record
    riddle = story.RIDDLES[app.session_state.order[0]]  # whose turn it is
    app.button(key=f"guess-{riddle.others[0]}").click().run()  # wrong
    assert app.button(key=f"guess-{riddle.others[0]}").disabled and app.session_state.shown == 2  # not again, and a new clue
    app.button(key=f"guess-{riddle.name}").click().run()  # right
    assert app.session_state.solved and app.session_state.points == start.MOST_POINTS - 1  # one clue cost a point
    app.button(key="ask-riddle").click().run()  # learn more
    assert not app.exception and riddle.name in asked[0][0]  # a question about them


def test_the_leaf_can_be_turned(page):  # another passage
    app, _ = page  # page only
    first = app.button(key="ask-leaf-0").label, str([e.proto for e in app.get("html")])  # today's
    app.button(key="leaf-on").click().run()  # turn it
    assert not app.exception and str([e.proto for e in app.get("html")]) != first[1]  # another one
    app.button(key="leaf-back").click().run()  # and back
    assert app.button(key="ask-leaf-0").label == first[0]  # today's again


def test_earlier_questions_are_folded_into_one_line(page):  # only the latest stays open
    app, _ = page  # page only
    for question in ("Why did Rama leave?", "Who was Manthara?", "How did Bali die?"):  # three in a row
        app.chat_input[0].set_value(question).run()  # ask
    folded = [line.label for line in app.expander if not line.label.startswith("How I answered")]  # lines of earlier questions
    assert not app.exception and folded == ["Why did Rama leave?", "Who was Manthara?"]  # oldest first, without the latest
    assert len(app.chat_message) == 4 and "Rama left" in said(app.expander[0])  # latest question, three answers; the old one is complete
    app.button_group[0].set_value("Ayodhya 12:4").run()  # open a source of the first answer
    assert not app.exception and "Text of Ayodhya 12:4" in str([e.proto for e in app.get("html")])  # still works when folded


def test_every_question_is_listed_and_can_be_opened(page):  # not only the first one of a conversation
    app, _ = page  # page only
    listed = lambda: [b.label for b in app.sidebar.button if (b.key or "").startswith("question-")]  # the list on the left
    for question in ("Why did Rama leave?", "Who was Manthara?", "How did Bali die?"):  # one conversation
        app.chat_input[0].set_value(question).run()  # ask
    assert listed() == ["Why did Rama leave?", "Who was Manthara?", "How did Bali die?"]  # all of them, as asked
    folded = lambda: [line.label for line in app.expander if not line.label.startswith("How I answered")]  # single lines in the middle
    next(b for b in app.sidebar.button if b.label == "Why did Rama leave?").click().run()  # go back to the first
    assert not app.exception and folded() == ["Who was Manthara?", "How did Bali die?"]  # it is open, the others are folded
    app.chat_input[0].set_value("Who was Shabari?").run()  # a new question
    assert folded() == ["Why did Rama leave?", "Who was Manthara?", "How did Bali die?"]  # the new one is open
    app.sidebar.button[0].click().run()  # new conversation
    app.chat_input[0].set_value("Who was Nala?").run()  # its first question
    assert not app.exception and listed()[0] == "Who was Nala?" and len(listed()) == 5  # newest conversation first


def test_the_journey_can_be_reached_from_the_chat(page):  # and the way back
    app, _ = page  # page only
    app.chat_input[0].set_value("Why did Rama leave?").run()  # in the chat
    app.button(key="back").click().run()  # to the start page
    assert not app.exception and app.button(key="walk")  # the map is there again
    next(b for b in app.sidebar.button if b.label == "Why did Rama leave?").click().run()  # the question is still listed
    assert not app.exception and "Rama left" in said(app)  # with its answer


def test_a_stopped_question_says_so(page):  # nothing came
    app, _ = page  # page only
    app.chat_input[0].set_value("Why did Rama leave?").run()  # answered
    app.session_state.current["messages"].append({"role": "user", "text": "Who was Manthara?"})  # as after pressing Stop
    app.run()  # draw again
    assert not app.exception and any("You stopped this answer" in box.value for box in app.info)  # explained


def test_a_repeated_question_is_kept_only_once(page):  # it moves to the end
    app, asked = page  # page and record
    listed = lambda: [b.label for b in app.sidebar.button if (b.key or "").startswith("question-")]  # the list on the left
    for question in ("Who is Jatayu", "Who is Sampati", "who is jatayu?"):  # the first one again, written differently
        app.chat_input[0].set_value(question).run()  # ask
    assert not app.exception and listed() == ["Who is Sampati", "who is jatayu?"] and len(asked) == 3  # once, at the end, and asked again
    app.button(key="back").click().run()  # start page
    app.chat_input[0].set_value("Who is Sampati").run()  # asked there, but known from the conversation
    assert not app.exception and listed() == ["who is jatayu?", "Who is Sampati"] and asked[-1][2] == asked[0][2]  # still once, in the same conversation


def test_repeated_follow_ups_are_kept(page):  # the same words may mean something else
    app, _ = page  # page only
    for question in ("Who is Jatayu", "Why did he do that?", "Who is Bali", "Why did he do that?"):  # about two people
        app.chat_input[0].set_value(question).run()  # ask
    assert not app.exception and len([b for b in app.sidebar.button if b.label == "Why did he do that?"]) == 2  # both


def test_the_page_is_locked_while_an_answer_is_written(page, monkeypatch):  # nothing may be lost by a click
    app, _ = page  # page only
    app.chat_input[0].set_value("Why did Rama leave?").run()  # an earlier question
    locked = []  # disabled setting of every control drawn while answering
    import streamlit as st  # the functions the page calls
    for kind in ("button", "toggle", "selectbox", "chat_input", "pills"):  # every kind of control
        real = getattr(st, kind)  # the true function
        def record(*args, _real=real, **kwargs):  # notes whether it is locked
            if st.session_state.get("answering"):  # during an answer
                locked.append((kwargs.get("key") or args[0], kwargs.get("disabled", False)))  # name and setting
            return _real(*args, **kwargs)  # as usual
        monkeypatch.setattr(st, kind, record)  # used by the page
    app.chat_input[0].set_value("Who was Manthara?").run()  # ask
    assert not app.exception and [name for name, disabled in locked if not disabled] == ["stop"]  # only Stop works
    assert not app.toggle(key="quick").disabled and not app.chat_input[0].disabled  # unlocked afterwards


def test_people_and_next_questions_follow_an_answer(page):  # reading on
    app, asked = page  # page and record
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    offered = [b for b in app.button if (b.key or "").startswith("ask-next-")]  # questions below the answer
    assert offered and "Where it happens" in said(app) and "Ayodhya" in said(app)  # with the place of the scene
    question = offered[0].label  # the first one
    offered[0].click().run()  # one click
    assert not app.exception and asked[-1][0] == question  # is asked
    assert question not in [b.label for b in app.button if (b.key or "").startswith("ask-next-")]  # and not offered again


def test_thoughtful_answers_show_their_parts(page, monkeypatch):  # the switch and the look
    app, asked = page  # page and record
    app.toggle(key="thoughtful").set_value(True).run()  # switch it on
    monkeypatch.setitem(FINAL, "text", "1. He left [Ayodhya 12:4].\nThe story: Sita wept [Ayodhya 12:4].\nWhat stays with us: Duty can hurt.")  # a fact and two parts
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    assert not app.exception and asked[0][4] is True and "The story" in said(app) and "an interpretation, not a fact" in said(app)  # asked for, and the opinion is marked


def test_a_picture_is_sent_and_what_is_seen_is_shown(page, monkeypatch):  # without words
    app, asked = page  # page and record
    monkeypatch.setattr("ramayana_rag.streamlit_app.start.show", lambda book, microphone=True: SimpleNamespace(text="", files=[SimpleNamespace(getvalue=lambda: PIXEL)]) if not asked else None)  # the test tool cannot attach files
    monkeypatch.setitem(FINAL, "seen", "A man with a bow. ![x](//evil.example/a.png)")  # reply of the picture agent
    app.run()  # as if a picture had just been dropped
    assert not app.exception and asked[0][0] == "" and base64.b64decode(asked[0][5]) == PIXEL  # sent as it is
    assert any(r"What I see in the picture: A man with a bow. !\[x\](//evil" in c.value for c in app.caption) and "Which scene does this picture show?" in said(app)  # shown above the answer


def test_listening_plays_the_answer(page, monkeypatch):  # below the answer
    app, _ = page  # page only
    monkeypatch.setattr(speech, "recording", lambda text, language="en": None)  # a computer without a voice
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    next(b for b in app.button if (b.key or "").startswith("listen-")).click().run()  # listen
    assert not app.exception and any("cannot read aloud" in c.value for c in app.caption)  # said plainly


def test_the_page_waits_for_the_engine(monkeypatch):  # opened right after the start
    answers = iter([False, False, True])  # it needs a moment
    monkeypatch.setattr(client, "running", lambda base: next(answers))  # asked once a second
    monkeypatch.setattr(client, "problems", lambda base: [])  # then all is well
    monkeypatch.setattr(client, "quick_state", lambda base: (True, "ready"))  # notes are there
    monkeypatch.setattr(client, "fetch_passage", lambda base, place: f"Text of {place}")  # no book
    app = AppTest.from_file(str(PAGE), default_timeout=10).run()  # first drawing
    assert not app.exception and next(answers, None) is None and app.chat_input  # it waited, then drew the start page
    app.run()  # a second drawing does not ask again
    assert not app.exception  # or the empty list of answers would show


def test_the_storyteller_reads_goes_on_and_stops(page, monkeypatch):  # Listen with the voice model
    app, _ = page  # page only
    orders = []  # what the storyteller was given
    monkeypatch.setitem(FINAL, "text", "1. He left [Ayodhya 12:4].\nThe story: Sita wept [Ayodhya 12:4].")  # a fact and a part
    monkeypatch.setattr(Storyteller, "ready", lambda self: True)  # the model is there
    monkeypatch.setattr(Storyteller, "tell", lambda self, parts: orders.append(parts) or (sound for sound in [b"", *(b"sound" for _ in parts)]))  # a sign of life, then every part
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    next(b for b in app.button if (b.key or "").startswith("listen-")).click().run()  # listen
    time.sleep(.2)  # it works in the background
    app.run()  # the page looks in
    assert not app.exception and len(orders) == 1 and [text for text, _ in orders[0]] == ["He left.", "The story. Sita wept."] and "sorrow" in orders[0][1][1]  # both parts, the second one sad
    assert app.session_state["telling"]["told"] == 2 and any("is reading" in c.value for c in app.caption)  # the browser has both
    app.run()  # something else was clicked
    assert len(orders) == 1  # nothing is made twice
    next(b for b in app.button if (b.key or "").startswith("quiet-")).click().run()  # enough
    assert not app.exception and any((b.key or "").startswith("listen-") for b in app.button) and len(orders) == 1  # the first button is back


def test_a_failing_storyteller_is_said_plainly(page, monkeypatch):  # the helper ended early
    app, _ = page  # page only
    monkeypatch.setattr(Storyteller, "ready", lambda self: True)  # the model is there
    monkeypatch.setattr(Storyteller, "tell", lambda self, parts: (sound for sound in [b""]))  # but nothing comes
    app.chat_input[0].set_value("Why did Rama leave?").run()  # ask
    next(b for b in app.button if (b.key or "").startswith("listen-")).click().run()  # listen
    time.sleep(.2)  # it works in the background
    app.run()  # the page looks in
    assert not app.exception and any("could not go on" in c.value for c in app.caption)  # and it does not try for ever


def test_a_spoken_question_is_checked_before_it_is_asked(page, monkeypatch):  # names may be wrong
    app, asked = page  # page and record
    said_once = [SimpleNamespace(text="", files=[], audio=SimpleNamespace(getvalue=lambda: b"RIFF"))]  # the test tool has no microphone
    monkeypatch.setattr("ramayana_rag.streamlit_app.start.show", lambda book, microphone=True: said_once.pop() if said_once else None)  # as if somebody had spoken
    monkeypatch.setattr(client, "hear", lambda base, recording: (True, "Why did Ram leave?"))  # nearly right
    app.run()  # the recording arrives
    assert not app.exception and asked == [] and app.text_input[0].value == "Why did Ram leave?"  # shown, not asked
    app.text_input[0].set_value("Why did Rama leave?").run()  # correct it
    app.button(key="send-heard").click().run()  # ask
    assert not app.exception and asked[0][0] == "Why did Rama leave?" and not app.text_input  # the corrected words, and the box is gone


def test_silence_is_explained(page, monkeypatch):  # nothing was said
    app, asked = page  # page and record
    said_once = [SimpleNamespace(text="", files=[], audio=SimpleNamespace(getvalue=lambda: b"RIFF"))]  # a recording
    monkeypatch.setattr("ramayana_rag.streamlit_app.start.show", lambda book, microphone=True: said_once.pop() if said_once else None)  # as before
    monkeypatch.setattr(client, "hear", lambda base, recording: (False, "I did not hear any words."))  # reason
    app.run()  # the recording arrives
    assert not app.exception and "did not hear" in app.warning[0].value and asked == []  # said, and nothing asked


def test_answers_are_read_aloud_while_they_are_written(page, monkeypatch):  # the switch
    app, _ = page  # page only
    spoken = []  # filled by the fake
    monkeypatch.setattr(speech, "recording", lambda text, language="en": spoken.append(text) or b"sound")  # no voice in a test
    app.chat_input[0].set_value("Why did Rama leave?").run()  # switched off at first
    assert spoken == []  # silent
    def stream(*args):  # an engine that starts over once
        for text in ("1. Wrong.", "1. Wrong.\n2. Wrong too."):  # first try
            yield "partial", {"text": text}  # growing
        yield "status", {"text": "Writing the answer again"}  # it does not count
        for text in ("1. Rama left.", "1. Rama left.\n2. Sita too."):  # second try
            yield "partial", {"text": text}  # growing
        yield "final", FINAL  # result
    monkeypatch.setattr(client, "stream_answer", stream)  # from now on
    app.toggle(key="aloud").set_value(True).run()  # switch it on
    assert spoken == []  # an old answer is not read
    app.chat_input[0].set_value("Who was Manthara?").run()  # a new one
    app.run()  # drawn again
    assert not app.exception and spoken == ["1. Wrong.", "2. Wrong too.", "1. Rama left.", "2. Sita too."]  # every line once, when it was finished


def test_a_remembered_answer_is_read_aloud_too(page, monkeypatch):  # it comes at once, without growing
    app, _ = page  # page only
    spoken = []  # filled by the fake
    monkeypatch.setattr(speech, "recording", lambda text, language="en": spoken.append(text))  # no voice in a test
    monkeypatch.setattr(client, "stream_answer", lambda *args: (event for event in [("final", FINAL)]))  # from memory
    app.toggle(key="aloud").set_value(True).run()  # switch it on
    app.chat_input[0].set_value("Who was Manthara?").run()  # asked before, somewhere
    app.run()  # drawn again
    assert not app.exception and spoken == [FINAL["text"]]  # read once, as a whole


def test_thoughtful_is_the_usual_way(page):  # facts are one click away
    app, asked = page  # page and record
    app.chat_input[0].set_value("Why did Rama leave?").run()  # as it is
    app.toggle(key="thoughtful").set_value(False).run()  # only facts
    app.chat_input[0].set_value("Who was Manthara?").run()  # next question
    assert [request[4] for request in asked] == [True, False]  # passed on


def test_the_switch_moves_only_after_a_good_connection_test(page, monkeypatch):  # local or OpenAI
    app, asked = page  # page and record
    engine, tried = {"model": "local", "good": False}, []  # what the engine would do
    def choose(base, wanted):  # stands in for the engine
        tried.append(wanted)  # remember the wish
        if engine["good"]:  # the connection works
            engine["model"] = wanted  # switch
        return engine["good"], "Connection tested." if engine["good"] else "There is no OpenAI key yet."  # result
    monkeypatch.setattr(client, "model_state", lambda base: (engine["model"], "name"))  # the engine knows
    monkeypatch.setattr(client, "choose_model", choose)  # no network
    switch = lambda: next(group for group in app.sidebar.button_group if group.label == "Who writes the answers")  # the control as it is now
    switch().set_value("openai").run()  # without a key
    assert not app.exception and switch().value == "local" and "no OpenAI key" in app.sidebar.error[0].value  # back again, with the reason
    app.run()  # another drawing
    assert not app.sidebar.error and tried == ["openai"]  # said once, and not tried again by itself
    engine["good"] = True  # now there is a key
    switch().set_value("openai").run()  # once more
    assert switch().value == "openai" and app.sidebar.success and any("to OpenAI" in c.value for c in app.sidebar.caption)  # switched, and what it means
    engine["model"] = "local"  # the engine was started again
    app.run()  # another drawing
    assert switch().value == "local" and tried == ["openai", "openai"]  # follows the engine, never goes back to OpenAI by itself


def test_an_older_engine_has_no_switch(page, monkeypatch):  # the page is newer than the engine
    app, _ = page  # page only
    monkeypatch.setattr(client, "model_state", lambda base: ("", ""))  # it cannot say
    app.run()  # draw again
    assert not app.exception and any("Restart the app" in c.value for c in app.sidebar.caption)  # what to do


def test_a_translated_answer_shows_its_headings_people_and_the_english_text(page, monkeypatch):  # chosen in the sidebar
    app, asked = page  # page and record
    seen = []  # languages the engine was asked for
    def stream(base, question, kanda, conversation, quick, thoughtful, picture, language=None):  # stands in for the engine
        seen.append(language)  # as it arrived
        yield "final", {**FINAL, "text": "1. राम गए [Ayodhya 12:4].\nThe story: वह रोई [Ayodhya 12:4].", "english": "1. Rama left [Ayodhya 12:4].\nThe story: She wept [Ayodhya 12:4].", "language": "hi"}  # translated
    monkeypatch.setattr(client, "stream_answer", stream)  # from now on
    app.selectbox(key="language").set_value("hi").run()  # Hindi
    app.chat_input[0].set_value("Why did Rama leave?").run()  # an English question
    shown = said(app)  # everything on the page
    assert not app.exception and seen == ["hi"] and "राम गए" in shown and "कहानी" in shown and "The story" not in shown  # heading in Hindi
    assert any("Rama left" in text.value for text in app.text) and any(button.key.startswith("ask-Rama") for button in app.button if button.key)  # to compare, and Rama's card


@pytest.mark.parametrize("current, words", [("local", "runs on this computer"), ("openai", "costs a little money"), ("cloudflare", "free amount")])  # what each one means
def test_the_page_says_where_the_question_goes(page, monkeypatch, current, words):  # before anything is asked
    app, _ = page  # page only
    monkeypatch.setattr(client, "model_state", lambda base: (current, "name"))  # the engine knows
    app.run()  # draw again
    assert not app.exception and any(words in c.value for c in app.sidebar.caption)  # below the switch
