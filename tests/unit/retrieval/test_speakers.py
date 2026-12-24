"""Who speaks, in invented sentences that are built like those of the translation."""
import pytest  # many cases

from ramayana_rag.retrieval.speakers import people_in, speaker_at, speeches  # units under test


@pytest.mark.parametrize("text, speaker", [  # words before a speech, and who speaks
    ('Then Rama addressed Lakshmana, saying : " Come."', "rama"),  # the usual form
    ('Having thought of Sita, Shri Rama said to Hanuman : " Come."', "rama"),  # others are named too
    ('Then Lakshmana, seeing Bibishana, Sugriva and the monkeys, said : " Come."', "lakshmana"),  # the subject stands first
    ('Shri Rama lay upon the earth. Turning to Lakshmana, he said : " Come."', "rama"),  # he is the one before
    ('Rama wept. Sita was near. She said : " Come."', "sita"),  # she is a woman
    ('When Rama beheld the hut of Lakshmana, he said : " Come."', ""),  # he may be Rama
    ('The messengers informed Ravana, saying : " Come."', ""),  # Ravana only listens
    ('The king said : " Come."', ""),  # no name
    ('Rama rose. The sage was old. He said : " Come."', ""),  # somebody else came between
])
def test_the_speaker_is_found_or_left_open(text, speaker):  # silence is better than a mistake
    assert speeches(text)[-1].speaker == speaker  # as expected


def test_a_speech_goes_on_over_paragraphs_until_it_is_closed():  # long speeches
    chapter = 'Then Rama said : " I leave.\n\n" I shall return." The people wept.\n\nThey went home.'  # two paragraphs, then the narrator
    assert [speaker_at(chapter, chapter.index(word)) for word in ("Then", "leave", "return", "wept", "home")] == ["", "rama", "rama", "", ""]  # only inside


def test_people_have_one_spelling():  # epithets count too
    assert people_in("Raghava and Ramachandra met Vibhishana, the friend of Rama, in Lanka") == ["rama", "bibishana"]  # each once, and no places
