"""Names of the book in sentences that speech recognition wrote down."""
import pytest  # many cases

from ramayana_rag.voice.names import NameFixer, sound  # units under test

BOOK = ["Kaikeyi Ravana Surasa Mainaka Kumbhakarna Rama Lanka Surabhi " * 9, "the queen did demand his exile and track a bridge over the sea to my house differ from advice leave"]  # names nine times, and ordinary words


@pytest.mark.parametrize("heard, meant", [  # as the Mac really wrote them on 2026-12-24, except the last three
    ("Why did Vibhishna leave Ravna?", "Why did Vibhishana leave Ravana?"),  # missing letters
    ("Why did Keiki demand Rama's exile?", "Why did Kaikeyi demand Rama's exile?"),  # by sound
    ("Why did Kai Ke demand it?", "Why did Kaikeyi demand it?"),  # two halves of one name
    ("Who were my Naka and Siurasa?", "Who were Mainaka and Surasa?"),  # one half is an ordinary word
    ("Kumbakana's advice", "Kumbhakarna's advice"),  # the ending stays
    ("Did Rama track the bridge to Lanka?", "Did Rama track the bridge to Lanka?"),  # all known
    ("What is the weather in Mumbai today?", "What is the weather in Mumbai today?"),  # nothing sounds like it
    ("", ""),  # nothing said
])
def test_fix(heard, meant):  # every case
    assert NameFixer(BOOK, ["vibhishana"]).fix(heard) == meant  # as expected


def test_spellings_that_sound_alike_are_equal():  # pure function
    assert sound("Vibhishana") == sound("Vibishan") == sound("Bibishana") and sound("Rama") != sound("Ravana")  # three spellings of one, and two people


def test_an_empty_book_changes_nothing():  # before the build
    assert NameFixer([]).fix("Why did Ravna leave?") == "Why did Ravna leave?"  # no names to choose from
