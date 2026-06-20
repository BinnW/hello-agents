"""
test_memory.py — RFC-019 memory system tests.

运行方式:
    cd hello-agents && PYTHONPATH=. python3 tests/test_memory.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hello_agents.core import AgentMemory, MemoryRecord
from hello_agents.memory import (
    EpisodicMemory,
    InMemoryStore,
    MemoryConfig,
    MemoryItem,
    MemoryManager,
    MemoryType,
    PerceptualMemory,
    SQLiteMemoryStore,
    SemanticMemory,
    TFIDFEmbedding,
    WorkingMemory,
)
from hello_agents.tools.memory import MemoryTool


def test_memory_type_enum():
    values = {item.value for item in MemoryType}
    assert values == {"working", "episodic", "semantic", "perceptual"}
    print("✅ M001 MemoryType 枚举完整")


def test_memory_item_defaults():
    item = MemoryItem(type=MemoryType.WORKING, content="hello")
    assert item.id
    assert item.created_at > 0
    assert item.updated_at == item.created_at
    assert item.importance == 0.5
    print("✅ M002 MemoryItem 默认字段正常")


def test_agent_memory_backward_compat():
    memory = AgentMemory()
    memory.add_message("user", "hello")
    memory.add_record("task", "do it")
    memory.add_record("result", "done")
    assert len(memory.messages) == 1
    assert len(memory.records) == 2
    assert "do it" in memory.get_trajectory()
    assert memory.get_recent_messages(1)[0].content == "hello"
    memory.clear()
    assert memory.messages == []
    assert memory.records == []
    print("✅ M003 AgentMemory 向后兼容")


def test_tfidf_embedding_ranking():
    embedding = TFIDFEmbedding()
    related = embedding.score("python memory", "python agent memory system")
    unrelated = embedding.score("python memory", "weather forecast tomorrow")
    assert related > unrelated
    print("✅ M004 TFIDFEmbedding 相关性排序")


def test_in_memory_store_crud():
    store = InMemoryStore()
    item = store.add(MemoryItem(type=MemoryType.WORKING, content="draft"))
    assert store.get(item.id).content == "draft"
    assert len(store.list(memory_type=MemoryType.WORKING)) == 1
    store.update(item.id, content="final", metadata={"k": "v"})
    assert store.get(item.id).content == "final"
    assert store.get(item.id).metadata["k"] == "v"
    assert store.remove(item.id) is True
    assert store.get(item.id) is None
    print("✅ M005 InMemoryStore CRUD")


def test_sqlite_memory_store_persistence():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "memory.db")
        store = SQLiteMemoryStore(db_path)
        item = store.add(MemoryItem(type=MemoryType.SEMANTIC, content="python is a language"))

        restored = SQLiteMemoryStore(db_path)
        loaded = restored.get(item.id)
        assert loaded is not None
        assert loaded.content == "python is a language"
        assert loaded.type == MemoryType.SEMANTIC
    print("✅ M006 SQLiteMemoryStore 持久化")


def test_working_memory_ttl_cleanup():
    memory = WorkingMemory(config=MemoryConfig(working_ttl_seconds=-1))
    item = memory.add("short lived")
    assert memory.store.get(item.id) is not None
    memory.cleanup()
    assert memory.store.get(item.id) is None
    print("✅ M007 WorkingMemory TTL 清理")


def test_four_memory_types_add_search():
    memories = [
        WorkingMemory(),
        EpisodicMemory(),
        SemanticMemory(),
        PerceptualMemory(),
    ]
    for memory in memories:
        item = memory.add("python memory content", importance=0.9)
        results = memory.search("python", top_k=3)
        assert results
        assert results[0].item.id == item.id
    print("✅ M008 四类记忆 add/search")


def test_memory_manager_cross_type_search_order():
    manager = MemoryManager()
    manager.add("python memory exact", memory_type=MemoryType.WORKING, importance=0.9)
    manager.add("weather report", memory_type=MemoryType.EPISODIC, importance=0.1)
    manager.add("python agent", memory_type=MemoryType.SEMANTIC, importance=0.8)
    results = manager.search("python memory", top_k=2)
    assert len(results) == 2
    assert results[0].score >= results[1].score
    assert "python" in results[0].item.content
    print("✅ M009 MemoryManager 跨类型检索排序")


def test_memory_manager_session_id_filter():
    manager = MemoryManager()
    manager.add("alpha secret", session_id="A")
    manager.add("alpha secret", session_id="B")
    results = manager.search("alpha", session_id="A", top_k=10)
    assert results
    assert {result.item.session_id for result in results} == {"A"}
    print("✅ M010 MemoryManager session_id 隔离")


def test_memory_manager_update_remove():
    manager = MemoryManager()
    item = manager.add("old content")
    updated = manager.update(item.id, content="new content", metadata={"version": 2})
    assert updated is not None
    assert updated.content == "new content"
    assert updated.metadata["version"] == 2
    assert manager.remove(item.id) is True
    assert manager.remove(item.id) is False
    print("✅ M011 MemoryManager update/remove")


def test_memory_manager_forget_by_importance():
    manager = MemoryManager()
    low = manager.add("low", importance=0.1)
    high = manager.add("high", importance=0.9)
    removed = manager.forget(strategy="importance", threshold=0.2)
    assert removed == 1
    assert manager.store.get(low.id) is None
    assert manager.store.get(high.id) is not None
    print("✅ M012 MemoryManager forget by importance")


def test_memory_manager_forget_by_time():
    manager = MemoryManager()
    old = manager.add("old")
    manager.store.update(old.id, created_at=time.time() - 1000)
    new = manager.add("new")
    removed = manager.forget(strategy="time", older_than=time.time() - 10)
    assert removed == 1
    assert manager.store.get(old.id) is None
    assert manager.store.get(new.id) is not None
    print("✅ M013 MemoryManager forget by time")


def test_memory_manager_forget_by_capacity():
    manager = MemoryManager()
    manager.add("one", importance=0.1)
    manager.add("two", importance=0.2)
    manager.add("three", importance=0.9)
    removed = manager.forget(strategy="capacity", max_items=2)
    assert removed == 1
    assert manager.stats()["total"] == 2
    print("✅ M014 MemoryManager forget by capacity")


def test_memory_manager_consolidate():
    manager = MemoryManager()
    keep = manager.add("important working memory", importance=0.9)
    ignore = manager.add("minor working memory", importance=0.2)
    moved = manager.consolidate(threshold=0.7)
    assert moved == 1
    assert manager.store.get(keep.id) is None
    assert manager.store.get(ignore.id) is not None
    episodic = manager.search("important", memory_type=MemoryType.EPISODIC)
    assert episodic and episodic[0].item.content == "important working memory"
    print("✅ M015 MemoryManager consolidate")


def test_memory_manager_summary_stats():
    manager = MemoryManager()
    manager.add("working note", memory_type=MemoryType.WORKING)
    manager.add("semantic rule", memory_type=MemoryType.SEMANTIC)
    summary = manager.summary()
    stats = manager.stats()
    assert "working note" in summary
    assert "semantic rule" in summary
    assert stats["total"] == 2
    assert stats["by_type"]["working"]["count"] == 1
    print("✅ M016 MemoryManager summary/stats")


def test_perceptual_memory_file_suffix_modality():
    memory = PerceptualMemory()
    image = memory.add("image memory", file_path="image.png")
    audio = memory.add("audio memory", file_path="audio.wav")
    text = memory.add("text memory", file_path="note.txt")
    assert image.metadata["modality"] == "image"
    assert audio.metadata["modality"] == "audio"
    assert text.metadata["modality"] == "text"
    print("✅ M017 PerceptualMemory 文件后缀识别")


def test_memory_tool_schema():
    schema = MemoryTool().to_openai_tool()
    props = schema["function"]["parameters"]["properties"]
    for key in ["action", "content", "query", "memory_type", "session_id", "memory_id"]:
        assert key in props
    assert schema["function"]["parameters"]["required"] == ["action"]
    print("✅ M018 MemoryTool schema")


def test_memory_tool_multi_action():
    tool = MemoryTool()
    added = tool.execute(action="add", content="python memory", memory_type="working", importance=0.9)
    assert "已添加记忆" in added
    searched = tool.execute(action="search", query="python")
    assert "python memory" in searched
    stats = tool.execute(action="stats")
    assert '"total": 1' in stats
    consolidated = tool.execute(action="consolidate", threshold=0.7)
    assert "已整合 1 条" in consolidated
    print("✅ M019 MemoryTool 多 action 调用")


def test_core_compat_exports():
    record = MemoryRecord(type="task", content="hello")
    memory = AgentMemory()
    memory.add_record(record.type, record.content)
    assert memory.records[0].content == "hello"
    print("✅ M020 core.py 兼容导出")


def main():
    print("=" * 60)
    print("HelloAgents RFC-019 记忆系统自测")
    print("=" * 60)
    test_memory_type_enum()
    test_memory_item_defaults()
    test_agent_memory_backward_compat()
    test_tfidf_embedding_ranking()
    test_in_memory_store_crud()
    test_sqlite_memory_store_persistence()
    test_working_memory_ttl_cleanup()
    test_four_memory_types_add_search()
    test_memory_manager_cross_type_search_order()
    test_memory_manager_session_id_filter()
    test_memory_manager_update_remove()
    test_memory_manager_forget_by_importance()
    test_memory_manager_forget_by_time()
    test_memory_manager_forget_by_capacity()
    test_memory_manager_consolidate()
    test_memory_manager_summary_stats()
    test_perceptual_memory_file_suffix_modality()
    test_memory_tool_schema()
    test_memory_tool_multi_action()
    test_core_compat_exports()
    print("\n所有 RFC-019 记忆系统自测通过 ✅")


if __name__ == "__main__":
    main()
