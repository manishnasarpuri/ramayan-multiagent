"""Reads an answer aloud with the voice of the Mac. Nothing leaves the computer.

Stage 9 of 9: listening instead of reading.
"""
import base64  # sound inside a page
import re  # removes what cannot be spoken
import subprocess  # runs the speech program of the Mac
import tempfile  # a folder that is removed afterwards
from functools import lru_cache  # remembers the voice
from pathlib import Path  # location of the recording

ART = Path(__file__).with_name("art")  # scripts for the page
VOICES = ("Tara", "Samantha")  # an Indian and an American female voice of the Mac; the second is used when the first is missing
SOUND = "aac@24000"  # the full quality of these voices
SLOWEST = 60  # seconds before giving up


def spoken(text: str) -> str:  # pure, so it is easy to test
    """Return an answer without sources, numbers of points and signs."""
    lines = [re.sub(r"\s*\[[^\]]*\]", "", re.sub(r"^\s*(?:\d+[.)]|[-*\u2022])\s+", "", line)).replace("*", "").strip() for line in text.splitlines()]  # words only
    return "\n".join(line for line in lines if line)  # one sentence or part per line, so the voice pauses


def queued(sound: bytes) -> str:  # pure
    """Return a script that plays a recording as soon as the ones before it are finished."""
    return f"<script>{(ART / 'aloud.js').read_text(encoding='utf-8').replace('SOUND', base64.b64encode(sound).decode())}</script>"  # the sound is part of it


def silence() -> str:  # pure
    """Return a script that stops reading aloud."""
    return f"<script>{(ART / 'hush.js').read_text(encoding='utf-8')}</script>"  # at once


def best_voice(listed: str) -> str:  # pure
    """Return the first of our voices that is in the Mac's list; the Mac uses its own voice for a name it does not know."""
    installed = {line.split(" ")[0] for line in listed.splitlines()}  # each line starts with a name
    return next((voice for voice in VOICES if voice in installed), VOICES[-1])  # the best one first


@lru_cache(maxsize=1)  # the list does not change while the app runs
def _voice() -> str:  # asked once
    """Return the voice to use on this Mac."""
    return best_voice(subprocess.run(["say", "-v", "?"], text=True, check=True, capture_output=True, timeout=SLOWEST).stdout)  # all installed voices


def recording(text: str) -> bytes | None:  # takes a second or a few
    """Return the answer as sound that a browser can play, or None when the Mac cannot speak it."""
    with tempfile.TemporaryDirectory() as folder:  # nothing is kept
        file = Path(folder) / "answer.m4a"  # a small format
        try:  # this may be no Mac
            subprocess.run(["say", "-v", _voice(), "-o", str(file), "--file-format=m4af", f"--data-format={SOUND}"], input=spoken(text), text=True, check=True, capture_output=True, timeout=SLOWEST)  # the text goes in directly, not through a command line
            return file.read_bytes()  # the whole recording
        except (OSError, subprocess.SubprocessError):  # no voice
            return None  # the page says so
