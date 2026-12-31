"""Names typed in any letters, and words that only look like names."""
import pytest  # many cases

from ramayana_rag.retrieval.book_names import BookNames  # unit under test

BOOK = ["Sita and Lakshmana went with Rama. " * 6 + "Thereupon Shabari spoke to him. Describe it to me, and tell him today. They describe the mount, and Rama heard. " + "Today they sang. " * 6]  # an invented book


@pytest.mark.parametrize("typed, meant", [  # as it is typed, and as it is searched
    ("how do sita and lakshmana each persuade rama", "How do Sita and Lakshmana each persuade Rama"),  # all small
    ("WHY DID RAMA LEAVE", "WHY DID Rama LEAVE"),  # all capitals
    ("what is sita's answer?", "What is Sita's answer?"),  # a possessive
    ("who is vibhishana", "Who is Vibhishana"),  # a spelling that the book does not use
    ("What does Rama do today?", "What does Rama do today?"),  # an ordinary word, although the book writes it with a capital letter
    ("", ""),  # nothing typed
])
def test_names_get_their_capital_letter(typed, meant):  # every case
    assert BookNames(BOOK, ["vibhishana"]).capitals(typed) == meant  # nothing else is changed


def test_only_names_count_as_names():  # for the coverage agent
    known = BookNames(BOOK, []).names  # in small letters
    assert {"sita", "rama", "shabari"} <= known and not {"describe", "today", "him"} & known  # a rare name too, but no ordinary word
