import pytest
from echo_bot.memory import MemoryStore

def test_memories_are_scoped_and_deletable(tmp_path):
    store = MemoryStore(str(tmp_path / "echo.sqlite3"))
    item_id = store.remember(10, 100, "Likes sci-fi")
    assert store.list_for(10, 100)[0]["content"] == "Likes sci-fi"
    assert store.list_for(11, 100) == []
    assert store.list_for(10, 101) == []
    assert store.forget(11, 100, item_id) is False
    assert store.forget(10, 100, item_id) is True
    assert store.list_for(10, 100) == []

def test_memory_length_validation(tmp_path):
    store = MemoryStore(str(tmp_path / "echo.sqlite3"))
    with pytest.raises(ValueError):
        store.remember(10, 100, "")
    with pytest.raises(ValueError):
        store.remember(10, 100, "x" * 501)

def test_clear_only_deletes_callers_memories(tmp_path):
    store = MemoryStore(str(tmp_path / "echo.sqlite3"))
    store.remember(10, 100, "first")
    store.remember(11, 100, "second")
    assert store.clear(10, 100) == 1
    assert store.list_for(11, 100)[0]["content"] == "second"
