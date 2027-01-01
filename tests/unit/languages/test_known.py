"""Recognising the language of a question, and the headings of an answer."""
import pytest  # many cases

from ramayana_rag.languages import known  # unit under test
from ramayana_rag.reasoning.prompts import THOUGHTFUL_PARTS  # English headings


@pytest.mark.parametrize("question, code", [("कैकेयी ने राम को वनवास क्यों भेजा?", "hi"), ("అనుమంతుడు ఎవరు?", "te"), ("ராமன் யார்?", "ta"), ("রাম কে?", "bn"), ("Who is राम?", None), ("Why did Rama leave?", None), ("राम ने Sita से क्या कहा?", "hi"), ("?!", None)])  # the most used letters decide
def test_the_letters_tell_the_language(question, code):  # without a language model
    assert known.written_in(question) == code  # None stands for Latin letters


def test_the_answer_follows_the_question_unless_a_language_is_chosen():  # the usual way
    assert known.answer_language("राम कौन हैं?", None) == "hi" and known.answer_language("Who is Rama?", None) == "en"  # as asked
    assert known.answer_language("राम कौन हैं?", "en") == "en" and known.answer_language("Who is Rama?", "ta") == "ta"  # as chosen


def test_only_questions_that_are_not_english_need_a_translation():  # a call of the model costs time
    assert known.needs_english("राम कौन हैं?", None) and known.needs_english("Pourquoi Sita entre-t-elle dans le feu ?", "fr")  # other letters, or another language chosen
    assert not known.needs_english("Who is Rama?", None) and not known.needs_english("Why did Rama leave?", "hi") and not known.needs_english("", "hi")  # English, a card clicked, a picture alone


def test_every_language_has_all_headings_and_the_remark():  # nothing may be forgotten
    for code in set(known.LANGUAGES) - {"en"}:  # all translations
        shown = [known.heading_in(part, code) for part in THOUGHTFUL_PARTS]  # four of them
        assert len(set(shown)) == 4 and not set(shown) & set(THOUGHTFUL_PARTS)  # each its own, none in English
        assert known.remark_in("What stays with us", code) and not known.remark_in("The story", code)  # only the opinion is marked


def test_english_headings_stay():  # nothing to translate
    assert known.heading_in("The story", "en") == "The story" and "interpretation" in known.remark_in("What stays with us", "en")  # as before
    assert known.split_heading("**The story:** He left.") == ("The story", "He left.") and known.split_heading("Rama said: go") == ("", "Rama said: go")  # only known headings
