"""The agents together: their order, what each leaves on the board, and how often the language model is called."""
import base64  # an invented picture
import json  # reply of the model
import threading  # proves that searches overlap

from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.agents.checker import CheckerAgent  # one of the units under test
from ramayana_rag.agents.coverage import CoverageAgent  # another one
from ramayana_rag.agents.critic import CriticAgent  # tested on its own
from ramayana_rag.agents.feeling import FeelingAgent, feelings_in  # another one
from ramayana_rag.agents.picture import PictureAgent, Seen  # another one
from ramayana_rag.agents.research import ResearchAgent  # another one
from ramayana_rag.agents.orchestrator import Orchestrator  # the orchestrator
from ramayana_rag.agents.wisdom import WisdomAgent, teachings_in  # and another
from ramayana_rag.agents.writer import WriterAgent  # another one
from ramayana_rag.llm.errors import ReplyCut  # a reply without its end
from ramayana_rag.reasoning.answerer import Answerer  # the real line-by-line writer
from ramayana_rag.retrieval.book_names import BookNames  # names in any letters
from ramayana_rag.reasoning.conversation import NO_SCENE, ConversationAgent  # handles pictures
from tests.unit.reasoning.fakes import FakeChat, make_hit  # canned replies and paragraphs
from tests.unit.small_book import WORDS, search  # tiny book

PICTURE = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 60).decode()  # starts like a PNG file


def team(folder, *replies, words=1000):  # builds the whole team
    """Return a team over the small book, and the model that records its calls."""
    chat = FakeChat(list(replies))  # answers in this order
    return Orchestrator(ResearchAgent(search(folder, words)[0]), CoverageAgent(set(WORDS)), WriterAgent(Answerer(chat)), CheckerAgent(), PictureAgent(chat), FeelingAgent(), CriticAgent(lambda place: None), WisdomAgent()), chat  # wired


def test_a_new_question_needs_one_model_call(tmp_path):  # the point of the design
    agents, chat = team(tmp_path, "1. Varuna sends a storm [2].\n2. The boat sinks [3].")  # numbers of passages
    events = list(agents.stream("Who sends the storm?"))  # the whole course
    answer = events[-1][1]  # the result
    assert len(chat.calls) == 1 and answer.citations == ["Bala 2:2", "Bala 2:3"]  # one call, two sources of the book
    assert [name for name, _ in events][:3] == ["status", "status", "reading"] and "partial" in dict(events)  # progress for the page
    assert answer.trace[0].startswith("research, round 1") and answer.trace[1] == "coverage: every name was found"  # each agent left a note


def test_the_research_agent_is_sent_back_for_a_missing_name(tmp_path):  # the coverage agent at work
    agents, _ = team(tmp_path, "1. They sing [2].", words=12)  # only one chapter fits
    answer = agents.answer("Did the storm sink the boat of Mitra?")  # Mitra is in another chapter
    assert answer.rounds == 2 and any("Mitra: " in part for part in answer.subqueries) and "coverage: missing Mitra" in answer.trace  # looked again, once


def test_ordinary_words_are_not_looked_for(tmp_path):  # a capital letter alone makes no name
    board = Board("Did the Ferryman paint the boat for Mitra?", evidence=[make_hit(text="He paints it blue.")])  # one ordinary word, one name
    assert CoverageAgent(set(WORDS), {"mitra", "varuna"}).run(board) == ["Mitra"]  # only the name is missed


def test_names_in_small_letters_are_understood(tmp_path):  # as many people type
    agents, chat = team(tmp_path, "1. x [1].")  # any answer
    agents._spell = BookNames(["Varuna and Mitra. " * 6]).capitals  # knows two names
    answer = agents.answer("how do varuna and mitra each act?")  # without capital letters
    assert answer.subqueries == ["How do Varuna act?", "How do Mitra act?"] and "Question: How do Varuna and Mitra each act?" in chat.calls[0]["messages"][1]["content"]  # one search for each


def test_names_the_book_never_uses_are_not_searched_again(tmp_path):  # a question about something else
    agents, _ = team(tmp_path, "The text does not cover this question.")  # the writer declines
    answer = agents.answer("Did Ekalavya see the storm?")  # nobody of this name
    assert answer.rounds == 1 and answer.citations == [] and answer.trace[-1] == "writer declined"  # no second round, no sources


def test_invented_sources_and_quotations_do_not_get_through(tmp_path):  # the checking agent
    agents, _ = team(tmp_path, "1. Varuna sends a storm [2].\n2. He said \"I am the king of all rivers\" [2].\n3. It sinks [Bala 9:9].")  # one good line, one invented quotation, one invented source
    answer = agents.answer("Who sends the storm?")  # all agents
    assert "king of all rivers" not in answer.text and "9:9" not in answer.text and "king of all rivers" in answer.missing  # gone, and the reader is told


def test_a_repeating_writer_starts_again(tmp_path):  # a known habit of the model
    chat, steady = FakeChat(["1. A storm [2].\n1. A storm [2].\n"]), FakeChat(["1. Varuna sends a storm [2]."])  # the first one repeats
    agents = Orchestrator(ResearchAgent(search(tmp_path)[0]), CoverageAgent(set(WORDS)), WriterAgent(Answerer(chat, steadier=steady)), CheckerAgent(), PictureAgent(chat), FeelingAgent(), CriticAgent(lambda place: None), WisdomAgent())  # with a second try
    events = list(agents.stream("Who sends the storm?"))  # both tries
    assert ("status", "Writing the answer again") in events and events[-1][1].text == "1. Varuna sends a storm [Bala 2:2]."  # only the second one counts


def test_an_empty_question_and_an_empty_book_need_no_model(tmp_path):  # nothing to do
    agents, chat = team(tmp_path)  # no replies prepared
    assert agents.answer("  ").citations == [] and agents.answer("Who?", "Nowhere").rounds == 1 and chat.calls == []  # both end without a call


def test_a_thoughtful_answer_uses_other_instructions_and_one_call(tmp_path):  # the switch
    agents, chat = team(tmp_path, "1. Varuna sends it [2].\nWhat stays with us: Rivers are strong.")  # two parts
    answer = [payload for name, payload in agents.stream("Who sends the storm?", thoughtful=True) if name == "final"][0]  # the result
    assert len(chat.calls) == 1 and "The deeper reason" in chat.calls[0]["messages"][1]["content"]  # its own task
    assert answer.text == "1. Varuna sends it [Bala 2:2].\nWhat stays with us: Rivers are strong."  # the interpretation stays, without a source


def test_a_picture_becomes_a_question(tmp_path):  # two calls: seeing and writing
    agents, chat = team(tmp_path, json.dumps({"seen": "A boat in rain.", "scene": "Varuna sends a storm"}), "1. Varuna sends a storm [2].")  # what it sees, then the answer
    events = list(ConversationAgent(agents, None).stream("", None, "c", False, PICTURE))  # no words
    assert events[-1][1].seen == "A boat in rain." and events[-1][1].citations == ["Bala 2:2"] and len(chat.calls) == 2  # seen, found and written
    assert chat.calls[0]["messages"][0]["images"] == [PICTURE] and ("status", "It may show: Varuna sends a storm") in events  # the picture was sent, and the guess is shown


def test_a_picture_of_something_else_is_said_plainly(tmp_path):  # no scene
    agents, chat = team(tmp_path, json.dumps({"seen": "A car.", "scene": ""}))  # nothing of the book
    answer = list(ConversationAgent(agents, None).stream("What is this?", None, "c", False, PICTURE))[-1][1]  # the result
    assert (answer.text, answer.seen, len(chat.calls)) == (NO_SCENE, "A car.", 1)  # no search, no answer


def test_unusable_pictures_and_replies():  # what may go wrong
    assert PictureAgent.usable(PICTURE) and not PictureAgent.usable("not a picture") and not PictureAgent.usable(base64.b64encode(b"%PDF-1.7 " * 9).decode())  # only PNG and JPEG
    assert PictureAgent(FakeChat(["no JSON"])).run(PICTURE) == Seen("", "") and PictureAgent(FakeChat(["[]"])).run(PICTURE) == Seen("", "")  # as if nothing was seen
    assert PictureAgent.question(Seen("x", "Rama leaves"), "Why?") == "Why? (about this scene: Rama leaves)"  # the reader's words are kept


def test_the_feeling_agent_marks_only_what_the_book_shows(tmp_path):  # for thoughtful answers
    hits = [make_hit(start=n, end=n, text=text) for n, text in enumerate(["He took the road.", "He wept, lamenting in grief and love.", "Trembling with fear and terror she fled."], 4)]  # one plain, two moving
    board = Board("Why?", evidence=hits, thoughtful=True)  # as after the research
    FeelingAgent().run(board)  # read them
    assert board.feelings == [(2, ["grief", "love"]), (3, ["fear"])] and feelings_in("The fearless king") == {"hope and courage": 1}  # numbers as the writer sees them; fearless is no fear


def test_feelings_reach_the_writer_only_for_thoughtful_answers():  # one more line in the task
    chat = FakeChat(["Short answer: x [1].", "1. x [1]."])  # two answers
    list(Answerer(chat).lines("Why?", [make_hit()], True, [(1, ["grief"])])), list(Answerer(chat).lines("Why?", [make_hit()], False, [(1, ["grief"])]))  # both ways
    first, second = (call["messages"][1]["content"] for call in chat.calls)  # what the model read
    assert "[1] grief" in first and "[1] grief" not in second  # facts need none


def test_the_wisdom_agent_marks_only_general_teachings():  # learnings must come from the book
    hits = [make_hit(start=n, end=n, text=text) for n, text in enumerate(["Rama is virtuous and took the road.", "Grief destroys patience, there is nothing more destructive than grief!", "It is the duty of a son to obey his parents."], 4)]  # praise of one man, then two teachings
    board = Board("Why?", evidence=hits, thoughtful=True)  # as after the research
    WisdomAgent().run(board)  # read them
    assert board.teachings == [2, 3] and teachings_in(hits[2].text) == ["it is the duty of a son to obey his parents."]  # numbers as the writer sees them


def test_teachings_reach_the_writer_only_for_thoughtful_answers():  # one more line in the task
    chat = FakeChat(["Short answer: x [1].", "1. x [1]."])  # two answers
    list(Answerer(chat).lines("Why?", [make_hit()], True, teachings=[1])), list(Answerer(chat).lines("Why?", [make_hit()], False, teachings=[1]))  # both ways
    first, second = (call["messages"][1]["content"] for call in chat.calls)  # what the model read
    assert "itself teaches" in first and "After the points" in first and "itself teaches" not in second  # facts need none


def test_a_heading_stays_when_an_invented_quotation_goes(tmp_path):  # the checking agent on a thoughtful answer
    agents, _ = team(tmp_path, "1. Varuna sends it [2].\n2. The boat sinks [3].\nThe story: He cried \"woe to all my ships and sons\" [2]. The boat sinks [3].")  # the quotation is invented
    answer = [payload for name, payload in agents.stream("Who sends the storm?", thoughtful=True) if name == "final"][0]  # the result
    assert answer.text.splitlines()[2] == "The story: The boat sinks [Bala 2:3]." and "woe to all" in answer.missing  # the part goes on under its heading


def test_invented_feelings_and_empty_parts_are_left_out():  # the checking agent on a thoughtful answer
    hits = [make_hit(start=4, end=4, text="Rama rushed out in pursuit of the deer."), make_hit(start=5, end=5, text="A great dread seized him.")]  # only the second shows a feeling
    place = f"{hits[0].kanda} {hits[0].sarga}"  # its chapter
    board = Board("Why?", evidence=hits, thoughtful=True, draft=f"1. He ran and was afraid [{place}:4][{place}:5].\nThe story: Rama feels eager [{place}:4]. Rama feels dread [{place}:5].\nThe deeper reason: The passages do not say.")  # as the writer may write it
    CheckerAgent().run(board)  # compare it with the book
    assert board.text == f"1. He ran and was afraid [{place}:4][{place}:5].\nThe story: Rama feels dread [{place}:5]."  # one feeling and one empty part are gone


def test_the_story_rests_on_the_facts_alone():  # nothing from another event
    hits = [make_hit(start=n, end=n, text=f"Event {n}.") for n in (4, 5, 6)]  # three paragraphs
    place = f"{hits[0].kanda} {hits[0].sarga}"  # their chapter
    board = Board("Why?", evidence=hits, thoughtful=True, draft=f"1. First [{place}:4].\n2. No source.\n3. Second [{place}:5].\nStep 2, the story.\nThe story: He left [{place}:4]. In the war he fell [{place}:6].")  # the last sentence brings in something new
    CheckerAgent().run(board)  # compare
    assert board.text == f"1. First [{place}:4].\n2. Second [{place}:5].\nThe story: He left [{place}:4]." and "without a fact" in board.trace[0]  # it is gone, facts are counted again, and empty words left out


def test_facts_with_bullets_are_facts_too():  # the model does not always write numbers
    hits = [make_hit(start=n, end=n, text=f"Event {n}.") for n in (4, 6)]  # two paragraphs
    place = f"{hits[0].kanda} {hits[0].sarga}"  # their chapter
    board = Board("Why?", evidence=hits, thoughtful=True, draft=f"* First [{place}:4].\nThe story: He left [{place}:4]. In the war he fell [{place}:6].")  # the last sentence brings in something new
    CheckerAgent().run(board)  # compare
    assert board.text == f"1. First [{place}:4].\nThe story: He left [{place}:4]."  # numbered, and the story keeps to it


def test_a_scene_from_today_may_have_its_own_words():  # it is not from the book
    hit = make_hit(start=4, end=4, text="He left.")  # one paragraph
    place = f"{hit.kanda} {hit.sarga}"  # its chapter
    board = Board("Why?", evidence=[hit], thoughtful=True, draft=f"1. He left [{place}:4].\nWhat stays with us: A mother says, \"I only want you to be safe.\" She waits.")  # somebody speaks today
    CheckerAgent().run(board)  # compare
    assert board.text == board.draft and board.missing is None  # untouched, and no warning


def test_a_thoughtful_refusal_is_only_a_refusal(tmp_path):  # no story about something else
    agents, _ = team(tmp_path, "Short answer: The text does not cover this question.\nThe story: Varuna sends a storm [2].")  # as Gemma did with the airline
    answer = [payload for name, payload in agents.stream("Which airline?", thoughtful=True) if name == "final"][0]  # the result
    assert answer.text == "The text does not cover this question." and answer.citations == []  # nothing else


def test_searches_for_both_sides_run_at_the_same_time(tmp_path):  # two people, two searches
    agents, _ = team(tmp_path, "1. x [1].")  # any answer
    finder, meeting = agents._research._search, threading.Barrier(3, timeout=5)  # opens only when three searches are inside
    real = finder.look  # as it was
    finder.look = lambda query, kanda=None: (meeting.wait(), real(query, kanda))[1]  # every search waits for the others
    assert agents.answer("How do Varuna and Mitra each act?").rounds == 1  # one after the other would never open it


def test_the_writer_is_told_about_every_side(tmp_path):  # nothing may be forgotten
    agents, chat = team(tmp_path, "1. x [1].", "1. x [1].")  # two answers
    agents.answer("How do Varuna and Mitra each act?"), agents.answer("Who sends the storm?")  # two sides, and one
    first, second = (call["messages"][1]["content"] for call in chat.calls)  # what the model read
    assert "How do Varuna act?; How do Mitra act?" in first and "several sides" not in second  # only when there are any


def test_a_point_without_a_source_is_not_shown(tmp_path):  # every fact needs its place in the book
    agents, _ = team(tmp_path, "1. Varuna sends a storm [2].\n2. Rama flew to the moon [Bala 9:9].\n3. He built a bridge of gold.\n4. The boat sinks [3].")  # an invented source, and none at all
    answer = agents.answer("Who sends the storm?")  # a plain list
    assert answer.text == "1. Varuna sends a storm [Bala 2:2].\n2. The boat sinks [Bala 2:3]."  # counted again
    assert any("2 lines without a source" in note for note in answer.trace)  # and said


def test_an_answer_without_any_source_is_no_answer(tmp_path):  # nothing in it can be checked
    agents, _ = team(tmp_path, "1. Rama flew to the moon.\nWhat stays with us: The moon is far.")  # invented from the beginning
    answer = [payload for name, payload in agents.stream("Who sends the storm?", thoughtful=True) if name == "final"][0]  # the result
    assert answer.text == "The text does not cover this question." and answer.citations == []  # said plainly


def test_a_true_sentence_stays_when_its_source_is_corrected():  # the fact and the story quote the same words
    hits = [make_hit(start=4, end=4, text="The queen was sad."), make_hit(start=5, end=5, text="I shall go to the forest today, said Rama."), make_hit(start=6, end=6, text="He went out.")]  # the words stand in the second one
    place = f"{hits[0].kanda} {hits[0].sarga}"  # their chapter
    said = f'Rama said "I shall go to the forest today" [{place}:4].'  # the wrong paragraph
    board = Board("Why?", evidence=hits, thoughtful=True, draft=f"1. {said}\nThe story: {said} He was sad [{place}:6].")  # twice the same, and something no fact tells
    CheckerAgent().run(board)  # compare
    assert board.text == f"1. {said}\nThe story: {said}".replace(":4]", ":5]")  # both corrected, both kept
    assert "1 sentences of the story without a fact" in board.trace[0]  # only the other one is gone


def test_a_sourced_answer_is_no_refusal():  # even when it holds such words
    checker = CheckerAgent()  # unit under test
    assert not checker.declines(Board("q", draft="1. Her face was not covered by a veil [Ayodhya 33:2]."))  # a fact
    assert not checker.declines(Board("q", draft="1. It was long [Yuddha 22:34].\n2. How long it took is not in the text [Yuddha 22:35]."))  # one half is answered
    assert checker.declines(Board("q", draft="The text does not cover this question.")) and checker.declines(Board("q", draft="1. The text does not cover this question [Bala 2:1]."))  # these say nothing else


def test_a_shortened_answer_says_so(tmp_path):  # the model reached its greatest length
    class Cut:  # a model that is stopped in the middle
        """Writes one line and a half."""
        def stream(self, role, messages):  # as the real one
            """Yield the beginning of an answer."""
            yield "1. Varuna sends a storm [2].\n2. He said \"I am king\" [2].\n3. The boat si"  # an unfinished line
            raise ReplyCut  # no room left
    agents = Orchestrator(ResearchAgent(search(tmp_path)[0]), CoverageAgent(set(WORDS)), WriterAgent(Answerer(Cut())), CheckerAgent(), PictureAgent(Cut()), FeelingAgent(), CriticAgent(lambda place: None), WisdomAgent())  # the whole team
    answer = agents.answer("Who sends the storm?")  # all agents
    assert answer.text == "1. Varuna sends a storm [Bala 2:2]."  # without the unfinished line
    assert "its end is missing" in answer.missing and "I am king" in answer.missing  # both remarks reach the reader
