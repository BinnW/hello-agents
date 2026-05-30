"""
orchestrator_agent.py — OrchestratorAgent 智能体实现
=====================================================

Orchestrator 模式：多智能体编排，将任务拆解为子任务后分派子智能体执行。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterator, List, Optional

from hello_agents.message import Message
from hello_agents.core import (
    AgentEvent,
    BaseAgent,
    FinalResultEvent,
    PlanEvent,
    SubTaskEvent,
)

ORCHESTRATOR_PROMPT = """你是协调者（Orchestrator），负责将任务拆解并分派给子智能体。

任务：{task}

可用子智能体：
{agent_descriptions}

请输出 JSON 格式的调度计划：
```json
[
  {{"agent": "子智能体名称", "sub_task": "子任务描述"}}
]
```

注意：子智能体之间可以依赖，协调者会按顺序执行。"""


class OrchestratorAgent(BaseAgent):
    """
    Orchestrator 智能体 — 多智能体编排。
    将任务拆解为子任务，依次分派给子智能体执行，汇总最终结果。
    """

    def __init__(self, *args: Any, sub_agents: Optional[Dict[str, BaseAgent]] = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.sub_agents: Dict[str, BaseAgent] = sub_agents or {}

    def register_agent(self, name: str, agent: BaseAgent) -> None:
        self.sub_agents[name] = agent

    def _run_impl(self, task: str) -> str:
        descriptions = "\n".join(f"- {name}: {type(agent).__name__}" for name, agent in self.sub_agents.items())
        plan_prompt = ORCHESTRATOR_PROMPT.format(task=task, agent_descriptions=descriptions)
        plan_response = self._llm_call([Message("user", plan_prompt)])

        plan = self._parse_plan(plan_response)
        self.memory.add_record("plan", str(plan))

        results: List[str] = []
        for item in plan:
            agent_name = item.get("agent", "")
            sub_task = item.get("sub_task", "")
            agent = self.sub_agents.get(agent_name)
            if agent is None:
                results.append(f"[{agent_name}] 未找到该子智能体，跳过。")
                continue

            if results:
                context = "\n".join(results)
                enriched_task = f"{sub_task}\n\n已有结果参考：\n{context}"
            else:
                enriched_task = sub_task

            try:
                sub_result = agent.run(enriched_task)
                results.append(f"[{agent_name}] {sub_result}")
            except Exception as e:
                results.append(f"[{agent_name}] 执行失败: {e}")

            self.memory.add_record("sub_result", results[-1], agent=agent_name)
            self._step_check()

        summary = "\n\n".join(results)
        self.memory.add_message("assistant", summary)
        return summary

    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]:
        descriptions = "\n".join(f"- {name}: {type(agent).__name__}" for name, agent in self.sub_agents.items())
        plan_prompt = ORCHESTRATOR_PROMPT.format(task=task, agent_descriptions=descriptions)
        plan_response = self._llm_call([Message("user", plan_prompt)])

        plan = self._parse_plan(plan_response)
        self.memory.add_record("plan", str(plan))
        yield PlanEvent(steps=[item.get("sub_task", "") for item in plan])

        results: List[str] = []
        for item in plan:
            agent_name = item.get("agent", "")
            sub_task = item.get("sub_task", "")
            agent = self.sub_agents.get(agent_name)
            if agent is None:
                results.append(f"[{agent_name}] 未找到该子智能体，跳过。")
                continue

            if results:
                context = "\n".join(results)
                enriched_task = f"{sub_task}\n\n已有结果参考：\n{context}"
            else:
                enriched_task = sub_task

            try:
                sub_result = agent.run(enriched_task)
                results.append(f"[{agent_name}] {sub_result}")
            except Exception as e:
                results.append(f"[{agent_name}] 执行失败: {e}")

            self.memory.add_record("sub_result", results[-1], agent=agent_name)
            yield SubTaskEvent(agent_name=agent_name, sub_task=sub_task, result=results[-1])
            self._step_check()

        summary = "\n\n".join(results)
        self.memory.add_message("assistant", summary)
        yield FinalResultEvent(result=summary)

    def _parse_plan(self, text: str) -> List[Dict[str, str]]:
        m = re.search(r"```json\s*(.*?)\s*```", text, re.DOTALL)
        json_str = m.group(1) if m else text.strip()
        try:
            plan = json.loads(json_str)
            if isinstance(plan, list):
                return plan
        except json.JSONDecodeError:
            pass
        return []
