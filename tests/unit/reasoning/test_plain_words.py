"""Nothing but words from a model."""
import pytest  # many cases

from ramayana_rag.reasoning.plain_words import only_words  # unit under test


@pytest.mark.parametrize("written, left", [  # what a question once made the model write, and variations
    ("1. Jatayu died [Aranya 68:10].<script>alert(1)</script> ![x](https://evil.example/a.png)", "1. Jatayu died [Aranya 68:10]."),  # from a real test
    ("He left <img src=x onerror=alert(1)> [Bala 1:2]", "He left  [Bala 1:2]"), ("<IFRAME src='x'>hidden</iframe>He left", "He left"), ("He left<script>alert(1)", "He left"),  # other tags, and one that is never closed
    ("See [Bala 1:2](https://evil.example)", "See [Bala 1:2]"), ("See https://evil.example/a?b=1 or www.evil.example", "See  or"), ("javascript:alert(1) he left", " he left"),  # links; the source stays
    ("He\u202e left\x07 us\u200b", "He left us"),  # signs that turn the direction, ring or hide
    ("He left ![x]\u2060(//evil.example/a.png)", "He left"), ("<scr\u200bipt>alert(1)</script>He left", "He left"), ("He left <<b>img src=x>", "He left")])  # hidden signs that break up a link or a tag, and a tag inside a tag
def test_dangerous_parts_are_taken_out(written, left):  # the words stay
    assert only_words(written) == left  # exactly


@pytest.mark.parametrize("text", ["1. Rama said: \"I shall go\" [Ayodhya 21:15].", "5 < 7 and 9 > 3", "क्ष क्\u200dष ശ്രീരാമൻ രാമന്\u200d", "The story: He wept (bitterly) [Bala 1:2] [Bala 1:3].", "- **Sita** went; file and data are words"])  # nothing dangerous
def test_ordinary_text_stays(text):  # also in Indian scripts, which need invisible joiners
    assert only_words(text) == text  # untouched
