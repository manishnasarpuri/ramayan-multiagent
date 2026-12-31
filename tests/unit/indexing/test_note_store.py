"""Tests for the store of chapter notes."""
import os  # sets the age of a file

from ramayana_rag.indexing.note_store import Note, NoteStore  # code under test


def test_notes_are_taken_apart(tmp_path):  # every form the model uses
    store = NoteStore(tmp_path / "notes.json")  # new file
    store.put("Bala 1", "- Rama left [3, 5].\n2. Sita followed [7-9]\nno source here\n")  # three lines
    assert store.get("Bala 1") == [Note("Rama left", (3, 5)), Note("Sita followed", (7, 8, 9))]  # two usable
    assert store.get("Bala 2") == [] and store.places() == {"Bala 1"}  # nothing else


def test_notes_added_by_another_program_are_seen(tmp_path):  # the engine runs while notes are written
    path = tmp_path / "notes.json"  # shared file
    reader, writer = NoteStore(path), NoteStore(path)  # two programs
    assert reader.places() == set()  # nothing yet
    writer.put("Bala 1", "- a [1]")  # first chapter
    assert reader.places() == {"Bala 1"}  # seen at once
    writer.put("Bala 2", "- b [1]")  # second chapter
    os.utime(path, (1, 1))  # another age, even on a coarse clock
    assert reader.places() == {"Bala 1", "Bala 2"}  # both


def test_a_chapter_without_a_usable_fact_has_no_notes(tmp_path):  # so that it is tried again
    store = NoteStore(tmp_path / "notes.json")  # new file
    store.put("Bala 1", ""), store.put("Bala 2", "no source here"), store.put("Bala 3", "- a [1]")  # nothing, nothing usable, and a fact
    assert store.places() == {"Bala 3"}  # only this one is done
