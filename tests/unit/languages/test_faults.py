"""Finding faults in translated lines; most cases were made by a real model."""
import json  # reads the names
import unicodedata  # letters and their scripts

from ramayana_rag.languages.faults import faults, in_digits, names_in, spellings  # units under test
from ramayana_rag.languages.known import HERE, LANGUAGES, script_of  # scripts

LEFT = "Rama leaves the city for 14 years."  # a simple line


def test_good_lines_have_no_fault():  # endings and digits of other scripts are fine
    assert faults(LEFT, "राम 14 साल के लिए नगर छोड़ते हैं।", "hi") == faults(LEFT, "রাম ১৪ বছরের জন্য শহর ছাড়েন।", "bn") == []  # both right
    assert faults(LEFT, "రాముడు 14 సంవత్సరాలు నగరాన్ని విడిచి వెళ్తాడు.", "te") == faults(LEFT, "श्रीराम १४ वर्षांसाठी नगर सोडतात.", "mr") == []  # honour before the name
    assert faults(LEFT, "Rama quitte la ville pour 14 ans.", "fr") == []  # Latin letters belong here


def test_another_person_is_a_fault():  # Tamil once named Ravana instead of Rama
    found = faults(LEFT, "ராவணன் 14 ஆண்டுகள் நகரத்தை விட்டு செல்கிறான்.", "ta")  # the worst mistake
    assert any("Ravana" in fault for fault in found) and any("Rama is missing" in fault for fault in found)  # both sides
    assert faults(LEFT, "Ravana quitte la ville pour 14 ans.", "fr")  # in Latin letters too


def test_a_wrong_number_is_a_fault():  # fourteen years once became four
    assert faults(LEFT, "ராமன் நான்கு ஆண்டுகள் நகரத்தை விட்டு செல்கிறான்.", "ta") == ["a number is different or missing"]  # nothing else is wrong
    assert faults("He kills 14 thousand giants.", "वे 14,000 राक्षसों को मारते हैं।", "hi") == []  # the same number


def test_foreign_letters_are_a_fault():  # a slip of the model, or an English word
    assert "Tamil" in faults("She weeps.", "அவள்凯 அழுகிறாள்.", "ta")[0] and "E" in faults("She weeps.", "તે Exile રડે છે.", "gu")[0]  # Chinese, and Latin


def test_nothing_is_a_fault():  # a line was left out
    assert faults(LEFT, " ", "hi") == ["it is missing"]  # say so


def test_ordinary_words_and_the_book_are_no_persons():  # both look like names
    assert faults("She is the one who kills.", "वह मारने वाली है।", "hi") == []  # not Bali
    assert faults("The Ramayana is old.", "रामायण पुरानी है।", "hi") == [] and faults("The Ramayana is old.", "రామాయణం పాతది.", "te") == []  # not Rama


def test_numbers_become_digits_from_ten_on():  # small ones read better as words
    assert in_digits("Twenty-four days, fourteen years, two boons, ten heads, often") == "24 days, 14 years, two boons, 10 heads, often"  # whole words only


def test_one_person_with_several_names():  # as in the book
    assert names_in("Raghava and Rama met Vibhishana; Shri Rama's bow") == ["Rama", "Bibishana"]  # each once
    assert spellings(["Rama saw Sita."], "hi") == "Rama = राम, Sita = सीता" and spellings(["Rama saw Sita."], "fr") == ""  # for the prompt


def test_the_list_of_names_is_complete_and_in_the_right_letters():  # a slip in the list would make faults
    table = json.loads((HERE / "names.json").read_text(encoding="utf-8"))  # all languages
    assert len({tuple(sorted(names)) for names in table.values()}) == 1 and set(table) == {code for code, language in LANGUAGES.items() if language.script != "LATIN"}  # the same people everywhere
    for code, names in table.items():  # every language
        for spelling in (word for words in names.values() for word in words):  # every spelling
            assert all(script_of(letter) == LANGUAGES[code].script for letter in spelling if unicodedata.category(letter)[0] in "LM"), (code, spelling)  # letters and vowel signs
