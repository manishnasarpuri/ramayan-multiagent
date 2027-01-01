"""The sign-in page: nothing else is drawn, asked or loaded until a valid access code was given.

Before the page: used only when the app is on the internet.
"""
import time  # slows down guessing, and ends a forgotten visit

import streamlit as st  # page elements

from ramayana_rag.access import codes, journal  # who may come in, and what happened
from ramayana_rag.access.limits import Limits  # how much
from ramayana_rag.config.settings import get_settings  # where the list is
from ramayana_rag.resilience.rate import RateLimiter  # so many in a minute
from ramayana_rag.streamlit_app.shield import address_of  # who gives a wrong code

LONGEST_PAUSE = 3600  # seconds without a click until the code is asked for again
PENALTY = 1.0  # seconds after a wrong code
LIMITS = Limits(get_settings().usage_file, get_settings().daily_questions, get_settings().daily_total, RateLimiter(get_settings().questions_per_minute, 60))  # shared by all visitors
CLICKS = RateLimiter(240, 60)  # for each person; a program could click without end
WRONG = RateLimiter(10, 600)  # wrong codes of one address; a right code always opens, so nobody can lock others out
state = st.session_state  # kept while the browser tab is open


def leave(why: str = "signed out") -> None:  # button in the sidebar
    """Forget the visitor and everything they asked."""
    journal.note(why, person=codes.members(get_settings().access_file).get(state.get("member"), "removed"))  # a name, not the code
    state.clear()  # the next drawing shows the sign-in page


def inside() -> bool:  # also asked by the chapter window, which is drawn without the page
    """Return whether the visitor is signed in, still on the list and not away for long; if so, the pause begins anew."""
    if state.get("member") not in codes.members(get_settings().access_file) or time.time() - state.get("last_seen", 0) >= LONGEST_PAUSE:  # a stranger, removed, or a forgotten visit
        return False  # the code is needed
    state.last_seen = time.time()  # begin the pause anew
    return True  # may stay


def visitor() -> tuple[str, str]:  # called first at every drawing
    """Return fingerprint and name of the signed-in person; otherwise draw the sign-in page and end the drawing."""
    known = codes.members(get_settings().access_file)  # as the list is now
    if inside() and state.member in known:  # signed in, and still there
        if CLICKS.wait(state.member):  # no human clicks so quickly
            journal.note("too many clicks", person=known[state.member])  # for the owner
            st.warning("That was very quick. Please wait a moment and try again.")  # what to do
            st.stop()  # nothing below this is run
        return state.member, known[state.member]  # come in
    if "member" in state:  # removed from the list, or away for long
        leave("visit ended")  # nothing of the visit may remain
    st.title("रामायण")  # name of the app
    with st.form("door"):  # sent as a whole
        code = st.text_input("Your access code", type="password", max_chars=60, autocomplete="current-password")  # not shown
        sent = st.form_submit_button("Come in", type="primary")  # or the return key
    st.caption("This app is private. You get a code from the person who sent you the link.")  # what to do
    if sent:  # a code was given
        person = codes.who(code, known)  # whose
        if person:  # on the list
            state.member, state.last_seen = person, time.time()  # from now on
            journal.note("signed in", person=known[person])  # who
            st.rerun()  # draw the real page
        address = address_of(st.context.headers.get("X-Forwarded-For", ""), st.context.ip_address or "unknown", get_settings().proxies)  # where it comes from
        many = WRONG.wait(address) > 0  # somebody may be guessing
        journal.note("many wrong codes" if many else "wrong code", address=address)  # a sign for the owner
        time.sleep(PENALTY * (3 if many else 1))  # guessing takes long
        st.error("Too many wrong codes. Please check the code with the person who sent it to you." if many else "This code is not valid.")  # no hint why
    st.stop()  # nothing below this is run
