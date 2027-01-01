"""Personal access codes. Only a fingerprint of each code is kept, so the list cannot be used to sign in.

Before the page: used only when the app is on the internet.
"""
import hashlib  # makes the fingerprint
import hmac  # compares without giving anything away by the time it takes
import os  # the list may come from the host's secret store
import re  # checks a name
import secrets  # chance that cannot be guessed
from pathlib import Path  # the list on this computer

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # without letters and digits that look alike
GROUPS, LETTERS = 4, 5  # such as ABCDE-FGHJK-MNPQR-STUVW, about 99 bits; trying them all is hopeless
VARIABLE = "RAG_ACCESS"  # name of the secret on a host


def new_code() -> str:  # a different one every time
    """Return a new code."""
    return "-".join("".join(secrets.choice(ALPHABET) for _ in range(LETTERS)) for _ in range(GROUPS))  # easy to read out


def fingerprint(code: str) -> str:  # pure
    """Return the fingerprint of a code; small letters, spaces and missing dashes do not matter."""
    return hashlib.sha256(re.sub(r"[\s-]", "", code).upper().encode()).hexdigest()  # enough, because the codes are long and made by chance


def members(file: Path) -> dict[str, str]:  # read again every time, so a removed person is out at once
    """Return fingerprint and name of everybody who may come in, from the host's secret or else from the file."""
    listed = os.environ.get(VARIABLE)  # on a host
    if listed is None:  # on this computer
        listed = file.read_text(encoding="utf-8") if file.exists() else ""  # nobody yet
    found = (re.fullmatch(r"\s*(.+?)\s*:\s*([0-9a-f]{64})\s*", line) for line in re.split(r"[\n,]", listed))  # name and fingerprint
    return {entry[2]: entry[1] for entry in found if entry}  # broken lines let nobody in


def who(code: str, known: dict[str, str]) -> str | None:  # pure
    """Return the fingerprint of the person a code belongs to, or None."""
    given = fingerprint(code)  # what would be on the list
    right = None  # nobody yet
    for listed in known:  # all of them, also after a match
        if hmac.compare_digest(given, listed):  # the time tells nothing
            right = listed  # this one
    return right  # who it is


def invite(name: str, file: Path) -> str:  # the owner adds somebody
    """Add a person to the file, in place of an earlier code of the same name, and return the new code; it is not kept anywhere."""
    if not re.fullmatch(r"[^\n,:]{1,40}", name.strip()):  # these signs separate the entries
        raise ValueError("Please give a name of at most 40 letters, without comma or colon.")  # what to do
    code, others = new_code(), [line for line in (file.read_text(encoding="utf-8") if file.exists() else "").splitlines() if line.strip() and line.partition(":")[0].strip() != name.strip()]  # everybody else stays
    _write(file, [*others, f"{name.strip()}:{fingerprint(code)}"])  # the new one last
    return code  # to be passed on


def remove(name: str, file: Path) -> bool:  # the owner takes somebody out
    """Remove a person from the file and return whether there was one."""
    lines = file.read_text(encoding="utf-8").splitlines() if file.exists() else []  # as it is
    kept = [line for line in lines if line.partition(":")[0].strip() != name.strip()]  # without this name
    if len(kept) < len(lines):  # somebody was removed
        _write(file, kept)  # from now on
    return len(kept) < len(lines)  # whether


def _write(file: Path, lines: list[str]) -> None:  # the only place that writes
    """Write the list so that only the owner of the computer can read it."""
    with open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as out:  # closed to others from the beginning
        out.write("".join(f"{line}\n" for line in lines))  # one person per line
    file.chmod(0o600)  # also when the file was there before
