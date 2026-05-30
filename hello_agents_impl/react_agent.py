"""
react_agent.py — ReActAgent 智能体实现
=======================================

ReAct 模式：Thought → Action → Observation 循环。
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterator, List, Optional

from hello_agents.message import Message
from hello_agents.core import (
    ActionEvent,
    BaseAgent,
    FinalResultEvent,
    ObservationEvent,
    ThoughtEvent,
    ToolExecuteError,
)

REACT_SYSTEM_PROMPT = """你是一个使用 ReAct 模式的智能体，可以通过思考与行动交替进行来完成任务。

可用工具：
{tool_descriptions}

请严格按照以下格式回应：

Thought: 你对当前问题的分析。
Action: 你要执行的操作，格式为 ActionName[input]。
或者，当获得足够信息时：

Thought: 我已获得足够信息。
Action: Finish[最终答案]"""


class ReActAgent(BaseAgent):
    """
    ReAct 智能体 — Thought → Action → Observation 循环。
    从 LLM 输出解析 Action，动态调用工具，观察结果后继续思考。
    """

    def _run_impl(self, task: str) -> str:
        system_prompt = REACT_SYSTEM_PROMPT.format(
            tool_descriptions=self.tools.list_descriptions() or "（无可用工具）"
        )
        self.memory.add_message("system", system_prompt)

        conversation = [self.memory.messages[0], self.memory.messages[1]]  # system + user

        while self._step < self.config.max_steps:
            self._step += 1

            response = self._llm_call(conversation)
            self.memory.add_record("thought_action", response)

            action = self._parse_action(response)
            if action is None:
                raise RuntimeError(f"第 {self._step} 步：无法从 LLM 输出中解析 Action\n{response}")

            if action["type"] == "finish":
                answer = action["input"]
                self.memory.add_message("assistant", f"最终答案: {answer}")
                return answer

            try:
                tool_result = self.tools.execute(action["name"], input=action["input"])
                obs = f"工具返回: {tool_result}"
            except (KeyError, ToolExecuteError) as e:
                obs = f"工具调用失败: {e}"

            self.memory.add_record("observation", obs)
            conversation.append(Message("assistant", response))
            conversation.append(Message("tool", obs, name=action["name"]))

        raise RuntimeError(f"超过最大步骤数 ({self.config.max_steps})，未能得出最终答案")

    def _parse_action(self, text: str) -> Optional[Dict[str, str]]:
        """从文本中解析出 Action 类型和输入。"""
        m = re.search(r"Action:\s*Finish\[(.+?)\]\s*$", text, re.DOTALL)
        if m:
            return {"type": "finish", "input": m.group(1).strip()}

        m = re.search(r"Action:\s*(\w+)\[(.+?)\]\s*$", text, re.DOTALL)
        if m:
            return {"type": "tool", "name": m.group(1), "input": m.group(2).strip()}

        return None

    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]:
        system_prompt = REACT_SYSTEM_PROMPT.format(
            tool_descriptions=self.tools.list_descriptions() or "（无可用工具）"
        )
        self.memory.add_message("system", system_prompt)

        conversation = [self.memory.messages[0], self.memory.messages[1]]  # system + user

        while self._step < self.config.max_steps:
            self._step += 1

            full_response = ""
            for event in self._llm_call_stream(conversation):
                yield event
                full_response += event.token

            self.memory.add_record("thought_action", full_response)
            yield ThoughtEvent(content=full_response, step=self._step)

            action = self._parse_action(full_response)
            if action is None:
                raise RuntimeError(f"第 {self._step} 步：无法从 LLM 输出中解析 Action\n{full_response}")

            if action["type"] == "finish":
                answer = action["input"]
                self.memory.add_message("assistant", f"最终答案: {answer}")
                yield FinalResultEvent(result=answer)
                return

            yield ActionEvent(tool_name=action["name"], tool_input=action["input"], step=self._step)

            try:
                tool_result = self.tools.execute(action["name"], input=action["input"])
                obs = f"工具返回: {tool_result}"
            except (KeyError, ToolExecuteError) as e:
                obs = f"工具调用失败: {e}"

            self.memory.add_record("observation", obs)
            yield ObservationEvent(content=obs, tool_name=action["name"], step=self._step)

            conversation.append(Message("assistant", full_response))
            conversation.append(Message("tool", obs, name=action["name"]))

        raise RuntimeError(f"超过最大步骤数 ({self.config.max_steps})，未能得出最终答案")
