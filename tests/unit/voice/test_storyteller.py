"""The storyteller: how a text is divided, how each part is read, and the helper program."""
import subprocess  # replaced by a fake helper
import sys  # runs the fake helper

from ramayana_rag.voice import storyteller  # unit under test
from ramayana_rag.voice.storyteller import MOST_WORDS, Storyteller, manner, parts_of  # its parts


def test_feelings_decide_how_a_part_is_read():  # the word lists of the feeling agent
    assert "sorrow" in manner("What they feel", "He wept in grief.") and "devotion" in manner("", "Her beloved husband")  # two feelings
    assert manner("What happens", "He crossed the river.") == storyteller.CALM and "friend" in manner("What stays with us", "He wept in grief.")  # none, and a part with its own way


def test_a_heading_is_said_first_and_long_parts_are_divided():  # the first sound must come soon
    parts = parts_of("Short answer: He left.\nRama said: go.\n\nWhat happens: " + "He walked on and on. " * 30)  # one short, one without a heading, one long
    assert parts[0][0] == "Short answer. He left." and len(parts) > 3  # divided
    assert all(len(text.split()) <= MOST_WORDS for text, _ in parts) and all(text.endswith(".") for text, _ in parts)  # only between sentences


def helper(monkeypatch, code):  # a small program instead of the voice
    """Let the storyteller start this code."""
    real = subprocess.Popen  # the usual one
    started = []  # to look at it afterwards
    monkeypatch.setattr(storyteller.subprocess, "Popen", lambda command, **options: started.append(real([sys.executable, "-c", code], **options)) or started[-1])  # from now on
    return started  # filled later


def test_recordings_come_one_by_one_and_other_lines_are_ignored(monkeypatch, tmp_path):  # the voice package also prints
    helper(monkeypatch, "import json,sys\norder=json.load(sys.stdin)\nprint('Loaded')\nfor n,(text,how) in enumerate(order['parts']):\n    name=order['folder']+f'/{n}'\n    open(name,'w').write(text)\n    print('PART '+name,flush=True)")  # writes the text as sound
    assert [sound for sound in Storyteller(tmp_path).tell([("One.", "x"), ("Two.", "y")]) if sound] == [b"One.", b"Two."]  # in order


def test_closing_stops_the_helper(monkeypatch, tmp_path):  # its memory must be free again
    started = helper(monkeypatch, "import time\ntime.sleep(60)")  # never finishes
    telling = Storyteller(tmp_path).tell([("One.", "x")])  # begin
    assert next(telling) == b""  # a sign of life
    telling.close()  # the reader has had enough
    assert started[0].poll() is not None  # it is gone


def test_without_a_model_it_is_not_ready(tmp_path):  # the voice of the Mac reads instead
    assert not Storyteller(tmp_path).ready()  # an empty folder
