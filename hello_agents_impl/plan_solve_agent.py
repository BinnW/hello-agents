"""
plan_solve_agent.py — PlanAndSolveAgent 智能体实现
===================================================

Plan-and-Solve 模式：先规划再逐步执行。
"""

from __future__ import annotations

import re
from typing import Iterator, List

from hello_agents.message import Message
from hello_agents.core import (
    AgentEvent,
    BaseAgent,
    FinalResultEvent,
    PlanEvent,
)

PLANNER_PROMPT = """你是一个顶级的 AI 规划专家。请将任务分解成多个步骤。

任务：{task}

请输出 Python 列表格式的计划：
```python
["步骤 1", "步骤 2", ...]
```"""

EXECUTOR_PROMPT = """任务：{task}
计划：{plan}

历史执行结果：
{history}

当前步骤：{current_step}

请执行当前步骤，输出该步骤的结果。"""


class PlanAndSolveAgent(BaseAgent):
    """
    Plan-and-Solve 智能体 — 先规划再逐步执行。
    Planner 将任务分解为步骤列表，Executor 按顺序逐步执行。
    """

    def _run_impl(self, task: str) -> str:
        plan = self._generate_plan(task)
        self.memory.add_record("plan", str(plan))

        history: List[str] = []
        for i, step in enumerate(plan):
            prompt = EXECUTOR_PROMPT.format(
                task=task,
                plan="\n".join(f"{j+1}. {s}" for j, s in enumerate(plan)),
                history="\n".join(history) if history else "（尚无）",
                current_step=step,
            )
            msg = Message("user", prompt)
            response = self._llm_call([msg])
            history.append(f"步骤 {i+1}: {step} → {response}")
            self.memory.add_record("execution", response, step=i, plan_step=step)
            self._step_check()

        summary = "\n".join(history)
        self.memory.add_message("assistant", summary)
        return summary

    def _generate_plan(self, task: str) -> List[str]:
        prompt = PLANNER_PROMPT.format(task=task)
        response = self._llm_call([Message("user", prompt)])

        m = re.search(r"```python\s*(.*?)\s*```", response, re.DOTALL)
        code_str = m.group(1) if m else response.strip()

        try:
            plan = eval(code_str, {"__builtins__": {}}, {})
            if isinstance(plan, list) and all(isinstance(s, str) for s in plan):
                return plan
        except Exception:
            pass

        return [line.strip("- ").strip() for line in response.split("\n") if line.strip()]

    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]:
        plan = self._generate_plan(task)
        self.memory.add_record("plan", str(plan))
        yield PlanEvent(steps=plan)

        history: List[str] = []
        for i, step in enumerate(plan):
            prompt = EXECUTOR_PROMPT.format(
                task=task,
                plan="\n".join(f"{j+1}. {s}" for j, s in enumerate(plan)),
                history="\n".join(history) if history else "（尚无）",
                current_step=step,
            )
            msg = Message("user", prompt)
            full_response = ""
            for event in self._llm_call_stream([msg]):
                yield event
                full_response += event.token
            history.append(f"步骤 {i+1}: {step} → {full_response}")
            self.memory.add_record("execution", full_response, step=i, plan_step=step)
            self._step_check()

        summary = "\n".join(history)
        self.memory.add_message("assistant", summary)
        yield FinalResultEvent(result=summary)
