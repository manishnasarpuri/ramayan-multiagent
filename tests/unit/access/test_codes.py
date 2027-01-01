"""Access codes: who gets in, and what is kept."""
import pytest  # raises check

from ramayana_rag.access import codes  # unit under test


@pytest.fixture(autouse=True)  # for every test
def no_secret(monkeypatch):  # the computer of the tester may have one
    """Forget a list given by the host."""
    monkeypatch.delenv(codes.VARIABLE, raising=False)  # only the file counts


def test_an_invited_person_gets_in_and_nobody_else(tmp_path):  # the main use
    file = tmp_path / ".access"  # not there yet
    assert codes.members(file) == {} and codes.who("", codes.members(file)) is None  # nobody, also without a code
    code = codes.invite("Tutor", file)  # the first one
    known = codes.members(file)  # as the page reads it
    assert known[codes.who(code, known)] == "Tutor" and known[codes.who(f" {code.lower().replace('-', ' ')} ", known)] == "Tutor"  # also when typed carelessly
    for wrong in ("", "Tutor", code[:-1], code + "A", known and next(iter(known))):  # the name, nearly right, and the fingerprint itself
        assert codes.who(wrong, known) is None  # stays outside


def test_the_code_is_not_kept_and_the_file_is_private(tmp_path):  # a stolen list is of no use
    file = tmp_path / ".access"  # not there yet
    code = codes.invite("Tutor", file)  # shown once
    assert code not in file.read_text() and code.replace("-", "") not in file.read_text() and file.stat().st_mode & 0o077 == 0  # only a fingerprint, only for the owner


def test_a_new_code_replaces_the_old_one_and_a_person_can_be_removed(tmp_path):  # a code was passed on
    file = tmp_path / ".access"  # not there yet
    old, other = codes.invite("Asha", file), codes.invite("Ravi", file)  # two people
    new = codes.invite("Asha", file)  # once more
    assert codes.who(old, codes.members(file)) is None and codes.who(new, codes.members(file)) and codes.who(other, codes.members(file))  # only the old one is gone
    assert codes.remove("Asha", file) and not codes.remove("Asha", file) and list(codes.members(file).values()) == ["Ravi"]  # once


def test_the_secret_of_a_host_counts_instead_of_the_file(tmp_path, monkeypatch):  # there is no file on a host
    mark = codes.fingerprint("ABCDE")  # of some code
    monkeypatch.setenv(codes.VARIABLE, f"Tutor:{mark}, Ravi:{mark[::-1]},broken,:{mark}x")  # two good entries
    codes.invite("Asha", tmp_path / ".access")  # does not count now
    assert sorted(codes.members(tmp_path / ".access").values()) == ["Ravi", "Tutor"]  # broken ones let nobody in
    monkeypatch.setenv(codes.VARIABLE, "")  # set, but empty
    assert codes.members(tmp_path / ".access") == {}  # closed, not open


def test_a_name_cannot_smuggle_in_another_entry(tmp_path):  # commas, colons and lines separate entries
    for name in ("", "a,b", "a:b", "a\nb", "x" * 41):  # all unusable
        with pytest.raises(ValueError):  # refused
            codes.invite(name, tmp_path / ".access")  # nothing is written
    assert not (tmp_path / ".access").exists()  # not even the file


def test_codes_are_long_and_different():  # they cannot be guessed
    made = {codes.new_code() for _ in range(200)}  # many
    assert len(made) == 200 and all(len(code) == 23 for code in made) and len(codes.ALPHABET) ** (codes.GROUPS * codes.LETTERS) > 2 ** 95  # about 99 bits
