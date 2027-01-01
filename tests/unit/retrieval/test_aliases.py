"""Tests for name alias mapping."""
from ramayana_rag.retrieval.aliases import canonical_name  # function under test


def test_alias_maps_sita_variant():  # review focus 3
    """Spelling variants and diacritics of Sita map to one name."""
    assert canonical_name("Sītā") == "sita"  # diacritic form
    assert canonical_name("Seeta") == "sita"  # common variant
    assert canonical_name("SITA") == "sita"  # case does not matter


def test_the_mountain_is_found_in_the_spelling_of_the_book():  # it was reported as "not in this book"
    """Usual spellings of Chitrakuta map to the one in the book."""
    assert {canonical_name(word) for word in ("Chitrakuta", "Chitrakoot", "Chittrakuta")} == {"chittrakuta"}  # one name


def test_unknown_word_is_normalised_only():  # words without an alias pass through
    """A word with no alias keeps its letters, lowercased without diacritics."""
    assert canonical_name("Ayodhyā") == "ayodhya"  # diacritic removed
    assert canonical_name("river") == "river"  # plain word unchanged


def test_variants_include_every_spelling_of_a_name():  # a name in a question should bring its other spellings
    """Asking for Sita also brings the epithets the book uses for her."""
    from ramayana_rag.retrieval.aliases import variants_of  # the function under test
    assert "maithili" in variants_of("sita") and "sita" in variants_of("sita")  # both spellings are listed
