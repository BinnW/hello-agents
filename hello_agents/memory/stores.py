"""
stores.py — Local memory stores.
"""

from __future__ import annotations

import json
import sqlite3
import time
from typing import Any, Dict, List, Optional

from hello_agents.memory.base import BaseMemoryStore
from hello_agents.memory.schema import MemoryItem, MemoryType


class InMemoryStore(BaseMemoryStore):
    """Simple process-local memory store."""

    def __init__(self) -> None:
        self._items: Dict[str, MemoryItem] = {}

    def add(self, item: MemoryItem) -> MemoryItem:
        self._items[item.id] = item
        return item

    def get(self, memory_id: str) -> Optional[MemoryItem]:
        return self._items.get(memory_id)

    def list(
        self,
        memory_type: Optional[MemoryType] = None,
        session_id: Optional[str] = None,
    ) -> List[MemoryItem]:
        items = list(self._items.values())
        if memory_type is not None:
            if not isinstance(memory_type, MemoryType):
                memory_type = MemoryType(memory_type)
            items = [item for item in items if item.type == memory_type]
        if session_id is not None:
            items = [item for item in items if item.session_id == session_id]
        return sorted(items, key=lambda item: item.created_at)

    def update(self, memory_id: str, **updates: Any) -> Optional[MemoryItem]:
        item = self.get(memory_id)
        if item is None:
            return None
        for key, value in updates.items():
            if key == "type" and value is not None:
                value = MemoryType(value)
            if key == "metadata" and isinstance(value, dict):
                item.metadata.update(value)
            elif hasattr(item, key):
                setattr(item, key, value)
        item.touch()
        return item

    def remove(self, memory_id: str) -> bool:
        return self._items.pop(memory_id, None) is not None


class SQLiteMemoryStore(BaseMemoryStore):
    """SQLite-backed document store for memory items."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    importance REAL NOT NULL,
                    metadata TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    ttl_seconds REAL
                )
                """
            )

    def add(self, item: MemoryItem) -> MemoryItem:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO memories
                (id, type, content, session_id, importance, metadata, created_at, updated_at, ttl_seconds)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.id,
                    item.type.value,
                    item.content,
                    item.session_id,
                    item.importance,
                    json.dumps(item.metadata, ensure_ascii=False),
                    item.created_at,
                    item.updated_at,
                    item.ttl_seconds,
                ),
            )
        return item

    def get(self, memory_id: str) -> Optional[MemoryItem]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM memories WHERE id = ?",
                (memory_id,),
            ).fetchone()
        return self._row_to_item(row) if row else None

    def list(
        self,
        memory_type: Optional[MemoryType] = None,
        session_id: Optional[str] = None,
    ) -> List[MemoryItem]:
        clauses: List[str] = []
        params: List[Any] = []
        if memory_type is not None:
            if not isinstance(memory_type, MemoryType):
                memory_type = MemoryType(memory_type)
            clauses.append("type = ?")
            params.append(memory_type.value)
        if session_id is not None:
            clauses.append("session_id = ?")
            params.append(session_id)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM memories{where} ORDER BY created_at",
                params,
            ).fetchall()
        return [self._row_to_item(row) for row in rows]

    def update(self, memory_id: str, **updates: Any) -> Optional[MemoryItem]:
        item = self.get(memory_id)
        if item is None:
            return None
        for key, value in updates.items():
            if key == "metadata" and isinstance(value, dict):
                item.metadata.update(value)
            elif key == "type" and value is not None:
                item.type = MemoryType(value)
            elif hasattr(item, key):
                setattr(item, key, value)
        item.updated_at = time.time()
        self.add(item)
        return item

    def remove(self, memory_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount > 0

    def _row_to_item(self, row: Any) -> MemoryItem:
        return MemoryItem(
            id=row[0],
            type=MemoryType(row[1]),
            content=row[2],
            session_id=row[3],
            importance=row[4],
            metadata=json.loads(row[5] or "{}"),
            created_at=row[6],
            updated_at=row[7],
            ttl_seconds=row[8],
        )
