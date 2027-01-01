"""The Streamlit page: chat, sources and conversations. Started with python -m ramayana_rag page.

The question is typed here, and the answer and its sources are shown here.
"""
import base64  # sends a picture as text
import time  # how long an answer took
import uuid  # names for conversations
from collections import Counter  # finds the book an answer cites most
from contextlib import closing, nullcontext  # hangs up when the reader stops, and stands for no limit

import httpx  # its errors are shown as a short message
import streamlit as st  # page elements

from ramayana_rag.access import journal  # security events
from ramayana_rag.access.limits import Refused  # no question is left
from ramayana_rag.config.settings import LONGEST_QUESTION, get_settings  # where the voice model is
from ramayana_rag.languages.known import ENGLISH, LANGUAGES, answer_language  # languages of the answers
from ramayana_rag.reasoning.conversation import points_back  # recognises follow-up questions
from ramayana_rag.streamlit_app import answer_view, client, door, look, pictures, speech, start, story  # answers, the API, looks, reading aloud, start page and what it tells
from ramayana_rag.streamlit_app.passages import API  # where the engine runs
from ramayana_rag.voice.reading import Reading  # lets the storyteller work in the background
from ramayana_rag.voice.storyteller import Storyteller, parts_of  # reads with feeling

ALL = "All books"  # no book filter
BOOKS = [ALL, *story.ABOUT]  # books of the epic
INTERRUPTED = "You stopped this answer before it was finished. Ask the question again to get it."  # shown instead of an answer
PICTURE_ONLY = "Which scene does this picture show?"  # shown when a picture is sent without words
AS_ASKED = "As in the question"  # first choice of the language
MODELS = {"local": "Local", "openai": "OpenAI", "cloudflare": "Cloudflare"}  # positions of the switch
MEANS = {"local": "runs on this computer. Nothing is sent and nothing costs money",  # for the line below the switch
         "openai": "sends your question, picture and passages of the book to OpenAI. Every answer costs a little money",  # paid
         "cloudflare": "sends your question, picture and passages of the book to Cloudflare. Costs nothing on its free plan; when the free amount of the day is used up, it stops"}  # free
WRITING = "Writing the rest"  # last step, once the first point is there
LOOK_IN = 0.7  # seconds between two looks for a finished part of a reading
LONGEST_START = 90  # seconds to wait for the engine when the app has just been started
AVATARS = {"user": ":material/person:", "assistant": ":material/auto_stories:"}  # icons beside the messages
HOSTED = get_settings().hosted  # on the internet
STORYTELLER = Storyteller(get_settings().storyteller_dir)  # loads nothing until it is needed
state = st.session_state  # kept while the browser tab is open


def start_conversation() -> None:  # buttons in the sidebar and above the chat
    """Go to the start page; what is asked there begins a new conversation, and earlier ones stay in the list."""
    empty = next((conversation for conversation in state.conversations if not conversation["messages"]), None)  # one that was never used
    if empty is None:  # every conversation has questions
        empty = {"id": str(uuid.uuid4()), "messages": []}  # the API keeps the same id for follow-ups
        state.conversations.insert(0, empty)  # newest first
    state.current, state.picked = empty, None  # an empty conversation shows the start page


def open_question(conversation: dict, first: int) -> None:  # button in the sidebar
    """Show an earlier question in full, in its conversation."""
    state.current, state.picked = conversation, first  # its messages, and where the question is among them


def show_questions() -> None:  # below the settings in the sidebar
    """List every question of this visit, the newest conversation first."""
    asked = [(conversation, [n for n, message in enumerate(conversation["messages"]) if message["role"] == "user"]) for conversation in state.conversations]  # where the questions are
    asked = [(conversation, places) for conversation, places in asked if places]  # empty conversations are not worth listing
    if asked:  # something to go back to
        st.subheader("Your questions")  # list of this visit
    for number, (conversation, places) in enumerate(asked):  # one group per conversation
        if number:  # not the first group
            st.divider()  # keeps conversations apart
        for first in places:  # in the order they were asked
            shown = conversation is state.current and first == (places[-1] if state.picked is None else state.picked)  # the one that is open
            st.button(conversation["messages"][first]["text"], key=f"question-{conversation['id']}-{name_of(conversation['messages'][first], first)}", on_click=open_question, args=(conversation, first), type="primary" if shown and not state.answering else "secondary", disabled=state.answering, width="stretch")  # open it


def show_model() -> None:  # top of the sidebar
    """Draw the switch between the local model, OpenAI and Cloudflare; it moves only when the engine has tested the connection."""
    current, name = client.model_state(API)  # the engine decides, so the switch always shows the truth
    wanted = st.segmented_control("Who writes the answers", list(MODELS), format_func=MODELS.get, default=current or None, required=bool(current), key=f"model-{current}-{state.tries}", disabled=not current or state.answering, width="stretch")  # a new key puts it back after a failed test
    if not current:  # an older engine, or none
        st.caption("Restart the app to use this switch")  # what to do
        return  # nothing to choose
    if wanted and wanted != current and not state.answering:  # the reader wants the other one
        with st.spinner(f"Testing the connection to {'the local model' if wanted == 'local' else MODELS[wanted]}..."):  # a few seconds
            state.switched = client.choose_model(API, wanted)  # whether it worked, and why
        state.tries += 1  # draws the switch anew
        st.rerun()  # with the position the engine reports
    if state.switched:  # just tried
        (st.success if state.switched[0] else st.error)(state.switched[1])  # result of the test
        state.switched = None  # said once
    st.caption(f"{name}: {MEANS[current]}")  # what it means


def show_sidebar(person: str, name: str) -> str | None:  # left side
    """Draw the sidebar and return the chosen book, or None for all."""
    with st.sidebar:  # everything on the left
        st.title("रामायण")  # name of the app
        st.caption("Valmiki's epic, in Shastri's translation")  # which text this is
        if HOSTED:  # the owner's key must not be spent by others
            st.caption(f"Welcome, {name}. Questions left today: {door.LIMITS.left(person)}")  # for this visitor
            if get_settings().writer == "cloudflare":  # not on this computer
                st.caption("Your question and picture are sent to Cloudflare, where Gemma writes the answer. Please write nothing personal")  # before they ask
            st.button("Sign out", icon=":material/logout:", on_click=door.leave, disabled=state.answering, width="stretch")  # forgets everything
        else:  # on the owner's computer
            show_model()  # local, OpenAI or Cloudflare
        st.button("New conversation", icon=":material/add:", on_click=start_conversation, disabled=state.answering, width="stretch")  # start again
        book = st.selectbox("Limit to a book", BOOKS, disabled=state.answering)  # filter
        st.caption(story.ABOUT.get(book, "Searching all seven books"))  # what the book tells
        st.selectbox("Language of the answers", ["", *LANGUAGES], format_func=lambda code: LANGUAGES[code].own if code else AS_ASKED, key="language", disabled=state.answering)  # used for the next question
        st.caption("Ask in any of these languages. The answer is checked against the book in English and then translated, which takes longer")  # what to expect
        ready, about = client.quick_state(API)  # needs notes for every chapter
        st.toggle("Quick answer", key="quick", disabled=not ready or state.answering)  # used for the next question
        st.caption(about)  # what it does, or how far it is
        st.toggle("Thoughtful answer", key="thoughtful", disabled=state.answering)  # used for the next question; on at first
        st.caption("Gives the facts first, then tells the story with its feelings and reasons. Switch it off for the facts alone")  # what to expect
        if not HOSTED:  # the voices belong to the owner's Mac, and every reading takes much memory
            st.toggle("Read answers aloud", key="aloud", disabled=state.answering)  # begins while the answer is still being written
        if state.get("aloud") and st.button("Stop reading", key="hush", icon=":material/volume_off:", width="stretch"):  # enough
            st.html(speech.silence(), unsafe_allow_javascript=True)  # at once
        st.toggle("Evening mode", key="evening", disabled=state.answering)  # dark colours, used on the next drawing
        show_questions()  # everything asked so far
        for problem in client.problems(API):  # usually none
            st.error(problem)  # what to do
    return None if book == ALL else book  # the API expects nothing for all books


def show_answer(answer: dict, key: str, full: bool) -> None:  # one finished answer
    """Draw the text, its sources and the steps behind it."""
    language = answer.get("language", ENGLISH)  # answers of older pages do not say
    if answer.get("seen"):  # a picture was sent
        st.caption(f"What I see in the picture: {answer_view.harmless(answer['seen'])}")  # the reader can judge whether it was understood
    if not answer["citations"]:  # the book does not cover it
        st.info(answer_view.harmless(answer["text"]))  # in its own style
    else:  # an answer with sources
        answer_view.show_points(answer_view.take_apart(answer["text"]), key, language)  # each with its sources
        if answer["quick"]:  # made from notes
            st.caption("Quick answer, from the chapter notes. For a fuller one, switch Quick answer off and ask again.")  # what to do for more
        if answer["missing"]:  # something was left out
            st.caption(f"Note: {answer_view.harmless(answer['missing'])}")  # say what
    with st.expander(f"How I answered, in {answer['seconds']:.0f} seconds" if answer["seconds"] >= 1.5 else "How I answered (remembered from before)"):  # closed at first
        st.text("\n".join([*answer["steps"], f"Search rounds: {answer['rounds']}", f"Looked up: {'; '.join(answer['subqueries']) or 'nothing separately'}", *answer["trace"]]))  # plain list of steps
    if answer.get("english"):  # it was translated
        with st.expander("The checked English text"):  # closed at first
            st.text(answer["english"])  # with its sources, to compare
    if full and answer["citations"]:  # the answer being read
        if not HOSTED:  # as above
            listen(answer["text"], key, language)  # hear it instead
        answer_view.show_more(answer.get("english") or answer["text"], answer["citations"], {answer_view.plain(message["text"]) for conversation in state.conversations for message in conversation["messages"] if message["role"] == "user"}, key)  # people, and what to ask next


def listen(text: str, key: str, language: str = ENGLISH) -> None:  # below the answer being read
    """Offer to read the answer aloud; the recording is made only when it is wanted."""
    storyteller = STORYTELLER.ready() and language == ENGLISH  # she knows no other language
    wanted, state.unread = state.unread and state.get("aloud"), False  # only once, right after the answer was written
    if state.telling and state.telling["key"] == key:  # the storyteller is at work here
        st.button("Stop reading", key=f"quiet-{key}", icon=":material/volume_off:", type="tertiary", on_click=be_quiet)  # in place of the other button
        st.fragment(follow, run_every=LOOK_IN)()  # looks in on its own, while the page itself is finished
    elif st.button("Listen", key=f"listen-{key}", icon=":material/volume_up:", type="tertiary", disabled=state.answering, on_click=begin_telling if storyteller else None, args=(key, text) if storyteller else ()) or wanted:  # clicked without a storyteller, or always wanted
        sound = speech.recording(text, language)  # a second or two, with the voice of the Mac
        if sound is None:  # no voice on this computer
            st.caption("This computer cannot read aloud." if language == ENGLISH else f"This computer has no voice for {LANGUAGES[language].name}.")  # say so
        else:  # ready
            st.audio(sound, format="audio/mp4", autoplay=True)  # starts at once
    if state.hushed:  # stopped a moment ago
        state.hushed = False  # only once
        st.html(speech.silence(), unsafe_allow_javascript=True)  # at once


def begin_telling(key: str, text: str) -> None:  # button below an answer
    """Let the storyteller read an answer from its beginning."""
    be_quiet()  # an earlier reading must not go on
    state.telling = {"key": key, "told": 0, "reading": Reading(STORYTELLER, parts_of(speech.spoken(text)))}  # followed below the answer


def be_quiet() -> None:  # button in its place, and before every new question
    """Stop the storyteller."""
    if state.telling:  # she is at work
        state.telling["reading"].stop()  # frees the memory
        state.telling, state.hushed = None, True  # the page falls silent on its next drawing


def follow() -> None:  # about once a second, without drawing the rest of the page
    """Hand every finished part to the browser and say how it is going."""
    if not state.telling:  # stopped in the meantime
        return  # nothing to follow
    reading, told = state.telling["reading"], state.telling["told"]  # her work, and what the browser has already
    ready = reading.sounds[told:]  # new since the last look
    state.telling["told"] = told + len(ready)  # each is played once
    for sound in ready:  # in order
        st.html(speech.queued(sound), unsafe_allow_javascript=True)  # after the ones before it
    if reading.over and state.telling["told"] < reading.total:  # the helper failed
        st.caption("The storyteller could not go on.")  # say so
    elif not state.telling["told"]:  # the first part takes some seconds
        st.caption(":material/hourglass_top: The storyteller is getting ready. She begins in a few seconds...")  # the click was heard
    else:  # it can be heard
        st.caption("The storyteller is reading.")  # until the reader presses the button


def show_message(message: dict, key: str, full: bool = False) -> None:  # one message of the chat
    """Draw a question, an answer or a failure."""
    with st.chat_message(message["role"], avatar=AVATARS[message["role"]]):  # icon and frame
        if "answer" in message:  # a finished answer
            show_answer(message["answer"], key, full)  # with sources
        elif message.get("failed"):  # something went wrong
            st.error(message["text"])  # short message
        else:  # a question
            st.markdown(message["text"])  # as typed
            if message.get("picture"):  # sent with a picture
                st.image(base64.b64decode(message["picture"]), width=260)  # small, the answer matters more


def forget_repeat(question: str) -> str:  # keeps every question only once
    """Remove the same question asked earlier, on the start page from any conversation and return there, and give the name for the new one."""
    if points_back(question):  # "why did he do that" may mean something else each time
        return uuid.uuid4().hex  # keep both
    places = [state.current] if state.current["messages"] else list(state.conversations)  # where to look
    for conversation in places:  # newest first
        messages = conversation["messages"]  # questions and answers
        for first, message in enumerate(messages):  # from the beginning
            if message["role"] == "user" and answer_view.plain(message["text"]) == answer_view.plain(question):  # asked before
                answered = first + 1 < len(messages) and messages[first + 1]["role"] == "assistant"  # it has an answer
                del messages[first:first + 1 + answered]  # the new one takes its place at the end
                state.current = conversation  # go on there
                return name_of(message, first)  # the same name, so the page sees one question that moved
    return uuid.uuid4().hex  # never asked before


def name_of(message: dict, number: int) -> str:  # for the keys of buttons
    """Return a name that stays with a message when others are removed."""
    return message.get("name", str(number))  # messages of older pages have none


def read_from_here() -> None:  # above the picture or a question
    """Bring this spot to the top of the window when an answer was just finished."""
    if state.finished:  # only once
        st.html(look.BEGIN, unsafe_allow_javascript=True)  # the chat would stay at its end
        state.finished = False  # later drawings leave the window alone


def show_top(scene: str | None) -> None:  # above the chat
    """Draw the way back to the start page and the scene of the book the conversation is about."""
    st.button("Back to the journey", key="back", icon=":material/map:", type="tertiary", on_click=start_conversation, disabled=state.answering)  # this conversation stays in the list
    messages = state.current["messages"]  # the conversation
    if len(messages) <= 2:  # the first question
        read_from_here()  # with the picture in view
    first = state.picked if state.picked is not None else max(number for number, message in enumerate(messages) if message["role"] == "user")  # the question being read
    answer = messages[first + 1].get("answer") if first + 1 < len(messages) else None  # its answer, if there is one
    place = answer_view.place_of(answer["citations"]) if answer else None  # where it happens
    st.html(look.scene(scene, place, story.PLACES[place].name if place is not None else ""))  # picture and map


def show_messages(messages: list[dict]) -> None:  # the conversation so far
    """Draw one question in full, the latest unless another was picked, and the others as single lines that open when clicked."""
    starts = [number for number, message in enumerate(messages) if message["role"] == "user"]  # where each question begins
    for position, first in enumerate(starts):  # oldest first
        end = starts[position + 1] if position + 1 < len(starts) else len(messages)  # up to the next question
        full = first == state.picked if state.picked in starts else position == len(starts) - 1  # the one being read
        name = f"{state.current['id']}-{name_of(messages[first], first)}"  # stays the same while the conversation grows
        if full and state.answering:  # it follows an answer that was just folded
            st.empty()  # these two take the place of that answer; otherwise its sources would stay visible until the new one is finished
            st.empty()  # it stood here when a question is asked again, because the list did not grow
        if full:  # all of it
            read_from_here()  # when it was just written and others stand above it
            for number in range(first, end):  # question and answer
                show_message(messages[number], f"sources-{state.current['id']}-{name_of(messages[number], number)}", True)  # one key per message
            if end == first + 1 and not state.answering:  # stopped while the answer was written
                st.info(INTERRUPTED)  # say why there is none
        else:  # one line
            with st.expander(messages[first]["text"], key=f"earlier-{name}", icon=":material/history:"):  # the question, closed at first
                for number in range(first + 1, end):  # its answer
                    show_message(messages[number], f"sources-{state.current['id']}-{name_of(messages[number], number)}")  # the same key as before
                if end == first + 1:  # stopped while the answer was written
                    st.info(INTERRUPTED)  # say why there is none


def ask_heard() -> None:  # button below the heard question
    """Ask what was understood, as it was corrected."""
    state.wanted, state.heard = state[f"corrected-{state.heard[0]}"], None  # asked on the next drawing


def forget_heard() -> None:  # the other button
    """Throw a spoken question away."""
    state.heard = None  # nothing is asked


def show_heard() -> None:  # above everything else
    """Show what was understood before a minute is spent on it; names may still be wrong."""
    with st.container(border=True, key="heard"):  # stands out
        st.text_input("I heard this. Correct it if a name is wrong.", value=state.heard[1], key=f"corrected-{state.heard[0]}")  # can be changed
        with st.container(horizontal=True):  # side by side
            st.button("Ask", key="send-heard", icon=":material/send:", type="primary", on_click=ask_heard)  # go on; a name beginning with "ask-" would look like a question card
            st.button("Discard", key="forget-heard", on_click=forget_heard)  # never mind


def stop() -> None:  # button beside the steps
    """Give up the answer that is being written; the question stays in the list."""
    state.answering = False  # unlocks the page


def answer(asked: dict, book: str | None, quick: bool, thoughtful: bool, chosen: str | None) -> dict:  # asks and shows progress
    """Show the answer while it is written and return the finished message."""
    failed = {"role": "assistant", "failed": True, "text": "The answer did not arrive. Please try again."}  # used when the reply ends early
    language = answer_language("" if asked["text"] == PICTURE_ONLY else asked["text"], chosen)  # the engine decides in the same way
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):  # the answer's place in the chat
        voice, spoken = st.container(), 0  # where sound is added, and how many lines were read aloud
        voice.html(speech.silence(), unsafe_allow_javascript=True)  # an earlier answer must not go on
        be_quiet()  # nor the storyteller
        started = time.time()  # to show how long it took
        marks = [("Understanding your question", started)]  # when each step began
        place = st.empty()  # rewritten with every event
        st.button("Stop", key="stop", icon=":material/stop_circle:", on_click=stop)  # the only control that works meanwhile
        place.html(look.waiting("Reading your question"))  # until the first event
        st.html(look.FOLLOW, unsafe_allow_javascript=True)  # the window moves along while the answer grows
        try:  # the engine may stop
            with closing(client.stream_answer(API, "" if asked.get("picture") and asked["text"] == PICTURE_ONLY else asked["text"], book, state.current["id"], quick, thoughtful, asked.get("picture"), chosen)) as events:  # a click on Stop hangs up, and the engine stops the model
                for name, data in events:  # as it happens
                    if name == "wait":  # nothing new for half a second
                        state.get("answering")  # reading the state lets Streamlit notice a click on Stop
                    elif name == "status":  # a step of the work
                        if data["text"].endswith("again") and spoken:  # the writer starts over
                            voice.html(speech.silence(), unsafe_allow_javascript=True)  # what was said does not count
                            spoken = 0  # from the beginning
                        if data["text"].startswith("Searching"):  # the first long step
                            marks.append(("Searching and choosing chapters", time.time()))  # note its start
                        place.html(look.waiting(data["text"]))  # which one
                    elif name == "reading":  # the longest step starts
                        marks.append(("Reading the passages", time.time()))  # note its start
                        place.html(look.reading(data["text"]))  # which chapters
                    elif name == "partial":  # points written so far
                        if marks[-1][0] != WRITING:  # the first point
                            marks.append((WRITING, time.time()))  # note its start
                        place.html(answer_view.draft(data["text"], language))  # readable already
                        lines = data["text"].splitlines()  # finished and checked
                        if state.get("aloud") and language == ENGLISH and len(lines) > spoken:  # something new to hear
                            sound = speech.recording("\n".join(lines[spoken:]))  # the engine goes on writing meanwhile
                            spoken = len(lines)  # said once
                            if sound:  # this computer has a voice
                                voice.html(speech.queued(sound), unsafe_allow_javascript=True)  # after the lines before it
                    elif name == "final":  # finished
                        state.unread = not spoken  # an answer from memory was not read yet
                        return {"role": "assistant", "answer": {**data, "quick": quick, "seconds": time.time() - started, "steps": look.durations(marks, time.time())}}  # the message to keep
                    elif name == "error":  # reported by the engine
                        return {**failed, "text": data["text"]}  # its explanation
        except client.NotAccepted as refused:  # the engine is there, but cannot use the question
            return {**failed, "text": str(refused)}  # its reason
        except ValueError:  # something arrived that is no answer
            return {**failed, "text": "The answer could not be read. Please ask again."}  # what to do
        except httpx.HTTPError:  # no connection
            return {**failed, "text": "The app's engine is not reachable. Start it and ask again."}  # what to do
    return failed  # the stream ended without an answer


def main_book(messages: list[dict]) -> str | None:  # chooses the scene
    """Return the book that the last answer with sources cites most, or None."""
    for message in reversed(messages):  # newest first
        cited = message.get("answer", {}).get("citations")  # none for questions and refusals
        if cited:  # an answer with sources
            return Counter(place.split(" ")[0] for place in cited).most_common(1)[0][0]  # the book named most often
    return None  # nothing cited yet


def wait_for_engine() -> None:  # the page is ready sooner than the engine
    """Show a friendly note until the engine answers, once in a visit."""
    if not state.met and not client.running(API):  # it is still loading the search models
        note = st.empty()  # taken away afterwards
        with note.container():  # a small page of its own
            st.html(look.style(None, state.get("evening", False)))  # colours, because nothing is drawn yet
            st.html(look.waiting("The app is starting. This takes about 15 seconds"))  # what is going on
            until = time.time() + LONGEST_START  # not for ever
            while time.time() < until and not client.running(API):  # ask again and again
                time.sleep(1)  # a moment
        note.empty()  # now the real page can be drawn
    state.met = True  # after this the sidebar reports what is wrong


st.set_page_config(page_title="Ask the Ramayana", page_icon=":material/auto_stories:")  # text in a comfortable width
person, visitor = door.visitor() if HOSTED else ("", "")  # nothing below is run before a visitor has signed in
for name, value in (("picked", None), ("answering", False), ("wanted", None), ("finished", False), ("heard", None), ("unread", False), ("telling", None), ("hushed", False), ("met", False), ("problem", None), ("thoughtful", True), ("tries", 0), ("switched", None)):  # pages opened before these existed lack them
    state.setdefault(name, value)  # no earlier question is open, nothing is being answered, clicked or just finished
if "conversations" not in state:  # first visit
    state.conversations = []  # no conversation yet
    start.prepare()  # what is open at first
    start_conversation()  # open one
wait_for_engine()  # usually it is there already
chosen_book = show_sidebar(person, visitor)  # left side
scene = chosen_book or main_book(state.current["messages"])  # whose picture and colour to use
st.html(look.style(scene, state.evening))  # colours and shapes
if state.problem:  # a recording was not understood
    st.warning(state.problem)  # why
    state.problem = None  # said once
if state.heard is not None:  # a spoken question waits
    show_heard()  # to be checked
if state.current["messages"]:  # a conversation is open
    typed = st.chat_input("Ask about the Ramayana, or add a picture" if HOSTED else "Ask about the Ramayana, speak, or add a picture", key="next-question", max_chars=LONGEST_QUESTION, disabled=state.answering, accept_file=True, file_type=start.PICTURES, accept_audio=not HOSTED)  # stays at the bottom
    show_top(scene)  # way back and scene
    show_messages(state.current["messages"])  # one question in full, the others folded
else:  # nothing asked yet
    typed = start.show(chosen_book, not HOSTED)  # typed or clicked
typed, state.wanted = typed or state.wanted, None  # a question clicked below an answer counts as typed
if state.answering:  # the last question waits for its answer
    try:  # a visitor may have used up the day
        with door.LIMITS.turn(person) if HOSTED else nullcontext():  # counted, and given back in every case
            reply = answer(state.current["messages"][-1], chosen_book, state.quick, state.thoughtful, state.language or None)  # wait for it
    except Refused as refusal:  # not now
        journal.note("question refused", person=visitor, reason=str(refusal))  # for the owner
        reply = {"role": "assistant", "failed": True, "text": str(refusal)}  # why
    state.current["messages"].append({**reply, "name": uuid.uuid4().hex})  # keep it
    state.answering, state.finished = False, True  # unlocks the page
    st.rerun()  # draw it with its sources
words, files = (typed or "", []) if isinstance(typed, str) or not typed else (typed.text or "", typed.files)  # clicked questions are plain text, the box gives both
sound = getattr(typed, "audio", None)  # a recording from the microphone
if sound is not None and not words.strip() and not files:  # only spoken
    with st.spinner("Listening to your question"):  # usually less than a second
        understood, text = client.hear(API, sound.getvalue())  # words, or a reason
    state.heard, state.problem = ((uuid.uuid4().hex, text), None) if understood else (None, text)  # one of the two
    st.rerun()  # show it
if words.strip() or files:  # a new question
    data = pictures.fitting(files[0].getvalue()) if files else None  # one picture at a time, a large photo made smaller
    if files and data is None:  # a broken file
        state.problem = "This picture cannot be opened. Please try another JPEG or PNG file."  # shown above the box
        st.rerun()  # nothing is asked
    picture = base64.b64encode(data).decode() if data else None  # as text for the engine
    name = uuid.uuid4().hex if picture else forget_repeat(words)  # keep a question in words only once
    state.current["messages"].append({"role": "user", "text": words.strip() or PICTURE_ONLY, "name": name, "picture": picture})  # keep the question
    state.picked, state.answering = None, True  # the new one is what matters now, and the page is locked
    st.rerun()  # draw it, locked, and answer it
