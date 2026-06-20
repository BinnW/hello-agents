"""
test_memory_backends.py — RFC-020 Qdrant and Neo4j integration tests.

运行方式:
    cd hello-agents && PYTHONPATH=. python3 tests/test_memory_backends.py

要求本地 Docker 服务可用:
    Qdrant: http://localhost:6333
    Neo4j:  http://localhost:7474 / bolt://localhost:7687
"""

from __future__ import annotations

import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hello_agents.memory import (
    HashEmbedding,
    MemoryConfig,
    MemoryItem,
    MemoryManager,
    MemoryType,
    Neo4jGraphStore,
    QdrantVectorStore,
)
from hello_agents.tools.memory import MemoryTool


def _id(prefix: str) -> str:
    return str(uuid.uuid4())


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def test_hash_embedding_deterministic_vector():
    embedding = HashEmbedding(dim=64)
    first = embedding.embed("hello memory")
    second = embedding.embed("hello memory")
    assert first == second
    assert len(first) == 64
    assert all(isinstance(value, float) for value in first)
    print("✅ B001 HashEmbedding deterministic vector")


def test_memory_config_external_backend_defaults():
    config = MemoryConfig(enable_qdrant=True, enable_neo4j=True)
    assert config.qdrant_url == "http://localhost:6333"
    assert config.qdrant_collection_episodic == "ha_epi"
    assert config.qdrant_collection_semantic == "ha_sem"
    assert config.neo4j_uri == "bolt://localhost:7687"
    assert config.neo4j_username == "neo4j"
    assert config.neo4j_password == "password123"
    assert config.neo4j_database == "neo4j"
    print("✅ B002 MemoryConfig 外部后端配置")


def test_qdrant_health_check():
    store = QdrantVectorStore(url="http://localhost:6333", collection="ha_epi", vector_size=64)
    _require(store.health_check(), "Qdrant 不可用，请确认 Docker 服务已启动: http://localhost:6333")
    print("✅ B003 Qdrant health_check")


def test_qdrant_collection_init():
    store = QdrantVectorStore(url="http://localhost:6333", collection="ha_epi", vector_size=64)
    store.ensure_collection("ha_epi", 64)
    store.ensure_collection("ha_sem", 64)
    assert store.collection_exists("ha_epi")
    assert store.collection_exists("ha_sem")
    print("✅ B004 Qdrant collection 初始化")


def test_qdrant_upsert_search_delete():
    embedding = HashEmbedding(dim=64)
    store = QdrantVectorStore(url="http://localhost:6333", collection="ha_epi", vector_size=64)
    session_id = _id("session")
    item = MemoryItem(
        id=_id("qdrant"),
        type=MemoryType.EPISODIC,
        content="python memory vector search",
        session_id=session_id,
        importance=0.9,
    )
    store.upsert(item, embedding.embed(item.content))
    results = store.search(embedding.embed("python memory"), top_k=5, session_id=session_id)
    assert any(result.get("id") == item.id for result in results)
    assert store.delete(item.id) is True
    results_after_delete = store.search(embedding.embed("python memory"), top_k=5, session_id=session_id)
    assert not any(result.get("id") == item.id for result in results_after_delete)
    print("✅ B005 Qdrant upsert/search/delete")


def test_neo4j_health_check():
    store = Neo4jGraphStore(uri="bolt://localhost:7687", username="neo4j", password="password123", database="neo4j")
    _require(store.health_check(), "Neo4j 不可用，请确认 Docker 服务已启动: http://localhost:7474")
    print("✅ B006 Neo4j health_check")


def test_neo4j_constraints_init():
    store = Neo4jGraphStore(uri="bolt://localhost:7687", username="neo4j", password="password123", database="neo4j")
    store.ensure_schema()
    store.ensure_schema()
    print("✅ B007 Neo4j constraints 初始化")


def test_neo4j_upsert_memory_graph():
    store = Neo4jGraphStore(uri="bolt://localhost:7687", username="neo4j", password="password123", database="neo4j")
    session_id = _id("session")
    item = MemoryItem(
        id=_id("neo4j"),
        type=MemoryType.SEMANTIC,
        content="python memory graph",
        session_id=session_id,
        importance=0.8,
    )
    store.upsert_memory(item, concepts=["python", "memory"])
    rows = store.search_related("python", limit=5, session_id=session_id)
    assert any(row["id"] == item.id for row in rows)
    store.delete_memory(item.id)
    print("✅ B008 Neo4j upsert memory graph")


def test_neo4j_search_concepts():
    store = Neo4jGraphStore(uri="bolt://localhost:7687", username="neo4j", password="password123", database="neo4j")
    session_id = _id("session")
    item = MemoryItem(
        id=_id("concept"),
        type=MemoryType.SEMANTIC,
        content="semantic retrieval concept",
        session_id=session_id,
        importance=0.8,
    )
    store.upsert_memory(item, concepts=["retrieval"])
    rows = store.search_related("retrieval", limit=5, session_id=session_id)
    assert any(row["id"] == item.id for row in rows)
    store.delete_memory(item.id)
    print("✅ B009 Neo4j search concepts")


def test_neo4j_delete_memory_graph():
    store = Neo4jGraphStore(uri="bolt://localhost:7687", username="neo4j", password="password123", database="neo4j")
    session_id = _id("session")
    item = MemoryItem(
        id=_id("delete"),
        type=MemoryType.SEMANTIC,
        content="delete graph memory",
        session_id=session_id,
        importance=0.8,
    )
    store.upsert_memory(item, concepts=["delete"])
    assert store.delete_memory(item.id) is True
    rows = store.search_related("delete", limit=5, session_id=session_id)
    assert not any(row["id"] == item.id for row in rows)
    print("✅ B010 Neo4j delete memory graph")


def test_episodic_memory_qdrant_integration():
    config = MemoryConfig(enable_qdrant=True, embedding_dim=64)
    manager = MemoryManager(config=config)
    session_id = _id("session")
    item = manager.add(
        "episodic python vector recall",
        memory_type=MemoryType.EPISODIC,
        session_id=session_id,
        importance=0.9,
    )
    results = manager.search("python vector", memory_type=MemoryType.EPISODIC, session_id=session_id)
    assert results and results[0].item.id == item.id
    assert "qdrant" in results[0].reason
    manager.remove(item.id)
    print("✅ B011 EpisodicMemory Qdrant 集成")


def test_semantic_memory_qdrant_neo4j_integration():
    config = MemoryConfig(enable_qdrant=True, enable_neo4j=True, embedding_dim=64)
    manager = MemoryManager(config=config)
    session_id = _id("session")
    item = manager.add(
        "semantic python graph vector memory",
        memory_type=MemoryType.SEMANTIC,
        session_id=session_id,
        importance=0.9,
        metadata={"concepts": ["python", "graph"]},
    )
    results = manager.search("python", memory_type=MemoryType.SEMANTIC, session_id=session_id)
    assert results and results[0].item.id == item.id
    assert "qdrant" in results[0].reason or "neo4j" in results[0].reason
    manager.remove(item.id)
    print("✅ B012 SemanticMemory Qdrant + Neo4j 集成")


def test_memory_manager_external_backends_enabled():
    manager = MemoryManager(MemoryConfig(enable_qdrant=True, enable_neo4j=True))
    assert manager.memories[MemoryType.EPISODIC].vector_store is not None
    assert manager.memories[MemoryType.SEMANTIC].vector_store is not None
    assert manager.memories[MemoryType.SEMANTIC].graph_store is not None
    print("✅ B013 MemoryManager 外部后端启用")


def test_memory_manager_fallback_regression():
    manager = MemoryManager()
    item = manager.add("local fallback memory", memory_type=MemoryType.SEMANTIC)
    results = manager.search("fallback", memory_type=MemoryType.SEMANTIC)
    assert results and results[0].item.id == item.id
    print("✅ B014 MemoryManager fallback 回归")


def test_memory_tool_external_backend_transparent():
    manager = MemoryManager(MemoryConfig(enable_qdrant=True, enable_neo4j=True))
    tool = MemoryTool(manager=manager)
    session_id = _id("session")
    added = tool.execute(
        action="add",
        content="tool transparent python memory",
        memory_type="semantic",
        session_id=session_id,
        importance=0.9,
        metadata={"concepts": ["python", "tool"]},
    )
    assert "已添加记忆" in added
    searched = tool.execute(action="search", query="python", memory_type="semantic", session_id=session_id)
    assert "tool transparent python memory" in searched
    print("✅ B015 MemoryTool 外部后端透明使用")


def test_backend_unavailable_error_clear():
    qdrant = QdrantVectorStore(url="http://localhost:1", collection="ha_epi")
    assert qdrant.health_check() is False
    neo4j = Neo4jGraphStore(uri="bolt://localhost:1", username="neo4j", password="bad")
    assert neo4j.health_check() is False
    print("✅ B016 服务不可用时错误清晰")


def main():
    print("=" * 60)
    print("HelloAgents RFC-020 Qdrant / Neo4j 后端自测")
    print("=" * 60)
    test_hash_embedding_deterministic_vector()
    test_memory_config_external_backend_defaults()
    test_qdrant_health_check()
    test_qdrant_collection_init()
    test_qdrant_upsert_search_delete()
    test_neo4j_health_check()
    test_neo4j_constraints_init()
    test_neo4j_upsert_memory_graph()
    test_neo4j_search_concepts()
    test_neo4j_delete_memory_graph()
    test_episodic_memory_qdrant_integration()
    test_semantic_memory_qdrant_neo4j_integration()
    test_memory_manager_external_backends_enabled()
    test_memory_manager_fallback_regression()
    test_memory_tool_external_backend_transparent()
    test_backend_unavailable_error_clear()
    print("\n所有 RFC-020 后端自测通过 ✅")


if __name__ == "__main__":
    main()
