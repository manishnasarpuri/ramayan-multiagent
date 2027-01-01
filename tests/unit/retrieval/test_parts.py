"""One search for each side of a question, by rules."""
import pytest  # many cases

from ramayana_rag.retrieval.parts import divide, names, without_place  # units under test


@pytest.mark.parametrize("question, parts", [  # question and expected searches
    ("How do Sita and Lakshmana each persuade Rama?", ["How do Sita persuade Rama?", "How do Lakshmana persuade Rama?"]),  # two people
    ("How does Kumbhakarna's advice to Ravana differ from Vibhishana's?", ["Kumbhakarna's advice to Ravana", "Vibhishana's advice to Ravana"]),  # one against the other
    ("How does Kaikeyi's first reaction compare with her later demand?", ["Kaikeyi's first reaction", "Kaikeyi: her later demand"]),  # one person, two moments
    ("What does Ravana promise, and what does he threaten?", ["What does Ravana promise", "Ravana: what does he threaten?"]),  # two questions
    ("Why did Kaikeyi demand Rama's exile when she had first been pleased?", ["Kaikeyi had first been pleased"]),  # what was so before
    ("Why did King Dasaratha die?", []),  # one subject
    ("What does Bharata bring back, and why?", []),  # a bare why is no search
    ("who was with him and her", []),  # nobody named
])
def test_divide(question, parts):  # every case
    assert divide(question) == parts  # as expected


def test_names_leave_out_question_words_and_titles():  # who is asked about
    assert names("Why did King Dasaratha send Rama away? Rama left.") == ["Dasaratha", "Rama"]  # each once


@pytest.mark.parametrize("question", ["Describe Sita.", "Explain why Sita left.", "Tell me about Sita", "List the words of Sita", "Can Sita forgive?", "Are there others like Sita?", "For whom did Sita wait?"])  # requests, not people
def test_the_first_word_of_a_request_is_no_name(question):  # it would start a needless search
    assert names(question) == ["Sita"]  # she alone


@pytest.mark.parametrize("question, short", [  # where something happens draws the search to chapters about the place
    ("How do Rama and Bharata each argue about who should rule at Chitrakuta?", "How do Rama and Bharata each argue about who should rule?"),  # from a real test
    ("What does Sita do after Rama repudiates her in Lanka?", "What does Sita do after Rama repudiates her?"), ("Why was Sugriva safe from Bali on the Rishyamuka mountain?", "Why was Sugriva safe from Bali?"),  # other places
    ("In Lanka, what does Hanuman say to Sita?", "What does Hanuman say to Sita?")])  # at the beginning
def test_a_place_is_left_out_for_a_second_search(question, short):  # beside the whole question
    assert without_place(question) == short  # the rest stays as it is


@pytest.mark.parametrize("question", ["What does Sugriva praise in Hanuman?", "What happens in Lanka?", "How does Hanuman reach Lanka?", "Who was Manthara?"])  # a person, nothing else to look for, a goal, and no place
def test_a_place_stays_when_it_is_the_point(question):  # one search is enough
    assert without_place(question) == ""  # nothing to add
