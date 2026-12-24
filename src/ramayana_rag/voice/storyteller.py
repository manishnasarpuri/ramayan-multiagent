"""The storyteller: reads a finished answer aloud with feeling, part by part. Nothing leaves the Mac, and Gemma is not needed.

Stage 9 of 9. The same word lists that the feeling agent uses for the book decide how a part is read. The voice is made by Qwen3-TTS in a helper program (speaking.py).
"""
import json  # the order for the helper
import platform  # only Macs with an Apple chip
import queue  # finished parts, handed over by a thread
import re  # finds the ends of sentences
import subprocess  # runs the helper
import sys  # the same Python as the app
import tempfile  # a folder that is removed afterwards
import threading  # listens to the helper
from importlib.util import find_spec  # is the package installed
from pathlib import Path  # locations of files
from typing import Iterator  # return type

from ramayana_rag.agents.feeling import feelings_in  # word lists of feelings
from ramayana_rag.voice.speaking import READY  # begins the lines meant for the app

VOICE = "A warm, gentle Indian woman in her thirties with a soft, melodious voice and a light Indian English accent, telling an old story to her family. "  # who is speaking, the same for every part
FELT = {  # how a feeling sounds, for each list of the feeling agent
    "grief": "She speaks slowly, with deep sorrow.",  # sadness
    "anger": "She speaks with controlled anger, firm and intense.",  # not shouting
    "love": "She speaks tenderly, full of love and quiet devotion.",  # warm
    "joy": "She speaks brightly, with a smile.",  # light
    "fear": "She speaks quietly and tensely, with fear.",  # almost a whisper
    "shame and regret": "She speaks softly, with regret.",  # looking back
    "wonder": "She speaks with wonder and delight.",  # surprise
    "hope and courage": "She speaks with courage and rising excitement.",  # looking ahead
}
CALM = "She speaks calmly and clearly."  # when nothing is felt
BY_PART = {  # parts that are not about the feelings of the story
    "What stays with us": "She speaks softly and closely, as if to a dear friend, with small pauses.",  # never preaching
    "A question for you": "She asks gently and with curiosity.",  # to the listener
}
MOST_WORDS = 80  # of one part; longer ones are divided, so that the first sound comes soon
LONGEST_WAIT = 120  # seconds without a new part before giving up
TICK = 0.3  # seconds between two signs of life


def manner(heading: str, text: str) -> str:  # pure function
    """Return how a part is to be read."""
    if heading in BY_PART:  # its own way
        return BY_PART[heading]  # whatever it tells
    felt = feelings_in(text).most_common(1)  # the strongest feeling, by number of words
    return FELT[felt[0][0]] if felt else CALM  # or none


def parts_of(text: str) -> list[tuple[str, str]]:  # pure function
    """Return an answer without sources as parts to be read, each with its manner."""
    found = []  # in reading order
    for line in filter(str.strip, text.splitlines()):  # one part or point per line
        heading, colon, rest = line.partition(": ")  # perhaps a heading
        heading, words = (heading.strip(), rest) if colon and len(heading.split()) <= 6 and heading[:1].isupper() else ("", line)  # headings are short
        piece = [f"{heading}."] if heading else []  # said first, with a pause after it
        for sentence in re.split(r"(?<=[.!?])\s+|(?<=[.!?][\"\u201d])\s+", words.strip()):  # never in the middle of one
            if piece and sum(len(said.split()) for said in piece) + len(sentence.split()) > MOST_WORDS:  # long enough
                found.append((" ".join(piece), manner(heading, " ".join(piece))))  # read this much
                piece = []  # go on with a new one
            piece.append(sentence)  # add it
        found.append((" ".join(piece), manner(heading, " ".join(piece))))  # the rest
    return found  # ready for the voice


class Storyteller:  # one job: from text to feeling speech
    """Starts the helper and hands over each recording as soon as it is finished."""

    def __init__(self, model: Path) -> None:  # injected
        """Keep the folder of the voice model."""
        self._model = Path(model)  # may be missing

    def ready(self) -> bool:  # asked before every use
        """Return True when this computer can use the voice."""
        return platform.system() == "Darwin" and platform.machine() == "arm64" and (self._model / "config.json").exists() and find_spec("mlx_audio") is not None  # chip, model and package

    def tell(self, parts: list[tuple[str, str]]) -> Iterator[bytes]:  # takes about a third of the time it plays
        """Yield the recording of every part in order, and empty bytes in between as a sign of life; closing it stops the helper."""
        with tempfile.TemporaryDirectory() as folder:  # nothing is kept
            helper = subprocess.Popen([sys.executable, "-m", "ramayana_rag.voice.speaking"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)  # its memory is its own
            try:  # stop it whatever happens
                helper.stdin.write(json.dumps({"model": str(self._model), "folder": folder, "parts": [(text, VOICE + how) for text, how in parts]}))  # the whole order
                helper.stdin.close()  # nothing more to come
                lines: queue.Queue = queue.Queue()  # what the helper says
                threading.Thread(target=self._listen, args=(helper.stdout, lines), daemon=True).start()  # so that waiting can be interrupted
                yield from self._recordings(lines)  # one after the other
            except BrokenPipeError:  # the helper could not start
                return  # the caller sees that parts are missing
            finally:  # finished, stopped or failed
                helper.kill()  # frees its memory
                helper.wait()  # leaves nothing behind

    @staticmethod  # needs no instance state
    def _listen(output, lines: queue.Queue) -> None:  # in its own thread
        """Pass on every line of the helper, and None at its end."""
        for line in output:  # as it is said
            lines.put(line)  # hand it over
        lines.put(None)  # the helper has ended

    @staticmethod  # needs no instance state
    def _recordings(lines: queue.Queue) -> Iterator[bytes]:  # until the helper ends
        """Yield the finished recordings, and empty bytes while waiting."""
        waited = 0.0  # seconds since the last part
        while waited < LONGEST_WAIT:  # something is wrong after that
            try:  # is there anything new
                line = lines.get(timeout=TICK)  # wait a moment
            except queue.Empty:  # not yet
                waited += TICK  # count it
                yield b""  # still working
                continue  # wait again
            if line is None:  # the helper has ended
                return  # nothing more
            if line.startswith(READY):  # other lines come from the voice package
                waited = 0.0  # it goes on
                yield Path(line[len(READY):].strip()).read_bytes()  # the next part
