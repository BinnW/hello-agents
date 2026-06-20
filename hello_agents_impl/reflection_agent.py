"""
reflection_agent.py — ReflectionAgent 智能体实现
================================================

Reflection 模式：生成 → 反思 → 优化的迭代循环。
"""

from __future__ import annotations

from typing import Any, Iterator

from hello_agents.message import Message
from hello_agents.core import (
    AgentEvent,
    BaseAgent,
    FinalResultEvent,
    ReflectionEvent,
)

INITIAL_PROMPT = """请根据以下要求编写代码：

{task}

请只输出代码，不要包含额外说明。"""

REFLECT_PROMPT = """请审查以下代码，找出算法和性能瓶颈。

任务：{task}

代码：
```python
{code}
```

如果代码已最优，输出「无需改进」；否则指出具体问题和改进方案。"""

REFINE_PROMPT = """请根据以下反馈优化代码。

任务：{task}

上一版代码：
```python
{code}
```

反馈：
{feedback}

请输出优化后的代码，不要包含额外说明。"""


class ReflectionAgent(BaseAgent):
    """
    Reflection 智能体 — 生成 → 反思 → 优化的迭代循环。
    适用于代码生成等需要多轮自省改进的场景。
    """

    def __init__(self, *args: Any, max_iterations: int = 3, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.max_iterations = max_iterations

    def _run_impl(self, task: str) -> str:
        code = self._llm_call([Message("user", INITIAL_PROMPT.format(task=task))])
        self.memory.add_record("execution", code)

        for i in range(self.max_iterations):
            reflect_prompt = REFLECT_PROMPT.format(task=task, code=code)
            feedback = self._llm_call([Message("user", reflect_prompt)])
            self.memory.add_record("reflection", feedback)

            if "无需改进" in feedback:
                break

            refine_prompt = REFINE_PROMPT.format(task=task, code=code, feedback=feedback)
            code = self._llm_call([Message("user", refine_prompt)])
            self.memory.add_record("execution", code, iteration=i)

        self.memory.add_message("assistant", code)
        return code

    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]:
        code = ""
        for event in self._llm_call_stream([Message("user", INITIAL_PROMPT.format(task=task))]):
            yield event
            code += event.token
        self.memory.add_record("execution", code)

        for i in range(self.max_iterations):
            reflect_prompt = REFLECT_PROMPT.format(task=task, code=code)
            feedback = ""
            for event in self._llm_call_stream([Message("user", reflect_prompt)]):
                yield event
                feedback += event.token
            self.memory.add_record("reflection", feedback)
            yield ReflectionEvent(feedback=feedback, iteration=i + 1)

            if "无需改进" in feedback:
                break

            refine_prompt = REFINE_PROMPT.format(task=task, code=code, feedback=feedback)
            code = ""
            for event in self._llm_call_stream([Message("user", refine_prompt)]):
                yield event
                code += event.token
            self.memory.add_record("execution", code, iteration=i)

        self.memory.add_message("assistant", code)
        yield FinalResultEvent(result=code)
