"""
function_call_agent.py — FunctionCallAgent 智能体实现
======================================================

基于 OpenAI 原生函数调用机制，使用 function calling 构建 Agent。
不依赖文本格式解析，由模型自动决定何时调用工具，调用更可靠。
"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterator, List

from hello_agents.message import Message, messages_to_dicts
from hello_agents.core import (
    ActionEvent,
    AgentEvent,
    BaseAgent,
    FinalResultEvent,
    ObservationEvent,
    ThoughtEvent,
    ToolExecuteError,
    _run_async,
)

FUNCTION_CALL_SYSTEM_PROMPT = """你是一个有用的 AI 助手，可以使用提供的工具来完成任务。

可用工具已通过函数调用接口提供给你。当需要调用工具时，请直接调用对应的函数。

请根据用户需求提供帮助。"""


class FunctionCallAgent(BaseAgent):
    """
    FunctionCallAgent — 基于 OpenAI 原生函数调用的智能体。

    使用 OpenAI function calling 机制，模型通过 tool_calls 自动决定
    何时调用工具以及传递什么参数。相比文本解析方式（ReAct/SimpleAgent），
    工具调用更可靠，参数传递更精确。

    RFC-014 核心方法:
        _build_tool_schemas()            — 构建 OpenAI function calling schema
        _extract_message_content()       — 从响应中提取文本
        _parse_function_call_arguments() — 解析 JSON 参数
        _convert_parameter_types()       — 转换参数类型
    """

    def __init__(
        self,
        *args: Any,
        system_prompt: str = "",
        max_turns: int = 5,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.system_prompt = system_prompt or FUNCTION_CALL_SYSTEM_PROMPT
        self.max_turns = max_turns

    # ── RFC-014 核心方法 ──────────────────────────────────────────────────

    def _build_tool_schemas(self) -> List[Dict[str, Any]]:
        """
        通过工具的 to_openai_tool() 构建 OpenAI function calling schema。

        当工具定义了 parameters（ToolParameter 列表）时，生成精确的
        JSON Schema；否则使用默认的 input: string 参数。
        """
        schemas: List[Dict[str, Any]] = []
        for tool in self.tools.all.values():
            try:
                schemas.append(tool.to_openai_tool())
            except NotImplementedError:
                # 兼容未实现 to_openai_tool 的旧工具：回退到默认 schema
                schemas.append({
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "input": {
                                    "type": "string",
                                    "description": f"工具的输入参数。{tool.description}",
                                }
                            },
                            "required": ["input"],
                        },
                    },
                })
        return schemas

    def _extract_message_content(self, message: Any) -> str:
        """
        从 OpenAI 响应消息中提取文本内容。

        OpenAI 的 ChatCompletionMessage 可能 content 为 None
        （当存在 tool_calls 时），这里安全处理。
        """
        content = getattr(message, "content", None)
        return content or ""

    def _parse_function_call_arguments(self, arguments: str) -> Dict[str, Any]:
        """
        解析模型返回的 JSON 字符串参数为 dict。

        兼容 arguments 已经是 dict 或非标准 JSON 的情况。
        """
        if isinstance(arguments, dict):
            return arguments
        try:
            return json.loads(arguments)
        except json.JSONDecodeError:
            return {"input": arguments}

    def _convert_parameter_types(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        将 JSON 解析后的字符串参数转换为适当的 Python 类型。

        支持 int、float、bool 三种类型转换。
        """
        converted: Dict[str, Any] = {}
        for key, value in params.items():
            if not isinstance(value, str):
                converted[key] = value
                continue
            # int
            try:
                converted[key] = int(value)
                continue
            except ValueError:
                pass
            # float
            try:
                converted[key] = float(value)
                continue
            except ValueError:
                pass
            # bool
            if value.lower() in ("true", "false"):
                converted[key] = value.lower() == "true"
                continue
            converted[key] = value
        return converted

    # ── 内部辅助 ──────────────────────────────────────────────────────────

    def _get_openai_client(self) -> tuple[Any, str]:
        """获取底层 OpenAI 客户端和模型 ID。"""
        # HelloAgentsLLM
        if hasattr(self.llm, "client"):
            return self.llm.client, self.llm.model
        # LLMHub → provider → _llm (OpenAICompatibleProvider)
        if hasattr(self.llm, "provider") and hasattr(self.llm.provider, "_llm"):
            inner = self.llm.provider._llm
            if hasattr(inner, "client"):
                return inner.client, inner.model
        raise RuntimeError(
            "FunctionCallAgent 需要 OpenAI 兼容的 LLM 客户端，"
            "请使用 HelloAgentsLLM 或 LLMHub(OpenAI 兼容提供商)"
        )

    def _call_with_tools(
        self,
        conversation: List[Dict[str, Any]],
        tool_schemas: List[Dict[str, Any]],
        temperature: float = 0.0,
    ) -> Any:
        """调用 LLM 并携带 tools 参数，返回 ChatCompletionMessage。"""
        client, model = self._get_openai_client()
        response = client.chat.completions.create(
            model=model,
            messages=conversation,
            tools=tool_schemas,
            temperature=temperature,
        )
        return response.choices[0].message

    def _execute_tool_call(self, function_name: str, arguments: str) -> str:
        """执行单个 function call 并返回结果的字符串表示。"""
        params = self._parse_function_call_arguments(arguments)
        converted = self._convert_parameter_types(params)
        try:
            result = self.tools.execute(function_name, **converted)
            return str(result)
        except (KeyError, ToolExecuteError) as e:
            return f"工具调用失败: {e}"

    def _execute_tool_calls_parallel(
        self, tool_calls: List[Any]
    ) -> List[tuple]:
        """
        并行执行多个 tool_call。

        通过 ToolRegistry.async_execute_all() 实现并行执行，
        使用 _run_async 包装同步调用上下文。

        Returns:
            [(tool_name, call_id, observation), ...]
        """
        calls: List[tuple] = []
        for tc in tool_calls:
            fn_name = tc.function.name
            fn_args = tc.function.arguments
            params = self._parse_function_call_arguments(fn_args)
            converted = self._convert_parameter_types(params)
            calls.append((fn_name, converted))

        results = _run_async(self.tools.async_execute_all(calls))

        tool_results: List[tuple] = []
        for (name, result), tc in zip(results, tool_calls):
            obs = str(result) if not isinstance(result, Exception) else f"工具调用失败: {result}"
            tool_results.append((name, tc.id, obs))
        return tool_results

    def _build_assistant_tool_calls_dict(self, message: Any) -> Dict[str, Any]:
        """将含 tool_calls 的 assistant 消息转为 OpenAI 格式 dict。"""
        tc_list = []
        for tc in message.tool_calls:
            tc_list.append({
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments,
                },
            })
        return {
            "role": "assistant",
            "content": self._extract_message_content(message),
            "tool_calls": tc_list,
        }

    # ── 核心循环 ──────────────────────────────────────────────────────────

    def _run_impl(self, task: str) -> str:
        self.memory.add_message("system", self.system_prompt)

        conversation: List[Dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task},
        ]

        tool_schemas = self._build_tool_schemas() if self.tools.all else []

        for _turn in range(self.max_turns):
            self._step_check()

            message = self._call_with_tools(
                conversation, tool_schemas, self.config.temperature
            )

            # 无 tool_calls — 模型直接返回文本答案
            if not message.tool_calls:
                content = self._extract_message_content(message)
                self.memory.add_message("assistant", content)
                self.memory.add_record("result", content)
                return content

            # 有 tool_calls — 执行工具（仅一次）
            tool_results: List[tuple[str, str, str]] = []  # (name, call_id, observation)

            if self.config.parallel_tools and len(message.tool_calls) > 1:
                # 并行路径：所有工具同时执行
                for tool_call in message.tool_calls:
                    fn_name = tool_call.function.name
                    fn_args = tool_call.function.arguments
                    self.memory.add_record(
                        "action", f"{fn_name}({fn_args})",
                        tool_name=fn_name, arguments=fn_args,
                    )
                tool_results = self._execute_tool_calls_parallel(message.tool_calls)
                for name, call_id, obs in tool_results:
                    self.memory.add_record("observation", obs, tool_name=name)
            else:
                # 顺序路径（向后兼容）：逐个执行
                for tool_call in message.tool_calls:
                    fn_name = tool_call.function.name
                    fn_args = tool_call.function.arguments
                    self.memory.add_record(
                        "action", f"{fn_name}({fn_args})",
                        tool_name=fn_name, arguments=fn_args,
                    )
                    obs = self._execute_tool_call(fn_name, fn_args)
                    self.memory.add_record("observation", obs, tool_name=fn_name)
                    tool_results.append((fn_name, tool_call.id, obs))

            # 追加 assistant 消息（含 tool_calls）
            conversation.append(self._build_assistant_tool_calls_dict(message))

            # 追加 tool 结果消息
            for name, call_id, obs in tool_results:
                conversation.append({
                    "role": "tool",
                    "content": obs,
                    "tool_call_id": call_id,
                    "name": name,
                })

        raise RuntimeError(f"超过最大对话轮数 ({self.max_turns})")

    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]:
        self.memory.add_message("system", self.system_prompt)

        conversation: List[Dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": task},
        ]

        tool_schemas = self._build_tool_schemas() if self.tools.all else []

        for _turn in range(self.max_turns):
            self._step_check()

            message = self._call_with_tools(
                conversation, tool_schemas, self.config.temperature
            )

            # 无 tool_calls — 返回最终答案
            if not message.tool_calls:
                content = self._extract_message_content(message)
                yield ThoughtEvent(content=content, step=self._step)
                self.memory.add_message("assistant", content)
                yield FinalResultEvent(result=content)
                return

            # 有 tool_calls — 执行工具（仅一次）
            tool_results: List[tuple[str, str, str]] = []

            if self.config.parallel_tools and len(message.tool_calls) > 1:
                # 并行路径：先 emit 所有 ActionEvent，再批量执行，最后 emit 所有 ObservationEvent
                for tool_call in message.tool_calls:
                    fn_name = tool_call.function.name
                    fn_args = tool_call.function.arguments
                    yield ActionEvent(
                        tool_name=fn_name,
                        tool_input=fn_args,
                        step=self._step,
                    )
                tool_results = self._execute_tool_calls_parallel(message.tool_calls)
                for name, call_id, obs in tool_results:
                    yield ObservationEvent(
                        content=obs,
                        tool_name=name,
                        step=self._step,
                    )
            else:
                # 顺序路径（向后兼容）
                for tool_call in message.tool_calls:
                    fn_name = tool_call.function.name
                    fn_args = tool_call.function.arguments
                    yield ActionEvent(
                        tool_name=fn_name,
                        tool_input=fn_args,
                        step=self._step,
                    )
                    obs = self._execute_tool_call(fn_name, fn_args)
                    yield ObservationEvent(
                        content=obs,
                        tool_name=fn_name,
                        step=self._step,
                    )
                    tool_results.append((fn_name, tool_call.id, obs))

            # 追加 assistant 消息（含 tool_calls）
            conversation.append(self._build_assistant_tool_calls_dict(message))

            # 追加 tool 结果消息
            for name, call_id, obs in tool_results:
                conversation.append({
                    "role": "tool",
                    "content": obs,
                    "tool_call_id": call_id,
                    "name": name,
                })

        raise RuntimeError(f"超过最大对话轮数 ({self.max_turns})")
