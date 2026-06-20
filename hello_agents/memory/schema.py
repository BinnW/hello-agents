"""
schema.py — HelloAgents memory data structures.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Optional


class MemoryType(str, Enum):
    """Supported memory categories."""

    WORKING = "working"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PERCEPTUAL = "perceptual"


@dataclass
class MemoryItem:
    """A normalized memory item."""

    type: MemoryType
    content: str
    session_id: str = "default"
    importance: float = 0.5
    metadata: Dict[str, Any] = field(default_factory=dict)
    id: str = ""
    created_at: float = 0.0
    updated_at: float = 0.0
    ttl_seconds: Optional[float] = None

    def __post_init__(self) -> None:
        if not isinstance(self.type, MemoryType):
            self.type = MemoryType(self.type)
        if not self.id:
            self.id = str(uuid.uuid4())
        now = time.time()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = self.created_at
        self.importance = max(0.0, min(1.0, float(self.importance)))

    @property
    def expired(self) -> bool:
        if self.ttl_seconds is None:
            return False
        return time.time() > self.created_at + self.ttl_seconds

    def touch(self) -> None:
        self.updated_at = time.time()


@dataclass
class MemorySearchResult:
    """A scored memory search result."""

    item: MemoryItem
    score: float
    reason: str = ""


@dataclass
class MemoryConfig:
    """Memory system configuration."""

    working_ttl_seconds: float = 3600.0
    max_items: int = 1000
    consolidation_threshold: float = 0.7
    time_decay_seconds: float = 86400.0
    default_top_k: int = 5
    embedding_dim: int = 64
    enable_qdrant: bool = False
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection_episodic: str = "ha_epi"
    qdrant_collection_semantic: str = "ha_sem"
    qdrant_collection_perceptual: str = "ha_per"
    enable_neo4j: bool = False
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = "password123"
    neo4j_database: str = "neo4j"


@dataclass
class MemoryRecord:
    """Agent execution trajectory record."""

    type: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
