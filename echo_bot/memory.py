"""Explicit user-controlled memories. Temporary chat transcripts are never stored."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class MemoryStore:
    def __init__(self, database_path: str):
        self.database_path = database_path
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL, guild_id TEXT NOT NULL,
                content TEXT NOT NULL CHECK(length(content) <= 500),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def remember(self, user_id: int, guild_id: int, content: str) -> int:
        value = content.strip()
        if not value or len(value) > 500:
            raise ValueError("A memory must contain 1–500 characters.")
        with self._connect() as db:
            cur = db.execute("INSERT INTO memories(user_id,guild_id,content) VALUES(?,?,?)",
                             (str(user_id), str(guild_id), value))
            return int(cur.lastrowid)

    def list_for(self, user_id: int, guild_id: int, limit: int = 20) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("""SELECT id,content,created_at FROM memories
                WHERE user_id=? AND guild_id=? ORDER BY id DESC LIMIT ?""",
                (str(user_id), str(guild_id), max(1, min(limit, 50)))).fetchall()
            return [dict(row) for row in rows]

    def context_for(self, user_id: int, guild_id: int) -> str:
        return "\n".join("- " + x["content"] for x in reversed(self.list_for(user_id, guild_id, 12)))

    def forget(self, user_id: int, guild_id: int, memory_id: int) -> bool:
        with self._connect() as db:
            cur = db.execute("DELETE FROM memories WHERE id=? AND user_id=? AND guild_id=?",
                             (memory_id, str(user_id), str(guild_id)))
            return cur.rowcount > 0

    def clear(self, user_id: int, guild_id: int) -> int:
        with self._connect() as db:
            cur = db.execute("DELETE FROM memories WHERE user_id=? AND guild_id=?",
                             (str(user_id), str(guild_id)))
            return cur.rowcount
