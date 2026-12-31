"""Tests for the writer of chapter notes, without a model."""
from ramayana_rag.indexing.note_store import NoteStore  # finished notes
from ramayana_rag.ingestion.note_writer import NoteWriter  # code under test
from ramayana_rag.llm.errors import ModelFailedError  # the error of a reply that was cut off


class Model:  # stands in for the chat model
    """Answers every request, or fails like a server that cuts off endless repetition."""

    def __init__(self, fails=False):  # behaviour
        self.fails, self.asked = fails, []  # requests received

    def chat(self, role, messages, json_mode):  # same shape as the real method
        """Return one note or raise."""
        self.asked.append(messages[1]["content"])  # keep for assertions
        if self.fails:  # cut off
            raise ModelFailedError("500", "Ask again.")  # as the client does
        return "- a fact [1]\n"  # one note


def test_only_missing_chapters_are_written_and_questions_go_first(tmp_path):  # can be continued
    store, model, waits = NoteStore(tmp_path / "notes.json"), Model(), []  # collaborators
    store.put("Bala 1", "- done before [1]")  # finished earlier
    writer = NoteWriter(model, Model(), {"Bala 2": "one\n\ntwo"}, {"Bala 1": "First", "Bala 2": "Second"}, store, lambda: waits.append(1))  # a dict has get
    assert list(writer.run()) == [("Bala 2", 2, 2)] and waits == [1]  # one left, after giving way
    assert "Bala 2: Second" in model.asked[0] and "[2]\ntwo" in model.asked[0]  # title and numbered paragraphs


def test_endless_repetition_is_asked_again_more_steadily(tmp_path):  # seen on Ayodhya 63
    store, steadier = NoteStore(tmp_path / "notes.json"), Model()  # collaborators
    list(NoteWriter(Model(fails=True), steadier, {"Bala 1": "one"}, {"Bala 1": "First"}, store, lambda: None).run())  # the first model fails
    assert len(steadier.asked) == 1 and store.get("Bala 1")[0].text == "a fact"  # the second one did it


def test_an_unusable_reply_is_asked_again_and_never_counts_as_done(tmp_path):  # it could not be found later
    class Says(Model):  # a model with a fixed reply
        """Always gives the same text."""
        def __init__(self, text):  # what it says
            super().__init__()  # records requests
            self.text = text  # every time
        def chat(self, role, messages, json_mode):  # same shape as the real method
            """Return the fixed text."""
            super().chat(role, messages, json_mode)  # note the request
            return self.text  # as told
    store, parents, titles = NoteStore(tmp_path / "notes.json"), {"Bala 1": "one"}, {"Bala 1": "First"}  # one chapter
    lost = NoteWriter(Says(""), Says("I cannot."), parents, titles, store, lambda: None)  # neither try helps
    assert list(lost.run()) == [] and store.places() == set() and lost.unfinished == ["Bala 1"]  # not saved, and named
    saved = NoteWriter(Says(""), Says("- a fact [1]"), parents, titles, store, lambda: None)  # the second try helps
    assert list(saved.run()) == [("Bala 1", 1, 1)] and saved.unfinished == []  # the next run repairs it
