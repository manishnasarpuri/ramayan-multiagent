"""Corrects a name that the scanned book misprints, whenever its text is read.

Search: the model, the checks and the page all see the right name. The stored text stays as it was scanned.
"""
import re  # whole words only

_MISPRINTS = re.compile(r"\bHavana\b")  # Ravana, with the R read as H; all 62 places were looked at on 2027-01-01


def corrected(text: str) -> str:  # pure function
    """Return the text with the right name; its length stays the same."""
    return _MISPRINTS.sub("Ravana", text)  # also in "Havana's"
