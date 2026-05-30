"""
simple_agent.py — SimpleAgent 智能体实现
=========================================

SimpleAgent 是一个简易智能体，支持简单对话逻辑和可选工具调用。
不强制要求特定格式解析，适合快速构建对话型 Agent。
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterator, List, Optional

from hello_agents.message import Message
from hello_agents.core import (
    ActionEvent,
    AgentEvent,
    BaseAgent,
    FinalResultEvent,
    ObservationEvent,
    ThoughtEvent,
    ToolExecuteError,
)

# ── 默认系统提示词 ──────────────────────────────────────────────────────

SIMPLE_AGENT_SYSTEM_PROMPT = """你是一个有用的 AI 助手。

{tool_section}

请根据用户需求提供帮助。"""


# ── SimpleAgent ─────────────────────────────────────────────────────────

class SimpleAgent(BaseAgent):
    """
    SimpleAgent — 简易智能体。

    支持简单对话逻辑和可选工具调用，不强制要求特定格式解析。
    相比 ReActAgent，系统提示词更灵活，适合快速构建对话型 Agent。

    便利方法:
        chat(message) → str         单轮对话
        chat_stream(message) → Iterator[AgentEvent]  单轮流式对话
        use_tool(name, **kwargs) → str  直接调用已注册工具
    """

    def __init__(
        self,
        *args: Any,
        system_prompt: str = "",
        max_turns: int = 5,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.system_prompt = system_prompt
        self.max_turns = max_turns

    # ── 可覆写钩子 ──────────────────────────────────────────────────────

    def _build_system_prompt(self) -> str:
        """构建增强的系统提示词，自动注入工具信息。"""
        tool_descs = self.tools.list_descriptions()
        if tool_descs:
            tool_section = (
                f"可用工具：\n{tool_descs}\n\n"
                "如需使用工具，请用以下格式调用：\n"
                "Tool: ToolName[input]\n\n"
                "收到工具结果后可继续对话或给出最终答案。"
            )
        else:
            tool_section = "（无可用工具，请直接回答用户问题）"

        template = self.system_prompt or SIMPLE_AGENT_SYSTEM_PROMPT
        return template.format(tool_section=tool_section)

    def _parse_tool_call(self, text: str) -> Optional[Dict[str, str]]:
        """从 LLM 输出中解析工具调用：Tool: ToolName[input]。"""
        m = re.search(r"Tool:\s*(\w+)\[(.+?)\]", text, re.DOTALL)
        if m:
            return {"name": m.group(1), "input": m.group(2).strip()}
        return None

    def _execute_tool(self, name: str, input_str: str) -> str:
        """执行工具并返回统一格式的观察结果。"""
        try:
            result = self.tools.execute(name, input=input_str)
            return f"工具返回: {result}"
        except (KeyError, ToolExecuteError) as e:
            return f"工具调用失败: {e}"

    # ── 核心逻辑 ────────────────────────────────────────────────────────

    def _run_impl(self, task: str) -> str:
        system_prompt = self._build_system_prompt()
        self.memory.add_message("system", system_prompt)

        conversation = [self.memory.messages[0], self.memory.messages[1]]

        for turn in range(self.max_turns):
            self._step_check()

            response = self._llm_call(conversation)
            self.memory.add_record("response", response, turn=turn)

            tool_call = self._parse_tool_call(response)
            if tool_call:
                obs = self._execute_tool(tool_call["name"], tool_call["input"])
                self.memory.add_record("observation", obs, turn=turn)
                conversation.append(Message("assistant", response))
                conversation.append(Message("tool", obs, name=tool_call["name"]))
            else:
                self.memory.add_message("assistant", response)
                return response

        raise RuntimeError(f"超过最大对话轮数 ({self.max_turns})")

    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]:
        system_prompt = self._build_system_prompt()
        self.memory.add_message("system", system_prompt)

        conversation = [self.memory.messages[0], self.memory.messages[1]]

        for turn in range(self.max_turns):
            self._step_check()

            full_response = ""
            for event in self._llm_call_stream(conversation):
                yield event
                full_response += event.token

            self.memory.add_record("response", full_response, turn=turn)
            yield ThoughtEvent(content=full_response, step=self._step)

            tool_call = self._parse_tool_call(full_response)
            if tool_call:
                name, inp = tool_call["name"], tool_call["input"]
                yield ActionEvent(tool_name=name, tool_input=inp, step=self._step)
                obs = self._execute_tool(name, inp)
                self.memory.add_record("observation", obs, turn=turn)
                yield ObservationEvent(content=obs, tool_name=name, step=self._step)
                conversation.append(Message("assistant", full_response))
                conversation.append(Message("tool", obs, name=name))
            else:
                self.memory.add_message("assistant", full_response)
                yield FinalResultEvent(result=full_response)
                return

        raise RuntimeError(f"超过最大对话轮数 ({self.max_turns})")

    # ── 便利方法 ────────────────────────────────────────────────────────

    def chat(self, message: str) -> str:
        """单轮对话：发送消息并返回 LLM 响应。"""
        self.memory.add_message("user", message)
        system_prompt = self._build_system_prompt()
        response = self._llm_call([
            Message("system", system_prompt),
            Message("user", message),
        ])
        self.memory.add_message("assistant", response)
        return response

    def chat_stream(self, message: str) -> Iterator[AgentEvent]:
        """单轮流式对话：逐 token 产出事件。"""
        self.memory.add_message("user", message)
        system_prompt = self._build_system_prompt()
        msgs = [Message("system", system_prompt), Message("user", message)]
        full = ""
        for event in self._llm_call_stream(msgs):
            yield event
            full += event.token
        self.memory.add_message("assistant", full)
        yield FinalResultEvent(result=full)

    def use_tool(self, name: str, **kwargs: Any) -> str:
        """直接调用已注册的工具。"""
        return self.tools.execute(name, **kwargs)
