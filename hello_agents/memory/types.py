"""
types.py — Concrete memory types.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

from hello_agents.memory.base import BaseEmbedding, BaseMemory, BaseMemoryStore
from hello_agents.memory.embeddings import TFIDFEmbedding
from hello_agents.memory.graph_stores import Neo4jGraphStore
from hello_agents.memory.schema import MemoryConfig, MemoryItem, MemorySearchResult, MemoryType
from hello_agents.memory.stores import InMemoryStore
from hello_agents.memory.vector_stores import QdrantVectorStore, qdrant_payload_to_item


class _MemoryBase(BaseMemory):
    """Shared local implementation for one memory type."""

    memory_type = MemoryType.WORKING

    def __init__(
        self,
        store: Optional[BaseMemoryStore] = None,
        embedding: Optional[BaseEmbedding] = None,
        config: Optional[MemoryConfig] = None,
        vector_store: Optional[QdrantVectorStore] = None,
        graph_store: Optional[Neo4jGraphStore] = None,
    ) -> None:
        self.store = store or InMemoryStore()
        self.embedding = embedding or TFIDFEmbedding()
        self.config = config or MemoryConfig()
        self.vector_store = vector_store
        self.graph_store = graph_store

    def add(self, content: str, **kwargs: Any) -> MemoryItem:
        metadata = dict(kwargs.get("metadata") or {})
        item = MemoryItem(
            type=self.memory_type,
            content=content,
            session_id=kwargs.get("session_id", "default"),
            importance=kwargs.get("importance", 0.5),
            metadata=metadata,
            ttl_seconds=kwargs.get("ttl_seconds"),
        )
        return self.store.add(item)

    def search(self, query: str, **kwargs: Any) -> List[MemorySearchResult]:
        session_id = kwargs.get("session_id")
        top_k = int(kwargs.get("top_k", self.config.default_top_k))
        metadata_filter = kwargs.get("metadata_filter") or {}
        self.cleanup()
        results: List[MemorySearchResult] = []
        for item in self.store.list(memory_type=self.memory_type, session_id=session_id):
            if not self._metadata_matches(item, metadata_filter):
                continue
            score = self._score(query, item)
            if score > 0 or not query:
                results.append(MemorySearchResult(item=item, score=score, reason=self.memory_type.value))
        results.sort(key=lambda result: result.score, reverse=True)
        return results[:top_k]

    def update(self, memory_id: str, **updates: Any) -> Optional[MemoryItem]:
        item = self.store.update(memory_id, **updates)
        if item is not None:
            self._sync_external(item)
        return item

    def remove(self, memory_id: str) -> bool:
        if self.vector_store is not None:
            self.vector_store.delete(memory_id)
        if self.graph_store is not None:
            self.graph_store.delete_memory(memory_id)
        return self.store.remove(memory_id)

    def summary(self, **kwargs: Any) -> str:
        session_id = kwargs.get("session_id")
        top_k = int(kwargs.get("top_k", self.config.default_top_k))
        items = self.store.list(memory_type=self.memory_type, session_id=session_id)
        items = sorted(items, key=lambda item: (item.importance, item.updated_at), reverse=True)
        if not items:
            return f"{self.memory_type.value}: 0 memories"
        lines = [f"{self.memory_type.value}: {len(items)} memories"]
        lines.extend(f"- {item.content}" for item in items[:top_k])
        return "\n".join(lines)

    def stats(self) -> Dict[str, Any]:
        self.cleanup()
        items = self.store.list(memory_type=self.memory_type)
        return {
            "type": self.memory_type.value,
            "count": len(items),
            "avg_importance": (
                sum(item.importance for item in items) / len(items) if items else 0.0
            ),
        }

    def forget(self, strategy: str = "importance", **kwargs: Any) -> int:
        items = self.store.list(memory_type=self.memory_type, session_id=kwargs.get("session_id"))
        removed = 0
        if strategy == "importance":
            threshold = float(kwargs.get("threshold", 0.2))
            targets = [item for item in items if item.importance < threshold]
        elif strategy == "time":
            older_than = float(kwargs.get("older_than", time.time()))
            targets = [item for item in items if item.created_at < older_than]
        elif strategy == "capacity":
            max_items = int(kwargs.get("max_items", self.config.max_items))
            targets = sorted(items, key=lambda item: (item.importance, item.updated_at))
            targets = targets[: max(0, len(items) - max_items)]
        else:
            raise ValueError(f"未知遗忘策略: {strategy}")
        for item in targets:
            if self.store.remove(item.id):
                removed += 1
        return removed

    def cleanup(self) -> int:
        removed = 0
        for item in self.store.list(memory_type=self.memory_type):
            if item.expired and self.store.remove(item.id):
                removed += 1
        return removed

    def _score(self, query: str, item: MemoryItem) -> float:
        relevance = self.embedding.score(query, item.content) if query else 1.0
        age = max(0.0, time.time() - item.updated_at)
        recency = 1.0 / (1.0 + age / max(1.0, self.config.time_decay_seconds))
        return (relevance * 0.7 + recency * 0.1 + item.importance * 0.2) * self._type_weight(item)

    def _type_weight(self, item: MemoryItem) -> float:
        return 1.0

    def _metadata_matches(self, item: MemoryItem, metadata_filter: Dict[str, Any]) -> bool:
        for key, value in metadata_filter.items():
            if item.metadata.get(key) != value:
                return False
        return True

    def _embed(self, text: str) -> List[float]:
        if hasattr(self.embedding, "embed"):
            return self.embedding.embed(text)  # type: ignore[attr-defined]
        return [self.embedding.score(text, f"slot-{index}") for index in range(self.config.embedding_dim)]

    def _sync_external(self, item: MemoryItem) -> None:
        if self.vector_store is not None:
            self.vector_store.upsert(item, self._embed(item.content))
        if self.graph_store is not None:
            self.graph_store.upsert_memory(item)


class WorkingMemory(_MemoryBase):
    """Short-lived working memory with TTL cleanup."""

    memory_type = MemoryType.WORKING

    def add(self, content: str, **kwargs: Any) -> MemoryItem:
        kwargs.setdefault("ttl_seconds", self.config.working_ttl_seconds)
        return super().add(content, **kwargs)


class EpisodicMemory(_MemoryBase):
    """Event-oriented long-term memory."""

    memory_type = MemoryType.EPISODIC

    def add(self, content: str, **kwargs: Any) -> MemoryItem:
        item = super().add(content, **kwargs)
        if self.vector_store is not None:
            self.vector_store.upsert(item, self._embed(item.content))
        return item

    def search(self, query: str, **kwargs: Any) -> List[MemorySearchResult]:
        if self.vector_store is None:
            return super().search(query, **kwargs)
        session_id = kwargs.get("session_id")
        top_k = int(kwargs.get("top_k", self.config.default_top_k))
        vector_results = self.vector_store.search(
            self._embed(query),
            top_k=top_k,
            session_id=session_id,
        )
        results: List[MemorySearchResult] = []
        for result in vector_results:
            payload = result.get("payload") or {}
            item = self.store.get(payload.get("id", "")) or qdrant_payload_to_item(payload)
            if item.type != self.memory_type:
                continue
            vector_similarity = float(result.get("score", 0.0))
            age = max(0.0, time.time() - item.updated_at)
            recency = 1.0 / (1.0 + age / max(1.0, self.config.time_decay_seconds))
            score = (vector_similarity * 0.8 + recency * 0.2) * (0.8 + item.importance * 0.4)
            results.append(MemorySearchResult(item=item, score=score, reason="qdrant+episodic"))
        results.sort(key=lambda row: row.score, reverse=True)
        return results[:top_k]

    def _score(self, query: str, item: MemoryItem) -> float:
        vector_similarity = self.embedding.score(query, item.content) if query else 1.0
        age = max(0.0, time.time() - item.updated_at)
        recency = 1.0 / (1.0 + age / max(1.0, self.config.time_decay_seconds))
        return (vector_similarity * 0.8 + recency * 0.2) * (0.8 + item.importance * 0.4)


class SemanticMemory(_MemoryBase):
    """Concept and rule memory."""

    memory_type = MemoryType.SEMANTIC

    def add(self, content: str, **kwargs: Any) -> MemoryItem:
        item = super().add(content, **kwargs)
        if self.vector_store is not None:
            self.vector_store.upsert(item, self._embed(item.content))
        if self.graph_store is not None:
            self.graph_store.upsert_memory(item)
        return item

    def search(self, query: str, **kwargs: Any) -> List[MemorySearchResult]:
        if self.vector_store is None and self.graph_store is None:
            return super().search(query, **kwargs)
        session_id = kwargs.get("session_id")
        top_k = int(kwargs.get("top_k", self.config.default_top_k))
        by_id: Dict[str, MemorySearchResult] = {}

        if self.vector_store is not None:
            for result in self.vector_store.search(self._embed(query), top_k=top_k, session_id=session_id):
                payload = result.get("payload") or {}
                item = self.store.get(payload.get("id", "")) or qdrant_payload_to_item(payload)
                if item.type != self.memory_type:
                    continue
                vector_similarity = float(result.get("score", 0.0))
                score = (vector_similarity * 0.7) * (0.8 + item.importance * 0.4)
                by_id[item.id] = MemorySearchResult(item=item, score=score, reason="qdrant")

        if self.graph_store is not None:
            for row in self.graph_store.search_related(query, limit=top_k, session_id=session_id):
                item = self.store.get(row.get("id", ""))
                if item is None:
                    item = MemoryItem(
                        id=row.get("id", ""),
                        type=MemoryType(row.get("type", self.memory_type.value)),
                        content=row.get("content", ""),
                        session_id=row.get("session_id", "default"),
                        importance=row.get("importance", 0.5),
                        created_at=row.get("created_at", 0.0),
                        updated_at=row.get("updated_at", 0.0),
                        metadata={"concepts": row.get("concepts") or []},
                    )
                graph_score = 0.3 * (0.8 + item.importance * 0.4)
                if item.id in by_id:
                    by_id[item.id].score += graph_score
                    by_id[item.id].reason += "+neo4j"
                else:
                    by_id[item.id] = MemorySearchResult(item=item, score=graph_score, reason="neo4j")

        results = list(by_id.values())
        results.sort(key=lambda row: row.score, reverse=True)
        return results[:top_k]

    def _score(self, query: str, item: MemoryItem) -> float:
        vector_similarity = self.embedding.score(query, item.content) if query else 1.0
        graph_similarity = 1.0 if item.metadata.get("concept") and item.metadata.get("concept") in query else 0.0
        return (vector_similarity * 0.7 + graph_similarity * 0.3) * (0.8 + item.importance * 0.4)


class PerceptualMemory(_MemoryBase):
    """Multimodal metadata memory."""

    memory_type = MemoryType.PERCEPTUAL

    def add(self, content: str, **kwargs: Any) -> MemoryItem:
        metadata = dict(kwargs.get("metadata") or {})
        file_path = kwargs.get("file_path") or metadata.get("file_path") or content
        if file_path:
            metadata.setdefault("file_path", file_path)
            metadata.setdefault("modality", self._infer_modality(str(file_path)))
        kwargs["metadata"] = metadata
        return super().add(content, **kwargs)

    def _infer_modality(self, file_path: str) -> str:
        ext = os.path.splitext(file_path.lower())[1]
        if ext in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}:
            return "image"
        if ext in {".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg"}:
            return "audio"
        if ext in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
            return "video"
        return "text"
