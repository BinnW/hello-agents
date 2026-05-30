"""
factory.py — Agent 工厂函数
============================

提供 create_agent() 快捷创建函数，支持 5 种 Agent 模式。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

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

    if pattern == "function_call":
        max_turns = kwargs.get("max_turns", 5)
        system_prompt = kwargs.get("system_prompt", "")
        agent: BaseAgent = FunctionCallAgent(llm=llm, config=config, max_turns=max_turns, system_prompt=system_prompt)
    elif pattern == "simple":
        max_turns = kwargs.get("max_turns", 5)
        system_prompt = kwargs.get("system_prompt", "")
        agent = SimpleAgent(llm=llm, config=config, max_turns=max_turns, system_prompt=system_prompt)
    elif pattern == "react":
        agent = ReActAgent(llm=llm, config=config)
    elif pattern == "plan_solve":
        agent = PlanAndSolveAgent(llm=llm, config=config)
    elif pattern == "reflection":
        max_iter = kwargs.get("max_iterations", 3)
        agent = ReflectionAgent(llm=llm, config=config, max_iterations=max_iter)
    elif pattern == "orchestrator":
        agent = OrchestratorAgent(llm=llm, config=config, sub_agents=sub_agents)
    else:
        raise ValueError(f"未知 pattern: {pattern}，可选: function_call / simple / react / plan_solve / reflection / orchestrator")

    if tools:
        registry = getattr(agent, "tools", ToolRegistry())
        for t in tools:
            registry.register(t)
        agent.tools = registry

    return agent
