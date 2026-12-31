"""Lines of a reply that arrives in pieces."""
from ramayana_rag.lines import whole_lines  # unit under test


def test_only_a_line_break_ends_a_line():  # and not a rare sign inside the text
    odd = "a\u2028b\x85c\x0cd"  # three signs at which Python would split
    assert list(whole_lines([odd[:3], odd[3:] + "\r\nsec", "ond\n\nlast"])) == [odd, "second", "", "last"]  # pieces cut anywhere
