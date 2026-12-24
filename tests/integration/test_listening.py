"""The real speech recognition of the Mac with a sentence spoken by one of its voices."""
import subprocess  # speaks the sentence

import pytest  # skips where it cannot work

from ramayana_rag.voice.listener import CannotListen, Listener  # unit under test
from ramayana_rag.voice.names import NameFixer  # corrects names


def test_a_spoken_question_is_understood(tmp_path):  # from sound to text
    file = tmp_path / "question.wav"  # the recording
    try:  # not every computer has the voice or the recognition
        subprocess.run(["say", "-v", "Tara", "-o", str(file), "--data-format=LEI16@16000", "Why did Vibhishana leave Ravana?"], check=True, capture_output=True)  # an Indian voice
        text = Listener(tmp_path / "listen", NameFixer(["Ravana Bibishana " * 9], ["vibhishana", "vibishana"])).hear(file.read_bytes())  # the helper is compiled here
    except (OSError, subprocess.SubprocessError, CannotListen) as reason:  # another system
        pytest.skip(str(reason))  # nothing to test
    assert text.startswith("Why did Vib") and text.endswith("leave Ravana?")  # understood
