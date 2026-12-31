"""The critic: the right speaker, and nothing touched without proof."""
import pytest  # many cases

from ramayana_rag.agents.critic import CriticAgent  # unit under test

BOOK = {"Ayodhya 1": 'Then Rama said to Lakshmana : " Woe unto me, I must\nleave thee.\n\n" Give up thine anger."\n\nThe king spoke : " I am old."', "Ayodhya 2": 'Rama addressed Lakshmana, saying : " Give up thine anger."'}  # two invented chapters


@pytest.mark.parametrize("text", [  # nothing to correct
    'Rama says, "Woe unto me" [Ayodhya 1:1].',  # right
    'Lakshmana hears Rama say, "Woe unto me" [Ayodhya 1:1].',  # both are named
    'The king says, "I am old" [Ayodhya 1:3].',  # the book gives no name
    'The king felt "woe" [Ayodhya 1:1].',  # nobody is said to speak
    'The king calls it "woe unto me" [Ayodhya 1:1].',  # too short for a sentence of its own
    'Sita says, "Never was this said" [Ayodhya 1:1].',  # not in the book; the checker's work
    'Rama urges Lakshmana to be calm [Ayodhya 2:1].',  # the right way round
    'Lakshmana urges Rama to be calm [Ayodhya 9:9].',  # an unknown place proves nothing
    'Lakshmana urges Rama to be calm [Ayodhya 2:1][Ayodhya 1:3].',  # another source might say so
    'He told Sita, "Woe unto me, I must leave thee" [Ayodhya 1:1].',  # Sita is spoken to, and "he" may be Rama
    'The hero said to Sita, "Woe unto me, I must leave thee" [Ayodhya 1:1].',  # she only listens
    'He looks at the hut of Sita and cries, "Woe unto me, I must leave thee" [Ayodhya 1:1].',  # "he" speaks, whoever that is
    'When Sita came, he said, "Woe unto me, I must leave thee" [Ayodhya 1:1].',  # "he" cannot be Sita
    'Sita waits, as stated in [Ayodhya 1:1]: "Woe unto me, I must leave thee".',  # the book is quoted, nobody is said to speak
    "",  # no text
])
def test_nothing_is_changed_without_proof(text):  # every case
    assert CriticAgent(BOOK.get).review(text) == (text, [])  # word for word


def test_a_wrong_speaker_is_corrected():  # over a line break and a paragraph
    text, changes = CriticAgent(BOOK.get).review('What they feel: The king cried, "Woe unto me, I must leave thee" [Ayodhya 1:1]. He wept [Ayodhya 1:1].\n2. Sita said, "Give up thine anger" [Ayodhya 1:2].')  # two mistakes
    assert text == 'What they feel: In the book, it is Rama who says: "Woe unto me, I must leave thee" [Ayodhya 1:1]. He wept [Ayodhya 1:1].\n1. In the book, it is Rama who says: "Give up thine anger" [Ayodhya 1:2].'  # heading, sources and the rest stay
    assert len(changes) == 2 and "not by Dasaratha" in changes[0]  # the king of this book


@pytest.mark.parametrize("text", [  # the speaker is named, and it is not the one of the book
    'Lakshmana told Sita, "Woe unto me, I must leave thee" [Ayodhya 1:1].',  # speaker and listener
    'Lakshmana weeps, and he says, "Woe unto me, I must leave thee" [Ayodhya 1:1].',  # "he" is plainly Lakshmana
    'According to Lakshmana, who speaks to Sita, "Woe unto me, I must leave thee" [Ayodhya 1:1].',  # "to Lakshmana" does not make him the listener here
])
def test_a_plainly_named_wrong_speaker_is_still_corrected(text):  # the critic must not become blind
    corrected, changes = CriticAgent(BOOK.get).review(text)  # one sentence
    assert corrected.startswith("In the book, it is Rama who says:") and changes[0].endswith("not by Lakshmana")  # the listener is not blamed


def test_turned_roles_are_taken_out_and_points_counted_again():  # code cannot write a new sentence
    text, changes = CriticAgent(BOOK.get).review("1. Lakshmana urges Rama to be calm [Ayodhya 2:1].\n2. Rama leaves [Ayodhya 1:1].")  # the first is the wrong way round
    assert text == "1. Rama leaves [Ayodhya 1:1]." and "Rama speaks to Lakshmana" in changes[0]  # one point is left
