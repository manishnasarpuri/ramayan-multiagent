"""The saved numbers of chapters and facts, without a model."""
import pytest  # many cases

from ramayana_rag.indexing.vector_table import load_vectors  # unit under test


class Embedder:  # stands in for the small model
    """Counts how often it is asked."""

    def __init__(self):  # nothing asked yet
        """Start at zero."""
        self.asked = 0  # number of calls

    def embed(self, texts):  # same shape as the real method
        """Return the length of every text as its vector."""
        self.asked += 1  # one more call
        return [[float(len(text))] for text in texts]  # one number each


def test_vectors_are_computed_once(tmp_path):  # they are read from the file afterwards
    embedder, file = Embedder(), tmp_path / "chapters.npz"  # nothing saved yet
    assert load_vectors(["a", "bcd"], embedder, file).tolist() == load_vectors(["a", "bcd"], embedder, file).tolist() == [[1.0], [3.0]]  # twice the same
    assert embedder.asked == 1 and [path.name for path in tmp_path.iterdir()] == ["chapters.npz"]  # no second call, and nothing left beside it


@pytest.mark.parametrize("damage", [lambda whole: b"", lambda whole: whole[:60], lambda whole: whole[:-40], lambda whole: b"something else"])  # empty, cut early, cut late, foreign
def test_a_damaged_file_is_made_again(tmp_path, damage):  # the disk was full, or the Mac was switched off
    embedder, file = Embedder(), tmp_path / "chapters.npz"  # as above
    load_vectors(["a", "bcd"], embedder, file)  # saved
    file.write_bytes(damage(file.read_bytes()))  # and damaged
    assert load_vectors(["a", "bcd"], embedder, file).tolist() == [[1.0], [3.0]] and embedder.asked == 2  # computed again instead of failing at every start
