"""
memory.py — MemoryTool for agent-facing memory management.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from hello_agents.core import BaseTool, ToolParameter
from hello_agents.memory import MemoryManager, MemoryType


class MemoryTool(BaseTool):
    """Manage HelloAgents memory through a single multi-action tool."""

    name = "memory"
    description = "管理智能体记忆，支持 add/search/summary/stats/update/remove/forget/consolidate。"
    parameters = [
        ToolParameter("action", "string", "操作名称：add/search/summary/stats/update/remove/forget/consolidate", True),
        ToolParameter("content", "string", "add/update 使用的记忆内容", False),
        ToolParameter("query", "string", "search 使用的查询文本", False),
        ToolParameter("memory_type", "string", "working/episodic/semantic/perceptual", False),
        ToolParameter("session_id", "string", "会话 ID", False, "default"),
        ToolParameter("memory_id", "string", "update/remove 使用的记忆 ID", False),
        ToolParameter("importance", "number", "记忆重要性，范围 0 到 1", False, 0.5),
        ToolParameter("top_k", "integer", "返回结果数量", False, 5),
        ToolParameter("metadata", "object", "记忆元数据", False),
        ToolParameter("strategy", "string", "forget 策略：importance/time/capacity", False, "importance"),
    ]

    def __init__(self, manager: Optional[MemoryManager] = None) -> None:
        super().__init__()
        self.manager = manager or MemoryManager()

    def execute(self, action: str = "", **kwargs: Any) -> str:
        action = (action or "").strip().lower()
        if action == "add":
            return self._add(**kwargs)
        if action == "search":
            return self._search(**kwargs)
        if action == "summary":
            return self.manager.summary(
                memory_type=self._memory_type(kwargs.get("memory_type")),
                session_id=kwargs.get("session_id"),
                top_k=kwargs.get("top_k"),
            )
        if action == "stats":
            return json.dumps(self.manager.stats(), ensure_ascii=False, indent=2)
        if action == "update":
            return self._update(**kwargs)
        if action == "remove":
            memory_id = kwargs.get("memory_id", "")
            return "删除成功" if self.manager.remove(memory_id) else "未找到记忆"
        if action == "forget":
            forget_kwargs = {
                "threshold": kwargs.get("threshold", 0.2),
                "session_id": kwargs.get("session_id"),
            }
            for key in ("older_than", "max_items"):
                if kwargs.get(key) is not None:
                    forget_kwargs[key] = kwargs[key]
            removed = self.manager.forget(
                strategy=kwargs.get("strategy", "importance"),
                memory_type=self._memory_type(kwargs.get("memory_type")),
                **forget_kwargs,
            )
            return f"已遗忘 {removed} 条记忆"
        if action == "consolidate":
            moved = self.manager.consolidate(
                threshold=kwargs.get("threshold"),
                session_id=kwargs.get("session_id"),
            )
            return f"已整合 {moved} 条工作记忆"
        return f"错误: 未知 memory action '{action}'"

    def _add(self, **kwargs: Any) -> str:
        content = kwargs.get("content", "")
        if not content:
            return "错误: content 不能为空"
        item = self.manager.add(
            content,
            memory_type=self._memory_type(kwargs.get("memory_type")) or MemoryType.WORKING,
            session_id=kwargs.get("session_id", "default"),
            importance=kwargs.get("importance", 0.5),
            metadata=kwargs.get("metadata") or {},
            file_path=kwargs.get("file_path"),
        )
        return f"已添加记忆: {item.id} ({item.type.value})"

    def _search(self, **kwargs: Any) -> str:
        query = kwargs.get("query", "")
        results = self.manager.search(
            query,
            memory_type=self._memory_type(kwargs.get("memory_type")),
            session_id=kwargs.get("session_id"),
            top_k=kwargs.get("top_k", 5),
            metadata_filter=kwargs.get("metadata_filter") or {},
        )
        if not results:
            return "未找到相关记忆"
        lines = [f"找到 {len(results)} 条记忆:"]
        for index, result in enumerate(results, start=1):
            item = result.item
            lines.append(f"[{index}] ({item.type.value}, score={result.score:.3f}) {item.content}")
            lines.append(f"    id: {item.id}")
        return "\n".join(lines)

    def _update(self, **kwargs: Any) -> str:
        memory_id = kwargs.get("memory_id", "")
        updates: Dict[str, Any] = {}
        for key in ["content", "importance", "metadata", "session_id"]:
            if key in kwargs and kwargs[key] is not None:
                updates[key] = kwargs[key]
        item = self.manager.update(memory_id, **updates)
        return f"已更新记忆: {item.id}" if item else "未找到记忆"

    def _memory_type(self, value: Any) -> Optional[MemoryType]:
        if value in (None, ""):
            return None
        return value if isinstance(value, MemoryType) else MemoryType(value)
