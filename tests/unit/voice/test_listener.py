"""From a recording to text, with a helper program that is replaced by a small script."""
import pytest  # expected errors

from ramayana_rag.voice import listener  # unit under test
from ramayana_rag.voice.listener import CannotListen, Listener  # its parts
from ramayana_rag.voice.names import NameFixer  # corrects names

SOUND = b"RIFF" + b"0" * 40  # starts like a WAV file


def ears(folder, script):  # a listener with a replaced helper
    """Return a listener whose helper is a shell script."""
    program = folder / "listen"  # newer than its source, so nothing is compiled
    program.write_text(f"#!/bin/sh\n{script}\n")  # what it does
    program.chmod(0o755)  # may be run
    return Listener(program, NameFixer(["Ravana " * 9]))  # one name


def test_words_are_returned_with_names_corrected(tmp_path):  # the usual case
    assert ears(tmp_path, 'test -s "$1" && echo "Who is Ravna in $2?"').hear(SOUND) == "Who is Ravana in en-IN?"  # recording and language were passed on


@pytest.mark.parametrize("script, sound, reason", [("echo", SOUND, "did not hear"), ("exit 1", SOUND, "could not understand"), ("echo x", b"ID3", "cannot be used")])  # silence, a failure, and another kind of file
def test_failures_say_why(tmp_path, script, sound, reason):  # every case
    with pytest.raises(CannotListen, match=reason):  # with a reason for the reader
        ears(tmp_path, script).hear(sound)  # try it


def test_a_mac_without_the_tools_is_told_what_is_missing(tmp_path, monkeypatch):  # nothing to compile with
    monkeypatch.setattr(listener, "TOOLKITS", tmp_path)  # an empty folder
    with pytest.raises(CannotListen, match="xcode-select"):  # how to get them
        Listener(tmp_path / "bin" / "listen", NameFixer([])).hear(SOUND)  # the helper does not exist
