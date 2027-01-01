"""Takes everything out of a model's text that is not words: HTML, links, pictures and hidden signs.

A question can talk the model into writing such things, even at the end of a line whose source is right. The book holds none of them.
"""
import re  # finds them
import unicodedata  # knows invisible signs

_SCRIPT = re.compile(r"<\s*(script|style|iframe|object|svg)\b.*?(?:<\s*/\s*\1\s*>|$)", re.IGNORECASE | re.DOTALL)  # together with what stands inside
_TAG = re.compile(r"</?[A-Za-z!][^<>]*>?")  # any other tag, also one that is never closed
_PICTURE = re.compile(r"!\[[^\]]*\]\([^)]*\)?")  # a picture in Markdown
_LINK = re.compile(r"(\[[^\]]*\])\([^)]*\)?")  # a link in Markdown; its text may be a source
_ADDRESS = re.compile(r"\b(?:https?|ftp|file|data|javascript|vbscript):[^\s\]]+|\bwww\.[^\s\]]+", re.IGNORECASE)  # a bare address


def only_words(text: str) -> str:  # pure
    """Return the text without HTML, links, pictures and invisible signs; ordinary text and sources stay as they are."""
    text = "".join(sign for sign in text if sign in "\n\t\u200c\u200d" or unicodedata.category(sign) not in ("Cc", "Cf"))  # first of all, because a hidden sign can break up a link; the two joiners are needed in Indian scripts
    before = None  # nothing was looked at yet
    while text != before:  # taking something out can put a new one together; every round makes the text shorter, so this ends
        before = text  # to see whether anything changes
        for wrong, right in ((_SCRIPT, ""), (_TAG, ""), (_PICTURE, ""), (_LINK, r"\1"), (_ADDRESS, "")):  # the most dangerous first
            text = wrong.sub(right, text)  # one kind after the other
    return text.rstrip()  # without spaces at the end
