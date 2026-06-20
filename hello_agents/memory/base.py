"""
base.py — Memory abstractions.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Iterable, List, Optional

from hello_agents.memory.schema import MemoryItem, MemorySearchResult, MemoryType


class BaseEmbedding(ABC):
    """Text relevance interface."""

    @abstractmethod
    def score(self, query: str, text: str) -> float:
        """Return a relevance score in [0, 1]."""

    def rank(self, query: str, texts: Iterable[str]) -> List[float]:
        return [self.score(query, text) for text in texts]


class BaseMemoryStore(ABC):
    """Storage interface for memory items."""

    @abstractmethod
    def add(self, item: MemoryItem) -> MemoryItem:
        """Store a memory item."""

    @abstractmethod
    def get(self, memory_id: str) -> Optional[MemoryItem]:
        """Return an item by id."""

    @abstractmethod
    def list(
        self,
        memory_type: Optional[MemoryType] = None,
        session_id: Optional[str] = None,
    ) -> List[MemoryItem]:
        """List stored memory items."""

    @abstractmethod
    def update(self, memory_id: str, **updates: Any) -> Optional[MemoryItem]:
        """Update an item."""

    @abstractmethod
    def remove(self, memory_id: str) -> bool:
        """Remove an item."""


class BaseMemory(ABC):
    """Base class for one memory type."""

    memory_type: MemoryType

    @abstractmethod
    def add(self, content: str, **kwargs: Any) -> MemoryItem:
        """Add memory content."""

    @abstractmethod
    def search(self, query: str, **kwargs: Any) -> List[MemorySearchResult]:
        """Search memory content."""

    @abstractmethod
    def update(self, memory_id: str, **updates: Any) -> Optional[MemoryItem]:
        """Update memory."""

    @abstractmethod
    def remove(self, memory_id: str) -> bool:
        """Remove memory."""

    @abstractmethod
    def summary(self, **kwargs: Any) -> str:
        """Return a summary."""

    @abstractmethod
    def stats(self) -> Dict[str, Any]:
        """Return statistics."""

    @abstractmethod
    def forget(self, strategy: str = "importance", **kwargs: Any) -> int:
        """Forget memories by strategy."""
