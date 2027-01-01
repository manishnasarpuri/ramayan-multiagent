"""Reading aloud: what is spoken, and a computer without a voice."""
import subprocess  # replaced by a fake

from ramayana_rag.streamlit_app import speech  # unit under test


def test_sources_and_numbers_are_not_spoken():  # nobody wants to hear them
    assert speech.spoken("1. He **left** [Bala 1:2][Bala 1:3].\n\n- She wept [Bala 2:1].") == "He left.\nShe wept."  # words only


def test_a_computer_without_a_voice_gives_nothing(monkeypatch):  # not a Mac
    def missing(*args, **kwargs):  # the program does not exist
        raise FileNotFoundError("say")  # as Python does
    speech._voice.cache_clear()  # nothing remembered from other tests
    monkeypatch.setattr(subprocess, "run", missing)  # from now on
    assert speech.recording("Hello") is None  # the page can say so


def test_the_text_is_not_part_of_the_command(monkeypatch):  # an answer must never act as an option
    monkeypatch.setattr(speech, "_voice", lambda language: "Tara")  # the list is not asked for
    calls = []  # filled by the fake
    def fake(command, **kwargs):  # writes a small file
        calls.append((command, kwargs["input"]))  # remember both
        open(command[command.index("-o") + 1], "wb").write(b"sound")  # the recording
    monkeypatch.setattr(subprocess, "run", fake)  # from now on
    assert speech.recording("-v evil") == b"sound" and "-v evil" not in calls[0][0] and calls[0][1] == "-v evil"  # sent as text only


def test_the_best_installed_voice_is_chosen():  # the Mac does not report an unknown name
    listed = "Rishi               en_IN    # Hello!\nSamantha            en_US    # Hello!\n"  # as the Mac prints it
    assert speech.best_voice(listed) == "Samantha" and speech.best_voice(listed + "Tara (English (India)) en_IN    # Hello!") == "Tara"  # female both times


def test_every_language_needs_its_own_voice(monkeypatch):  # an English voice cannot read Hindi
    listed = "Eddy (French (France)) fr_FR    # Bonjour\nLekha               hi_IN    # Hello\nThomas              fr_FR    # Bonjour\n"  # as the Mac prints it
    assert speech.voice_of(listed, "hi_IN") == "Lekha" and speech.voice_of(listed, "fr_FR") == "Thomas" and speech.voice_of(listed, "ml_IN") is None  # no novelty voice, and none at all
    monkeypatch.setattr(speech, "_voice", lambda language: None)  # a language without a voice
    assert speech.recording("Hello", "ml") is None  # the page says so


def test_headings_are_spoken_in_the_language_of_the_text():  # not "The story" in the middle of Hindi
    assert speech.translated_headings("1. राम\nThe story: वह रोई।", "hi") == "1. राम\nकहानी: वह रोई।"  # points stay
