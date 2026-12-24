"""Tests for JsonParentStore."""
from ramayana_rag.indexing.parent_store import JsonParentStore  # class under test


def test_parent_store_round_trip(tmp_path):  # saved text must come back after a reload
    path = tmp_path / "parents.json"  # file the store writes to
    store = JsonParentStore(path)  # fresh store backed by that file
    store.put("Ayodhya 12", "Full text of the sarga.")  # save one sarga
    reloaded = JsonParentStore(path)  # a second instance reads the saved file
    assert reloaded.get("Ayodhya 12") == "Full text of the sarga."  # text survives the round trip


def test_parent_store_missing_key_is_none(tmp_path):  # unknown ids return None, not an error
    store = JsonParentStore(tmp_path / "parents.json")  # empty store
    assert store.get("Bala 99") is None  # nothing was stored under this id
