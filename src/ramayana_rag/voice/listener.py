"""Turns a recording into text with the speech recognition of macOS 26. Nothing is downloaded and nothing leaves the Mac.

Before the agents: a spoken question becomes a typed one. The small helper program is made from listen.swift when it is needed for the first time.
"""
import subprocess  # runs the helper and the compiler
import tempfile  # a folder that is removed afterwards
from pathlib import Path  # locations of files

from ramayana_rag.voice.names import NameFixer  # names that were nearly understood

SOURCE = Path(__file__).with_name("listen.swift")  # the helper as text
TOOLKITS = Path("/Library/Developer/CommandLineTools/SDKs")  # where Apple's command line tools keep their parts
LANGUAGES = ("en-IN", "en-GB", "en-US")  # the first one that is installed; the Indian one knows the names best
MISSING = "language not installed"  # said by the helper
LONGEST_RECORDING = 8_000_000  # bytes, about four minutes
LONGEST_WAIT = 60  # seconds for one recording
LONGEST_BUILD = 180  # seconds for making the helper


class CannotListen(Exception):  # told to the reader
    """The recording could not be turned into text; the message says why."""


class LanguageMissing(CannotListen):  # the others may be there
    """This Mac has no speech recognition for one language."""


class Listener:  # one job: from sound to text
    """Runs the helper and corrects the names."""

    def __init__(self, program: Path, names: NameFixer) -> None:  # injected
        """Keep the place of the helper program and the names."""
        self._program = Path(program)  # made when it is missing or older than its source
        self._names = names  # of the book

    def hear(self, recording: bytes) -> str:  # called with every spoken question
        """Return what was said, with the names of the Ramayana corrected."""
        if not recording.startswith(b"RIFF") or len(recording) > LONGEST_RECORDING:  # the page sends WAV files
            raise CannotListen("This recording cannot be used. Please try again, for less than four minutes.")  # what to do
        self._make()  # once
        with tempfile.TemporaryDirectory() as folder:  # the recording is not kept
            file = Path(folder) / "question.wav"  # for the helper
            file.write_bytes(recording)  # as it came
            text = self._understand(file)  # a fraction of a second
        if not text:  # silence, or no words
            raise CannotListen("I did not hear any words. Please speak a little louder or closer.")  # what to do
        return self._names.fix(text)  # with the book's names

    def _understand(self, file: Path) -> str:  # one recording
        """Return the words of a recording in the first English this Mac knows."""
        for language in LANGUAGES:  # usually the first one
            try:  # it may not be installed
                return self._run([str(self._program), str(file), language], LONGEST_WAIT, "The Mac could not understand the recording.")  # its words
            except LanguageMissing:  # this one is not
                continue  # try the next
        raise CannotListen("This Mac has no speech recognition for English yet. Add English (India) in System Settings, Keyboard, Dictation, or type the question.")  # the recording is not to blame

    def _make(self) -> None:  # the first time only
        """Compile the helper with the first toolkit that fits."""
        if self._program.exists() and self._program.stat().st_mtime >= SOURCE.stat().st_mtime:  # up to date
            return  # nothing to do
        self._program.parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
        kits = [kit for kit in sorted(TOOLKITS.glob("MacOSX2[6-9]*.sdk")) if not kit.is_symlink()]  # versions that know the new speech recognition
        for kit in kits:  # the compiler may be older than the newest one
            try:  # the next one may fit better
                self._run(["xcrun", "swiftc", "-sdk", str(kit), "-target", "arm64-apple-macos26.0", "-parse-as-library", "-O", str(SOURCE), "-o", str(self._program)], LONGEST_BUILD, "")  # about ten seconds
                return  # made
            except CannotListen:  # this one does not fit
                continue  # try another
        raise CannotListen("Speaking needs macOS 26 and Apple's command line tools (xcode-select --install).")  # what is missing

    @staticmethod  # needs no instance state
    def _run(command: list[str], seconds: int, failure: str) -> str:  # one program
        """Return what a program prints; raise CannotListen when it fails."""
        try:  # it may be missing, fail or take too long
            return subprocess.run(command, check=True, capture_output=True, text=True, timeout=seconds, stdin=subprocess.DEVNULL).stdout.strip()  # its text
        except (OSError, subprocess.SubprocessError) as error:  # nearly all the same for the reader
            if MISSING in (getattr(error, "stderr", None) or ""):  # another language may work
                raise LanguageMissing(MISSING) from error  # no fault of the recording
            raise CannotListen(failure) from error  # the details stay in the chain
