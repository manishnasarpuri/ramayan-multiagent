"""Removes the archive.org front matter, OCR spacing and page furniture from the Shastri OCR text.

Not a stage of answering: used only when the index is built, second step.
"""
import re  # line patterns for headings and page furniture

BODY_START = re.compile(r"^BOOK I\.?$")  # the upper-case heading that opens the first book body; the contents list uses mixed case with a title after it
FURNITURE = re.compile(  # lines that repeat on every page and are not story text
    r"^(?:THE RAMAY\w+ OF VALM\w+"  # running head, tolerating OCR slips in the words
    r"|(?:BALA|AYODHYA|ARANYA|KISHKINDHA|SUNDARA|YUDDHA|UTTARA) KANDA"  # running head naming the kanda
    r"|\d{1,4})$"  # a bare page number
)


def clean_shastri(raw: str) -> str:  # pure function: raw OCR text in, book body out
    """Return the text from the first book heading on, with spacing collapsed and page furniture dropped.

    Raises ValueError when no body heading is found.
    """
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()]  # OCR doubles spaces; collapse them and trim each line
    start = next((i for i, line in enumerate(lines) if BODY_START.match(line)), None)  # index of the first book body heading
    if start is None:  # without it the input is not this book
        raise ValueError("Shastri book body not found")  # fail loudly rather than index junk
    body = [line for line in lines[start:] if not FURNITURE.match(line)]  # drop running heads and page numbers
    return "\n".join(body).strip() + "\n"  # one final newline
