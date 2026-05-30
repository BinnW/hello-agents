"""
message.py — HelloAgents 框架消息模块
======================================

统一消息格式定义，屏蔽底层 API 消息格式差异。

Message 角色限制为 system / user / assistant / tool 四种，
预留 timestamp 和 metadata 字段为日志记录和未来扩展使用。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class MessageRole(str, Enum):
    """消息角色枚举，限制为四种合法角色。"""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


_VALID_ROLES = frozenset({r.value for r in MessageRole})


@dataclass
class Message:
    """框架内统一消息格式。

    参数:
        role: 消息角色，限 system / user / assistant / tool
        content: 消息正文
        name: 工具名称（tool 角色时使用）
        tool_call_id: 工具调用 ID（OpenAI 兼容）
        timestamp: 创建时间戳（Unix 秒），预留用于日志记录
        metadata: 附加元数据，预留用于未来功能扩展
    """

    role: str
    content: str
    name: Optional[str] = None
    tool_call_id: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.role not in _VALID_ROLES:
            raise ValueError(
                f"非法的消息角色 '{self.role}'，必须是 {tuple(sorted(_VALID_ROLES))} 之一"
            )

    def to_dict(self) -> Dict[str, Any]:
        """转换为 OpenAI 兼容的字典格式。"""
        d: Dict[str, Any] = {"role": self.role, "content": self.content}
        if self.name:
            d["name"] = self.name
        if self.tool_call_id:
            d["tool_call_id"] = self.tool_call_id
        return d


def messages_to_dicts(msgs: List[Message]) -> List[Dict[str, Any]]:
    """将 Message 列表转为 OpenAI API 所需的 dict 列表。"""
    return [m.to_dict() for m in msgs]
