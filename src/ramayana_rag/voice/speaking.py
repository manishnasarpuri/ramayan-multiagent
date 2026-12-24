"""The helper program that speaks with feeling. It runs on its own, so that all its memory is free again when it ends.

Stage 9 of 9: storyteller.py starts it and hands over the parts. It needs a Mac with an Apple chip.
"""
import json  # the order from the app
import subprocess  # makes the sound files small
import sys  # talks to the app
import wave  # plain sound files
from pathlib import Path  # locations of files

READY = "PART "  # begins every line that is meant for the app
KEPT = 256 * 1024 * 1024  # bytes kept for later use; without this limit the peak was 12 GB instead of 4
PIECE = 2.0  # seconds of speech made at a time, which keeps the peak low as well
TOKENS = 12.5  # sound tokens for one second of speech
SLOWEST_WORD = 1.2  # seconds; a part that takes longer has gone wrong and is cut off


def main() -> None:  # one order, then the end
    """Read the order and speak part after part, naming each finished file."""
    import mlx.core as mx  # calculates on the Apple chip; loaded only here
    import numpy as np  # sound as numbers
    from mlx_audio.tts.utils import load_model  # knows the voice model
    order = json.load(sys.stdin)  # model, folder and parts
    mx.set_cache_limit(KEPT)  # before anything is calculated
    model = load_model(order["model"])  # one to two seconds
    for number, (text, manner) in enumerate(order["parts"]):  # in reading order
        mx.random.seed(7)  # the same voice every time
        longest = int((len(text.split()) * SLOWEST_WORD + 5) * TOKENS)  # enough for a slow reader
        pieces = list(model.generate_voice_design(text=text, language="English", instruct=manner, stream=True, streaming_interval=PIECE, max_tokens=longest))  # the slow part
        sound = np.concatenate([np.array(piece.audio, dtype=np.float32).reshape(-1) for piece in pieces])  # one recording
        plain = Path(order["folder"]) / f"{number}.wav"  # large, only for a moment
        with wave.open(str(plain), "wb") as file:  # as the Mac expects it
            file.setnchannels(1); file.setsampwidth(2); file.setframerate(pieces[0].sample_rate)  # one channel, 16 bits
            file.writeframes((np.clip(sound, -1, 1) * 32767).astype(np.int16).tobytes())  # whole numbers
        small = plain.with_suffix(".m4a")  # for the browser
        subprocess.run(["afconvert", str(plain), str(small), "-f", "m4af", "-d", "aac"], check=True)  # comes with the Mac
        print(READY + str(small), flush=True)  # ready to be played


if __name__ == "__main__":  # started by storyteller.py
    main()  # do it
