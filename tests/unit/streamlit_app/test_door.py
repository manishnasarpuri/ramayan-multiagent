"""The page on the internet: nothing without a code, and no more than allowed."""
import time  # when somebody was last there
from dataclasses import replace  # the usual settings with small changes
from pathlib import Path  # locates the page

import pytest  # fixtures
from streamlit.testing.v1 import AppTest  # runs a page in the test

from ramayana_rag.access import codes  # makes a code
from ramayana_rag.access.limits import Limits  # small limits
from ramayana_rag.config import settings  # replaced for the page
from ramayana_rag.resilience.rate import RateLimiter  # a fresh count
from ramayana_rag.streamlit_app import client, door, passages  # replaced by fakes, and the window with a chapter
from ramayana_rag.voice.storyteller import Storyteller  # must not speak in a test

PAGE = str(Path(client.__file__).with_name("page.py"))  # script under test
FINAL = {"text": "1. Rama left [Ayodhya 12:4].", "citations": ["Ayodhya 12:4"], "rounds": 1, "subqueries": [], "missing": None, "trace": []}  # invented answer


@pytest.fixture  # the app on the internet
def hosted(monkeypatch, tmp_path):  # with one invited person
    """Return the code, the file with the list, and every contact with the engine."""
    monkeypatch.delenv(codes.VARIABLE, raising=False)  # only the file counts
    chosen, contacts = replace(settings.get_settings(), hosted=True, access_file=tmp_path / ".access", usage_file=tmp_path / "usage.json"), []  # nothing of the real app
    monkeypatch.setattr(settings, "get_settings", lambda: chosen)  # for the page
    monkeypatch.setattr(door, "get_settings", lambda: chosen)  # for the door
    monkeypatch.setattr(door, "LIMITS", Limits(chosen.usage_file, 1))  # one question a day
    monkeypatch.setattr(door, "PENALTY", 0)  # no waiting in a test
    monkeypatch.setattr(door, "address_of", lambda *seen: "1.1.1.1")  # the test has no real one
    monkeypatch.setattr(door, "WRONG", RateLimiter(10, 600))  # nothing left from other tests
    monkeypatch.setattr(Storyteller, "ready", lambda self: False)  # no voice model
    for name, value in {"running": True, "problems": [], "quick_state": (True, "ready"), "model_state": ("local", "gemma"), "fetch_passage": "text", "fetch_chapter": []}.items():  # all ways to the engine
        monkeypatch.setattr(client, name, lambda *args, name=name, value=value: contacts.append(name) or value)  # noted
    monkeypatch.setattr(client, "stream_answer", lambda *args: contacts.append("ask") or (event for event in [("final", FINAL)]))  # an answer at once
    return codes.invite("Tutor", chosen.access_file), chosen.access_file, contacts  # what the tests need


def come_in(app, code):  # as a visitor does
    """Type a code and send it."""
    app.text_input[0].set_value(code)  # in the only box
    return app.button[0].click().run()  # the only button


def test_without_a_code_there_is_nothing_but_the_door(hosted):  # a stranger with the link
    _, _, contacts = hosted  # no code
    app = AppTest.from_file(PAGE, default_timeout=10).run()  # opened
    assert not app.exception and len(app.text_input) == 1 and not app.chat_input and not app.sidebar.children and contacts == []  # the engine was not even asked how it is
    for wrong in ("", "Tutor", "AAAAA-AAAAA-AAAAA-AAAAA"):  # some tries
        app = come_in(app, wrong)  # not valid
        assert not app.chat_input and app.error and contacts == []  # still outside


def test_state_set_by_hand_does_not_open_the_door(hosted):  # an invented person
    app = AppTest.from_file(PAGE, default_timeout=10)  # not opened yet
    app.session_state["member"], app.session_state["last_seen"] = "0" * 64, 9e12  # nobody on the list
    assert not app.run().chat_input and len(app.text_input) == 1  # outside


def test_a_visitor_asks_within_the_limit_and_cannot_switch_to_openai(hosted):  # the main use
    code, _, contacts = hosted  # with the code
    app = come_in(AppTest.from_file(PAGE, default_timeout=10).run(), code)  # signed in
    assert not app.exception and app.chat_input and "model_state" not in contacts and any("Tutor" in text.value for text in app.caption)  # greeted, without the switch
    assert not [toggle for toggle in app.sidebar.toggle if toggle.key == "aloud"]  # no voices, which take much memory
    app.chat_input[0].set_value("Why did Rama leave?").run()  # the only one for today
    app.chat_input[0].set_value("Who was Manthara?").run()  # one too many
    assert not app.exception and contacts.count("ask") == 1 and not [button for button in app.button if (button.key or "").startswith("listen-")] and any("tomorrow" in error.value for error in app.error)  # not passed on


def test_signing_out_and_being_removed_forget_everything(hosted):  # a shared computer
    code, file, _ = hosted  # with the code
    app = come_in(AppTest.from_file(PAGE, default_timeout=10).run(), code)  # signed in
    app.chat_input[0].set_value("Why did Rama leave?").run()  # something to forget
    next(button for button in app.sidebar.button if button.label == "Sign out").click().run()  # leaves
    assert not app.chat_input and "conversations" not in app.session_state  # nothing is left
    app = come_in(app, code)  # comes back
    assert app.chat_input and not app.session_state["conversations"][0]["messages"]  # an empty conversation
    codes.remove("Tutor", file)  # the owner takes the code away
    assert not app.run().chat_input and "conversations" not in app.session_state  # at once, also on an open page


def test_a_forgotten_visit_ends(hosted, monkeypatch):  # the computer was left alone
    app = come_in(AppTest.from_file(PAGE, default_timeout=10).run(), hosted[0])  # signed in
    app.session_state["last_seen"] -= door.LONGEST_PAUSE + 1  # an hour ago
    assert not app.run().chat_input and len(app.text_input) == 1  # the code is asked for again


def test_guessing_is_noted_but_locks_nobody_out(hosted, caplog):  # the right code always opens
    import logging  # reads the journal
    app = AppTest.from_file(PAGE, default_timeout=10).run()  # opened
    with caplog.at_level(logging.INFO, "ramayana_rag.security"):  # what the owner sees
        for _ in range(11):  # one more than allowed
            app = come_in(app, "WRONG-CODE")  # not valid
        assert "Too many wrong codes" in app.error[0].value and "many wrong codes" in caplog.text and "WRONG-CODE" not in caplog.text  # said and noted, without the code
        assert come_in(app, hosted[0]).chat_input and "signed in person='Tutor'" in caplog.text and hosted[0] not in caplog.text  # comes in all the same


def window():  # a click in a window does not run the page again, so the page cannot check the visitor
    """Draw the chapter window alone, as after a click inside it."""
    from ramayana_rag.streamlit_app import passages  # the test tool runs these lines as a script of their own
    passages.state.chapter = ("Bala 1", 0, 0)  # what is open
    passages.show_chapter()  # as after a click inside the window


@pytest.mark.parametrize("change", ["removed", "away", "nobody"])  # taken from the list, an hour without a click, never signed in
def test_an_open_chapter_closes_for_who_may_not_read_on(hosted, monkeypatch, change):  # the window checks by itself
    _, file, contacts = hosted  # with one invited person
    monkeypatch.setattr(passages, "get_settings", door.get_settings)  # on the internet
    member = next(iter(codes.members(file)))  # the fingerprint of the tutor
    app = AppTest.from_function(window, default_timeout=10)  # not opened yet
    app.session_state["member"], app.session_state["last_seen"] = member, time.time()  # signed in
    monkeypatch.setattr(passages.st, "rerun", lambda: passages.st.stop())  # the real page would draw the sign-in page now
    assert not app.run().exception and contacts.count("fetch_chapter") == 1  # may read
    if change == "removed":  # by the owner
        codes.remove("Tutor", file)  # no longer on the list
    elif change == "away":  # the computer was left alone
        app.session_state["last_seen"] = time.time() - door.LONGEST_PAUSE - 1  # too long
    else:  # a stranger
        del app.session_state["member"]  # never came in
    assert not app.run().exception and contacts.count("fetch_chapter") == 1  # no further chapter was asked for


def test_visitors_are_told_where_their_question_goes(hosted, monkeypatch):  # before they ask
    told = replace(door.get_settings(), writer="cloudflare")  # as on Streamlit
    monkeypatch.setattr(settings, "get_settings", lambda: told)  # for the page
    monkeypatch.setattr(door, "get_settings", lambda: told)  # for the door
    app = come_in(AppTest.from_file(PAGE, default_timeout=10).run(), hosted[0])  # signed in
    assert not app.exception and any("Cloudflare" in text.value for text in app.sidebar.caption) and not app.sidebar.button_group  # said, and no switch
