"""Maps spelling variants of names to one canonical form.

Search: matches the different spellings of a name. Also used to compare questions.
"""
import unicodedata  # splits letters from their diacritic marks

ALIASES = {  # variant spelling (plain ascii, lowercase) to canonical name
    "seeta": "sita", "sitha": "sita", "seetha": "sita",  # variants of Sita
    "janaki": "sita", "maithili": "sita", "vaidehi": "sita",  # epithets used for Sita
    "raama": "rama", "ramachandra": "rama",  # variants of Rama
    "lakshmana": "lakshmana", "laxman": "lakshmana", "lakshman": "lakshmana",  # variants of Lakshmana
    "hanuman": "hanuman", "hanumat": "hanuman", "maruti": "hanuman",  # variants of Hanuman
    "ravan": "ravana", "dasaratha": "dasaratha", "dasharatha": "dasaratha",  # more spellings
    "vibhishana": "bibishana", "vibhisana": "bibishana", "bibhishana": "bibishana", "vibishana": "bibishana",  # the book spells Vibhishana as Bibishana
    "chitrakuta": "chittrakuta", "chitrakut": "chittrakuta", "chitrakoot": "chittrakuta",  # the book writes the mountain with two t
    "dashagriva": "ravana", "havana": "ravana", "dasagriva": "ravana",  # the book also names Ravana as Dashagriva and Havana
}


def strip_diacritics(word: str) -> str:  # normalisation step on its own
    """Return the word lowercased with accents and Sanskrit marks removed."""
    decomposed = unicodedata.normalize("NFKD", word)  # separate base letters from marks
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))  # drop the marks
    return plain.lower()  # case never matters for names


def canonical_name(word: str) -> str:  # public entry point
    """Return the canonical form of a word, or its plain form if it has no alias."""
    plain = strip_diacritics(word)  # normalise before the lookup
    return ALIASES.get(plain, plain)  # known variants collapse, others pass through


def variants_of(canonical: str) -> list[str]:  # every known spelling of one canonical name
    """Return the canonical form and every variant that maps to it, in a stable order."""
    spellings = [variant for variant, target in ALIASES.items() if target == canonical]  # variants that point here
    return sorted(set([canonical, *spellings]))  # the canonical form plus its variants, without repeats
