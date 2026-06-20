"""
manager.py — Unified memory manager and AgentMemory compatibility layer.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from hello_agents.memory.base import BaseEmbedding, BaseMemoryStore
from hello_agents.memory.embeddings import HashEmbedding, TFIDFEmbedding
from hello_agents.memory.graph_stores import Neo4jGraphStore
from hello_agents.memory.schema import MemoryConfig, MemoryItem, MemoryRecord, MemorySearchResult, MemoryType
from hello_agents.memory.stores import InMemoryStore
from hello_agents.memory.types import EpisodicMemory, PerceptualMemory, SemanticMemory, WorkingMemory
from hello_agents.memory.vector_stores import QdrantVectorStore
from hello_agents.message import Message


class MemoryManager:
    """Coordinates all memory types."""

    def __init__(
        self,
        config: Optional[MemoryConfig] = None,
        store: Optional[BaseMemoryStore] = None,
        embedding: Optional[BaseEmbedding] = None,
    ) -> None:
        self.config = config or MemoryConfig()
        self.store = store or InMemoryStore()
        self.embedding = embedding or (HashEmbedding(self.config.embedding_dim) if self.config.enable_qdrant else TFIDFEmbedding())
        self.episodic_vector_store = self._build_qdrant_store(self.config.qdrant_collection_episodic)
        self.semantic_vector_store = self._build_qdrant_store(self.config.qdrant_collection_semantic)
        self.graph_store = self._build_neo4j_store()
        self.memories = {
            MemoryType.WORKING: WorkingMemory(self.store, self.embedding, self.config),
            MemoryType.EPISODIC: EpisodicMemory(
                self.store,
                self.embedding,
                self.config,
                vector_store=self.episodic_vector_store,
            ),
            MemoryType.SEMANTIC: SemanticMemory(
                self.store,
                self.embedding,
                self.config,
                vector_store=self.semantic_vector_store,
                graph_store=self.graph_store,
            ),
            MemoryType.PERCEPTUAL: PerceptualMemory(self.store, self.embedding, self.config),
        }

    def add(
        self,
        content: str,
        memory_type: MemoryType = MemoryType.WORKING,
        **kwargs: Any,
    ) -> MemoryItem:
        memory_type = self._coerce_type(memory_type)
        return self.memories[memory_type].add(content, **kwargs)

    def search(
        self,
        query: str,
        memory_type: Optional[MemoryType] = None,
        session_id: Optional[str] = None,
        top_k: Optional[int] = None,
        metadata_filter: Optional[Dict[str, Any]] = None,
    ) -> List[MemorySearchResult]:
        top_k = top_k or self.config.default_top_k
        targets = [self._coerce_type(memory_type)] if memory_type else list(self.memories)
        results: List[MemorySearchResult] = []
        for target in targets:
            results.extend(
                self.memories[target].search(
                    query,
                    session_id=session_id,
                    top_k=top_k,
                    metadata_filter=metadata_filter or {},
                )
            )
        results.sort(key=lambda result: result.score, reverse=True)
        return results[:top_k]

    def summary(
        self,
        memory_type: Optional[MemoryType] = None,
        session_id: Optional[str] = None,
        top_k: Optional[int] = None,
    ) -> str:
        targets = [self._coerce_type(memory_type)] if memory_type else list(self.memories)
        return "\n".join(
            self.memories[target].summary(session_id=session_id, top_k=top_k or self.config.default_top_k)
            for target in targets
        )

    def stats(self) -> Dict[str, Any]:
        by_type = {memory_type.value: memory.stats() for memory_type, memory in self.memories.items()}
        return {
            "total": sum(item["count"] for item in by_type.values()),
            "by_type": by_type,
        }

    def update(self, memory_id: str, **updates: Any) -> Optional[MemoryItem]:
        item = self.store.get(memory_id)
        if item is None:
            return None
        return self.memories[item.type].update(memory_id, **updates)

    def remove(self, memory_id: str) -> bool:
        item = self.store.get(memory_id)
        if item is None:
            return False
        return self.memories[item.type].remove(memory_id)

    def forget(
        self,
        strategy: str = "importance",
        memory_type: Optional[MemoryType] = None,
        **kwargs: Any,
    ) -> int:
        targets = [self._coerce_type(memory_type)] if memory_type else list(self.memories)
        return sum(self.memories[target].forget(strategy=strategy, **kwargs) for target in targets)

    def consolidate(self, threshold: Optional[float] = None, session_id: Optional[str] = None) -> int:
        threshold = self.config.consolidation_threshold if threshold is None else threshold
        working_items = self.store.list(memory_type=MemoryType.WORKING, session_id=session_id)
        moved = 0
        for item in list(working_items):
            if item.importance <= threshold:
                continue
            metadata = dict(item.metadata)
            metadata["source_memory_id"] = item.id
            self.add(
                item.content,
                memory_type=MemoryType.EPISODIC,
                session_id=item.session_id,
                importance=item.importance,
                metadata=metadata,
            )
            self.remove(item.id)
            moved += 1
        return moved

    def _coerce_type(self, memory_type: MemoryType) -> MemoryType:
        if isinstance(memory_type, MemoryType):
            return memory_type
        return MemoryType(memory_type)

    def _build_qdrant_store(self, collection: str) -> Optional[QdrantVectorStore]:
        if not self.config.enable_qdrant:
            return None
        return QdrantVectorStore(
            url=self.config.qdrant_url,
            api_key=self.config.qdrant_api_key,
            collection=collection,
            vector_size=self.config.embedding_dim,
        )

    def _build_neo4j_store(self) -> Optional[Neo4jGraphStore]:
        if not self.config.enable_neo4j:
            return None
        return Neo4jGraphStore(
            uri=self.config.neo4j_uri,
            username=self.config.neo4j_username,
            password=self.config.neo4j_password,
            database=self.config.neo4j_database,
        )


class AgentMemory:
    """
    Backward-compatible agent memory.

    It preserves messages/records while exposing a MemoryManager for richer
    memory workflows.
    """

    def __init__(self, manager: Optional[MemoryManager] = None) -> None:
        self.messages: List[Message] = []
        self.records: List[MemoryRecord] = []
        self.manager = manager or MemoryManager()

    def add_message(self, role: str, content: str, **kwargs: Any) -> None:
        self.messages.append(Message(role=role, content=content, **kwargs))

    def add_record(self, type_: str, content: str, **kwargs: Any) -> None:
        self.records.append(MemoryRecord(type=type_, content=content, metadata=kwargs))

    def get_recent_messages(self, n: int = 10) -> List[Message]:
        return self.messages[-n:]

    def get_trajectory(self, sep: str = "\n---\n") -> str:
        parts = [f"[{record.type}] {record.content}" for record in self.records]
        return sep.join(parts)

    def clear(self) -> None:
        self.messages.clear()
        self.records.clear()
