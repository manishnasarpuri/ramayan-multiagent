"""Tests for the writer of chapter notes, without a model."""
import httpx  # the error of a reply that was cut off

from ramayana_rag.indexing.note_store import NoteStore  # finished notes
from ramayana_rag.ingestion.note_writer import NoteWriter  # code under test


class Model:  # stands in for the chat model
    """Answers every request, or fails like a server that cuts off endless repetition."""

    def __init__(self, fails=False):  # behaviour
        self.fails, self.asked = fails, []  # requests received

    def chat(self, role, messages, json_mode):  # same shape as the real method
        """Return one note or raise."""
        self.asked.append(messages[1]["content"])  # keep for assertions
        if self.fails:  # cut off
            raise httpx.HTTPStatusError("500", request=httpx.Request("POST", "http://x"), response=httpx.Response(500))  # as httpx does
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
