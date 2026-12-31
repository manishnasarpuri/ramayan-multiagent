"""Remembers recent questions while the app runs, so repeats and follow-ups need less work; this memory is never written to disk.

Before the agents: looks for a repeated question or a follow-up.
"""
import json  # parses the structured reply
import re  # finds words that point back
from collections import OrderedDict  # drops the oldest entry first
from dataclasses import dataclass, replace  # record of one question and copies of answers
from typing import Callable, Iterator  # types of the model name and the streaming method

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.picture import PictureAgent  # turns a picture into a question
from ramayana_rag.domain.models import Answer, Hit  # result and evidence records
from ramayana_rag.domain.protocols import ChatModel  # the interface the rewriter depends on
from ramayana_rag.llm.errors import Stopped  # the reader left while the model was busy
from ramayana_rag.reasoning.prompts import rewrite_messages  # prompt text lives in prompts.py
from ramayana_rag.retrieval.aliases import strip_diacritics  # plain letters for comparing questions

KEPT_TURNS = 5  # questions remembered per conversation
KEPT_CONVERSATIONS = 20  # conversations remembered
KEPT_ANSWERS = 100  # answers kept for repeated questions
NO_SCENE = "I cannot connect this picture with a scene of the Ramayana."  # shown when a picture is about something else
_POINTS_BACK = re.compile(  # words that need an earlier question to be understood
    r"\b(?:he|she|him|her|hers|his|they|them|their|theirs)\b|\b(?:after|before|about|like|do|did|for|of|to|by) (?:that|this|it|these|those)\b|\b(?:that|this|it)\s*\?*$"  # someone or something named earlier
    r"|^(?:and|but|so|then)\b|\b(?:what|who|where) else\b|^(?:why|how|when|where|who)\s*\?*$|\btell me more\b|\bmore details?\b|^(?:explain|elaborate)\b", re.IGNORECASE)  # or a question that continues


@dataclass(frozen=True)  # immutable record
class Turn:  # one question of a conversation
    """A question as it was asked, its answer and the passages the answer came from."""

    question: str  # the question, in full words when it was a follow-up
    kanda: str | None  # book filter used
    answer: str  # answer text
    evidence: list[Hit]  # passages read for it


def points_back(question: str) -> bool:  # decides whether the conversation is needed to understand a question
    """Return True when the question uses a word that may stand for something said earlier."""
    return bool(_POINTS_BACK.search(question.strip()))  # a rule, no model call


class Rewriter:  # one job: make a follow-up complete
    """Asks the generator model to put the names from the conversation into a follow-up question."""

    def __init__(self, chat: ChatModel):  # model injected so tests can use a fake
        self._chat = chat  # the chat model used for rewriting

    def rewrite(self, question: str, turns: list[Turn]) -> str:  # used for searching and answering
        """Return the question so that it can be understood alone, or unchanged when the reply is unusable."""
        try:  # the model may return something else
            text = json.loads(self._chat.chat("generator", rewrite_messages(question, [(turn.question, turn.answer) for turn in turns]), True))["question"]  # the full question
        except (json.JSONDecodeError, KeyError, TypeError):  # not the expected JSON
            return question  # search for it as asked
        return text.strip() if isinstance(text, str) and text.strip() else question  # never an empty question


class ConversationAgent:  # one job: avoid repeating work
    """Answers through the team of agents, reusing earlier answers and passages where that is safe."""

    def __init__(self, agent, rewriter: Rewriter, model: Callable[[], str] = lambda: ""):  # all injected
        self._agent = agent  # does the searching and answering
        self._rewriter = rewriter  # completes follow-up questions
        self._model = model  # name of the model in use; it can change between two questions
        self._answers: OrderedDict[tuple, tuple[Answer, Turn]] = OrderedDict()  # finished answers by question
        self._conversations: OrderedDict[str, list[Turn]] = OrderedDict()  # recent questions by conversation

    def stream(self, question: str, kanda: str | None = None, conversation: str | None = None, quick: bool = False, picture: str | None = None, thoughtful: bool = False) -> Iterator[tuple[str, object]]:  # same events as the team
        """Yield progress and the final answer, remembering the question for the rest of the conversation."""
        question_log.begin(question or "(a picture)", kanda, quick, self._model())  # a new report
        finished = False  # not yet
        try:  # the reader may stop it
            for name, payload in self._events(question, kanda, conversation, quick, picture, thoughtful):  # progress and the answer
                if name == "final":  # done
                    finished = True  # nothing was cut off
                    question_log.end(self._result(payload))  # close the report
                yield name, payload  # pass it on
        except (GeneratorExit, Stopped):  # nobody reads any more
            if not finished:  # in the middle of the work
                question_log.problem("Stopped, or the page was closed, before the answer was finished.")  # say so
            raise  # as Python expects

    @staticmethod  # needs no instance state
    def _result(answer: Answer) -> str:  # for the last line of the report
        """Say in one sentence how the question ended."""
        if answer.text == NO_SCENE:  # nothing was searched
            return "No scene of the Ramayana was recognised in the picture."  # what to say instead
        if not answer.citations:  # a refusal
            return "No answer, because the passages read do not cover the question."  # not a failure
        return f"{len(answer.text.splitlines())} lines with {len(answer.citations)} different sources."  # what the reader sees

    def _events(self, question: str, kanda: str | None, conversation: str | None, quick: bool, picture: str | None = None, thoughtful: bool = False) -> Iterator[tuple[str, object]]:  # the work itself
        """Yield the events of one question; stream reports on them."""
        turns = self._conversations.get(conversation, []) if conversation else []  # what was asked before
        full = question  # what will be answered
        seen = ""  # no picture yet
        if picture:  # look at it first
            yield "status", "Looking at the picture"  # tell the caller
            found = self._agent.see(picture)  # one model call
            if not found.scene:  # nothing to search for
                yield "final", Answer(NO_SCENE, [], 0, [], None, ["picture: no scene of the Ramayana"], found.seen)  # say what can be seen
                return  # done
            full, seen = PictureAgent.question(found, question), found.seen  # a question in words
            yield "status", f"It may show: {found.scene}"  # the reader can object
        follows = bool(turns) and not picture and points_back(question)  # a first question has nothing to point back to, and a picture speaks for itself
        if follows:  # names may be missing
            yield "status", "Reading the question together with the earlier ones"  # tell the caller
            full = self._rewriter.rewrite(question, turns)  # put them in
            question_log.step("Follow-up", f"understood as \"{full}\"" if full != question else "the question was complete already", "It uses a word such as he, she or that, so the model compared it with the earlier questions.")  # how it was understood
        key = (" ".join(re.findall(r"\w+", strip_diacritics(full))), kanda, quick, thoughtful, self._model())  # small letters, no punctuation; every model gives its own answer
        if key in self._answers:  # asked before
            answer, turn = self._answers[key]  # the saved answer
            self._answers.move_to_end(key)  # recently used
            self._remember(conversation, turn)  # follow-ups work after a repeat too
            question_log.step("Memory", "asked before, so the saved answer is shown; no search, no model")  # the shortest way
            yield "final", replace(answer, trace=[*answer.trace, "shown again from memory"], seen=seen)  # at once
            return  # nothing to compute
        evidence: list[Hit] = []  # passages the answer came from
        if follows and not quick and kanda == turns[-1].kanda and self._agent.covers(full, turns[-1].evidence, kanda):  # the last passages hold what a search would find
            evidence.extend(turns[-1].evidence)  # use them again
            question_log.step("Memory", f"the {len(evidence)} paragraphs read for the last question also hold what a search would find first", "So there is no new search, and the model has read them already.")  # a short way
            events = self._agent.stream_from(full, evidence, thoughtful)  # the model has read them already, so this is quick
        else:  # something new
            question_log.step("Memory", "a new question, so everything is searched" if not follows else "the paragraphs of the last question are not enough, so there is a new search")  # the long way
            events = self._agent.stream(full, kanda, evidence.extend, quick, thoughtful)  # the normal way, or from notes
        for name, payload in events:  # progress and the answer
            if name == "final":  # finished
                if full != question:  # show how it was understood
                    payload = replace(payload, trace=[f"understood as: {full}", *payload.trace], seen=seen)  # in the steps
                turn = Turn(full, kanda, payload.text, evidence)  # record of this question
                if self._model():  # it is known
                    payload = replace(payload, trace=[*payload.trace, f"written by: {self._model()}"])  # the reader can see who wrote it
                if payload.citations:  # a real answer, so not a refusal that a new try might change
                    self._answers[key] = (payload, turn)  # keep it for a repeat
                    self._trim(self._answers, KEPT_ANSWERS)  # drop the oldest
                    self._remember(conversation, turn)  # and for follow-ups
            yield name, payload  # pass it on

    def _remember(self, conversation: str | None, turn: Turn) -> None:  # adds to the conversation
        """Add the question to its conversation and drop what is too old."""
        if conversation is None:  # the caller keeps no conversation
            return  # nothing to add to
        self._conversations[conversation] = [*self._conversations.get(conversation, []), turn][-KEPT_TURNS:]  # the last few only
        self._conversations.move_to_end(conversation)  # recently used
        self._trim(self._conversations, KEPT_CONVERSATIONS)  # drop the oldest

    @staticmethod  # needs no instance state
    def _trim(kept: OrderedDict, most: int) -> None:  # limits the memory used
        """Remove the oldest entries above the limit."""
        while len(kept) > most:  # too many
            kept.popitem(last=False)  # the oldest goes first
