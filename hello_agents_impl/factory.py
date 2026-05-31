"""
factory.py — Agent 工厂函数
============================

提供 create_agent() 快捷创建函数，使用表驱动方式支持 6 种 Agent 模式。
新增 Agent 模式只需在 _AGENT_PATTERNS 表中添加一行，无需修改 create_agent() 逻辑。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type

from hello_agents.core import (
    AgentConfig,
    BaseAgent,
    BaseTool,
    HelloAgentsLLM,
    ToolRegistry,
)
from hello_agents_impl.react_agent import ReActAgent
from hello_agents_impl.plan_solve_agent import PlanAndSolveAgent
from hello_agents_impl.reflection_agent import ReflectionAgent
from hello_agents_impl.orchestrator_agent import OrchestratorAgent
from hello_agents_impl.simple_agent import SimpleAgent
from hello_agents_impl.function_call_agent import FunctionCallAgent


# ── Agent 模式注册表 ──────────────────────────────────────────────────────

@dataclass
class _AgentPattern:
    """Agent 模式注册项：类 + 额外构造参数的默认值。"""
    cls: Type[BaseAgent]
    param_defaults: Dict[str, Any] = field(default_factory=dict)


_AGENT_PATTERNS: Dict[str, _AgentPattern] = {
    "function_call": _AgentPattern(
        cls=FunctionCallAgent,
        param_defaults={"max_turns": 5, "system_prompt": ""},
    ),
    "simple": _AgentPattern(
        cls=SimpleAgent,
        param_defaults={"max_turns": 5, "system_prompt": ""},
    ),
    "react": _AgentPattern(
        cls=ReActAgent,
    ),
    "plan_solve": _AgentPattern(
        cls=PlanAndSolveAgent,
    ),
    "reflection": _AgentPattern(
        cls=ReflectionAgent,
        param_defaults={"max_iterations": 3},
    ),
    "orchestrator": _AgentPattern(
        cls=OrchestratorAgent,
    ),
}


# ── 工厂函数 ──────────────────────────────────────────────────────────────

def create_agent(
    pattern: str,
    tools: Optional[List[BaseTool]] = None,
    sub_agents: Optional[Dict[str, BaseAgent]] = None,
    **kwargs: Any,
) -> BaseAgent:
    """
    快捷创建智能体。

    参数:
        pattern: function_call / simple / react / plan_solve / reflection / orchestrator
        tools:   BaseTool 列表（用于 function_call / react / simple）
        sub_agents: 子智能体字典（用于 orchestrator）
        kwargs:  传递给 AgentConfig/HelloAgentsLLM 的额外参数
    """
    config = AgentConfig(**{k: v for k, v in kwargs.items() if k in AgentConfig.__dataclass_fields__})
    llm = HelloAgentsLLM(**{k: v for k, v in kwargs.items() if k in ("model", "api_key", "base_url")})

    entry = _AGENT_PATTERNS.get(pattern)
    if entry is None:
        raise ValueError(
            f"未知 pattern: {pattern}，可选: {' / '.join(_AGENT_PATTERNS.keys())}"
        )

    # 构建额外参数：表默认值 + 用户 kwargs 覆盖
    extra: Dict[str, Any] = dict(entry.param_defaults)
    for key in entry.param_defaults:
        if key in kwargs:
            extra[key] = kwargs[key]

    # orchestrator 的 sub_agents 来自显式参数（不在 kwargs 中）
    if pattern == "orchestrator" and sub_agents is not None:
        extra["sub_agents"] = sub_agents

    agent: BaseAgent = entry.cls(llm=llm, config=config, **extra)

    if tools:
        registry = getattr(agent, "tools", ToolRegistry())
        for t in tools:
            registry.register(t)
        agent.tools = registry

    return agent
