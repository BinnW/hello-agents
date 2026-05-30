"""
core.py — HelloAgents 框架核心
===============================

从零搭建的自研 Agent 框架，提供可组合的基类抽象。
基于 hello_agents.llm 中的 HelloAgentsLLM 作为底层 LLM 调用器。

架构分层:
  Provider Layer: ProviderType, BaseProvider, 7 个 Provider, Factory, AutoDetector, LLMHub
  Core Layer:     Message, BaseTool, ToolRegistry, AgentMemory, BaseAgent
  Patterns:       位于 hello_agents_impl/ 目录下
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, Iterator, List, Optional, Type

# ── 复用已有 LLM 客户端 ──────────────────────────────────────────────────
from hello_agents.llm import HelloAgentsLLM

# ── 消息模块 ──────────────────────────────────────────────────────────────
from hello_agents.message import Message, MessageRole, messages_to_dicts  # noqa: F401 — 重新导出供外部使用

# ── 可选依赖：仅在需要时导入 ──────────────────────────────────────────────
try:
    import anthropic
    _has_anthropic = True
except ImportError:
    _has_anthropic = False

try:
    import requests
    _has_requests = True
except ImportError:
    _has_requests = False


def _run_async(coro):
    """
    安全地运行协程，处理嵌套事件循环的情况。

    当外部没有运行中的事件循环时使用 asyncio.run()；
    当外部已有运行中的事件循环时，在新线程中运行 asyncio.run()。
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()


# ═══════════════════════════════════════════════════════════════════════
# Provider Layer — 多提供商系统
# ═══════════════════════════════════════════════════════════════════════

# ── ProviderType 枚举 ─────────────────────────────────────────────────────

class ProviderType(str, Enum):
    """支持的 LLM 提供商类型。"""
    OPENAI = "openai"
    MINDSCOPE = "mindscope"
    DEEPSEEK = "deepseek"
    ZHIPUAI = "zhipuai"
    ANTHROPIC = "anthropic"
    VLLM = "vllm"
    OLLAMA = "ollama"


# ── 提供商默认 URL ─────────────────────────────────────────────────────────

PROVIDER_DEFAULT_URLS: Dict[ProviderType, str] = {
    ProviderType.OPENAI: "https://api.openai.com/v1",
    ProviderType.MINDSCOPE: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    ProviderType.DEEPSEEK: "https://api.deepseek.com/v1",
    ProviderType.ZHIPUAI: "https://open.bigmodel.cn/api/paas/v4",
    ProviderType.VLLM: "http://localhost:8000/v1",
    ProviderType.OLLAMA: "http://localhost:11434",
}

# 环境变量 → ProviderType 映射（供 ProviderConfig 和 ProviderAutoDetector 共用）
_ENV_KEY_MAP: Dict[str, ProviderType] = {
    "OPENAI_API_KEY": ProviderType.OPENAI,
    "DASHSCOPE_API_KEY": ProviderType.MINDSCOPE,
    "DEEPSEEK_API_KEY": ProviderType.DEEPSEEK,
    "ZHIPUAI_API_KEY": ProviderType.ZHIPUAI,
    "ANTHROPIC_API_KEY": ProviderType.ANTHROPIC,
    "VLLM_API_KEY": ProviderType.VLLM,
}


def _read_env_key(provider_type: ProviderType) -> str:
    """根据 provider_type 查找对应的环境变量值。"""
    for env_key, pt in _ENV_KEY_MAP.items():
        if pt == provider_type:
            return os.getenv(env_key, "")
    return ""


def _infer_model_id() -> str:
    return os.getenv("LLM_MODEL_ID", "") or os.getenv("OPENAI_MODEL", "") or "gpt-4o"


# ── ProviderConfig ─────────────────────────────────────────────────────────

@dataclass
class ProviderConfig:
    """提供商统一配置。"""
    provider_type: ProviderType
    model_id: str = ""
    api_key: str = ""
    base_url: str = ""
    timeout: int = 60
    extra: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.model_id:
            self.model_id = _infer_model_id()
        if not self.api_key:
            self.api_key = _read_env_key(self.provider_type)
        if not self.base_url:
            self.base_url = PROVIDER_DEFAULT_URLS.get(self.provider_type, "")


# ── BaseProvider 抽象 ──────────────────────────────────────────────────────

class BaseProvider(ABC):
    """LLM 提供商标配基类。"""

    def __init__(self, config: ProviderConfig) -> None:
        self.config = config

    @abstractmethod
    def chat(self, messages: List[Dict[str, str]], **kwargs: Any) -> str:
        """同步调用聊天模型，返回完整响应文本。"""

    @abstractmethod
    def chat_stream(self, messages: List[Dict[str, str]], **kwargs: Any) -> Iterator[str]:
        """流式调用聊天模型，逐块产出响应文本。"""


# ── OpenAICompatibleProvider — OpenAI 协议共享基类 ─────────────────────────

class OpenAICompatibleProvider(BaseProvider):
    """OpenAI API 兼容协议的共享实现。子类仅需覆盖默认 URL 和环境变量名。"""

    _DEFAULT_BASE_URL: str = "https://api.openai.com/v1"
    _ENV_API_KEY: str = "OPENAI_API_KEY"

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self._llm = HelloAgentsLLM(
            model=self.config.model_id,
            api_key=self.config.api_key,
            base_url=self.config.base_url or self._DEFAULT_BASE_URL,
            timeout=self.config.timeout,
        )

    def chat(self, messages: List[Dict[str, str]], **kwargs: Any) -> str:
        response = self._llm.think(
            messages=messages,
            stream=False,
            temperature=kwargs.get("temperature", 0.0),
        )
        return response or ""

    def chat_stream(self, messages: List[Dict[str, str]], **kwargs: Any) -> Iterator[str]:
        response = self._llm.think(
            messages=messages,
            stream=True,
            temperature=kwargs.get("temperature", 0.0),
        )
        # HelloAgentsLLM.think 流式模式下已打印并返回完整字符串
        if response:
            yield response


# ── 5 个 OpenAI 兼容提供商 ─────────────────────────────────────────────────

class OpenAIProvider(OpenAICompatibleProvider):
    _DEFAULT_BASE_URL = "https://api.openai.com/v1"
    _ENV_API_KEY = "OPENAI_API_KEY"


class MindScopeProvider(OpenAICompatibleProvider):
    _DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    _ENV_API_KEY = "DASHSCOPE_API_KEY"


class DeepSeekProvider(OpenAICompatibleProvider):
    _DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
    _ENV_API_KEY = "DEEPSEEK_API_KEY"


class ZhipuAIProvider(OpenAICompatibleProvider):
    _DEFAULT_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
    _ENV_API_KEY = "ZHIPUAI_API_KEY"


class VLLMProvider(OpenAICompatibleProvider):
    _DEFAULT_BASE_URL = "http://localhost:8000/v1"
    _ENV_API_KEY = "VLLM_API_KEY"


# ── AnthropicProvider — 使用 anthropic SDK ─────────────────────────────────

class AnthropicProvider(BaseProvider):
    """Anthropic Claude 提供商，使用官方 anthropic SDK。"""

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        if not _has_anthropic:
            raise ImportError("需要安装 anthropic SDK: pip install anthropic")
        self._client = anthropic.Anthropic(api_key=self.config.api_key)

    def chat(self, messages: List[Dict[str, str]], **kwargs: Any) -> str:
        stream = kwargs.pop("stream", False)
        system, converted = self._convert_messages(messages)
        if stream:
            return "".join(self.chat_stream(messages, **kwargs))

        create_kwargs: Dict[str, Any] = {
            "model": self.config.model_id,
            "max_tokens": kwargs.get("max_tokens", 4096),
            "messages": converted,
            "temperature": kwargs.get("temperature", 0.0),
        }
        if system:
            create_kwargs["system"] = system

        resp = self._client.messages.create(**create_kwargs)
        return resp.content[0].text

    def chat_stream(self, messages: List[Dict[str, str]], **kwargs: Any) -> Iterator[str]:
        system, converted = self._convert_messages(messages)
        stream_kwargs: Dict[str, Any] = {
            "model": self.config.model_id,
            "max_tokens": kwargs.get("max_tokens", 4096),
            "messages": converted,
            "temperature": kwargs.get("temperature", 0.0),
        }
        if system:
            stream_kwargs["system"] = system

        with self._client.messages.stream(**stream_kwargs) as stream:
            for event in stream:
                if event.type == "content_block_delta":
                    yield event.delta.text

    def _convert_messages(
        self, messages: List[Dict[str, str]]
    ) -> tuple[str, List[Dict[str, str]]]:
        """OpenAI 格式 → Anthropic 格式：提取 system 到顶层。"""
        system_parts: List[str] = []
        converted: List[Dict[str, str]] = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if role == "system":
                system_parts.append(content)
            else:
                converted.append({"role": role, "content": content})
        return "\n".join(system_parts), converted


# ── OllamaProvider — HTTP 直连 ─────────────────────────────────────────────

class OllamaProvider(BaseProvider):
    """Ollama 本地模型提供商，通过 HTTP API 直连。"""

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        if not _has_requests:
            raise ImportError("需要安装 requests: pip install requests")
        self._base_url = self.config.base_url or "http://localhost:11434"

    def chat(self, messages: List[Dict[str, str]], **kwargs: Any) -> str:
        stream = kwargs.pop("stream", False)
        if stream:
            return "".join(self.chat_stream(messages, **kwargs))

        resp = requests.post(
            f"{self._base_url}/api/chat",
            json={
                "model": self.config.model_id,
                "messages": messages,
                "stream": False,
                "options": {"temperature": kwargs.get("temperature", 0.0)},
            },
            timeout=self.config.timeout,
        )
        resp.raise_for_status()
        return resp.json().get("message", {}).get("content", "")

    def chat_stream(self, messages: List[Dict[str, str]], **kwargs: Any) -> Iterator[str]:
        resp = requests.post(
            f"{self._base_url}/api/chat",
            json={
                "model": self.config.model_id,
                "messages": messages,
                "stream": True,
                "options": {"temperature": kwargs.get("temperature", 0.0)},
            },
            timeout=self.config.timeout,
            stream=True,
        )
        resp.raise_for_status()
        for line in resp.iter_lines(decode_unicode=True):
            if line:
                try:
                    data = json.loads(line)
                    content = data.get("message", {}).get("content", "")
                    if content:
                        yield content
                except json.JSONDecodeError:
                    continue


# ── ProviderFactory ─────────────────────────────────────────────────────────

PROVIDER_CLASS_MAP: Dict[ProviderType, Type[BaseProvider]] = {
    ProviderType.OPENAI: OpenAIProvider,
    ProviderType.MINDSCOPE: MindScopeProvider,
    ProviderType.DEEPSEEK: DeepSeekProvider,
    ProviderType.ZHIPUAI: ZhipuAIProvider,
    ProviderType.ANTHROPIC: AnthropicProvider,
    ProviderType.VLLM: VLLMProvider,
    ProviderType.OLLAMA: OllamaProvider,
}


class ProviderFactory:
    """根据 ProviderType 创建对应的 Provider 实例。"""

    @staticmethod
    def create(provider_type: ProviderType, config: Optional[ProviderConfig] = None) -> BaseProvider:
        cls = PROVIDER_CLASS_MAP.get(provider_type)
        if cls is None:
            raise ValueError(f"不支持的提供商类型: {provider_type}")

        if config is None:
            config = ProviderConfig(provider_type=provider_type)
        elif config.provider_type != provider_type:
            # 允许 config 的 provider_type 不匹配，以传入的为准
            config.provider_type = provider_type

        return cls(config)

    @staticmethod
    def from_auto_detect(**overrides: Any) -> BaseProvider:
        detected = ProviderAutoDetector.detect()
        config = ProviderConfig(provider_type=detected, **overrides)
        return ProviderFactory.create(detected, config)


# ── ProviderAutoDetector ───────────────────────────────────────────────────

class ProviderAutoDetector:
    """
    自动检测当前可用的 LLM 提供商。
    优先级：显式传入 > 专属环境变量 > 本地 Ollama
    """

    @staticmethod
    def detect(explicit: Optional[ProviderType] = None) -> ProviderType:
        # 1. 显式传入
        if explicit is not None:
            return explicit

        # 2. 检查专属环境变量
        for env_key, provider_type in _ENV_KEY_MAP.items():
            if os.getenv(env_key):
                return provider_type

        # 3. 检查本地 Ollama
        if ProviderAutoDetector._check_ollama():
            return ProviderType.OLLAMA

        raise RuntimeError(
            "无法自动检测 LLM 提供商。请设置 *_API_KEY 环境变量或显式传入 provider_type。"
        )

    @staticmethod
    def _check_ollama() -> bool:
        if not _has_requests:
            return False
        try:
            resp = requests.get("http://localhost:11434/api/tags", timeout=2)
            return resp.status_code == 200
        except Exception:
            return False


# ── LLMHub — 模型调用中枢 ──────────────────────────────────────────────────

class LLMHub:
    """
    多提供商 LLM 调用中枢，对外提供统一的 think() 接口。
    兼容现有 HelloAgentsLLM 的调用方式。
    """

    def __init__(
        self,
        provider_type: Optional[ProviderType] = None,
        model_id: str = "",
        api_key: str = "",
        base_url: str = "",
        timeout: int = 60,
        **extra: Any,
    ) -> None:
        detected = ProviderAutoDetector.detect(explicit=provider_type)

        config_kwargs: Dict[str, Any] = {"provider_type": detected, "timeout": timeout}
        if model_id:
            config_kwargs["model_id"] = model_id
        if api_key:
            config_kwargs["api_key"] = api_key
        if base_url:
            config_kwargs["base_url"] = base_url
        if extra:
            config_kwargs["extra"] = extra

        config = ProviderConfig(**config_kwargs)
        self.provider = ProviderFactory.create(detected, config)

    def think(
        self,
        messages: List[Dict[str, str]],
        stream: bool = True,
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> Optional[str]:
        """
        统一的 LLM 调用入口，接口兼容 HelloAgentsLLM.think()。
        """
        try:
            if stream:
                collected: List[str] = []
                for chunk in self.provider.chat_stream(messages, temperature=temperature, **kwargs):
                    print(chunk, end="", flush=True)
                    collected.append(chunk)
                print()
                return "".join(collected) if collected else None

            return self.provider.chat(messages, temperature=temperature, **kwargs)
        except Exception as e:
            print(f"\n❌ LLMHub 调用失败 [{type(self.provider).__name__}]: {e}")
            return None

    def stream_think(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        **kwargs: Any,
    ) -> Iterator[str]:
        """流式调用 LLM，逐 token yield（不打印）。"""
        yield from self.provider.chat_stream(messages, temperature=temperature, **kwargs)


# ═══════════════════════════════════════════════════════════════════════
# Core Layer — 核心抽象层
# ═══════════════════════════════════════════════════════════════════════

# ── Message / messages_to_dicts 已迁移至 message.py（见文件顶部 import） ───

# ── 工具系统 ──────────────────────────────────────────────────────────────

class ToolExecuteError(Exception):
    """工具执行时抛出的异常。"""


@dataclass
class ToolParameter:
    """工具参数定义，描述工具 execute() 方法的参数元数据。"""

    name: str
    type: str = "string"  # string / number / integer / boolean / object / array
    description: str = ""
    required: bool = False
    default: Any = None


class BaseTool(ABC):
    """工具基类。子类继承并实现 execute 方法。"""

    name: str = ""
    description: str = ""
    parameters: List[ToolParameter] = []

    def __init__(self) -> None:
        if not self.name:
            self.name = self.__class__.__name__
        if not self.description:
            self.description = self.__doc__ or ""

    @abstractmethod
    def execute(self, **kwargs: Any) -> str:
        """执行工具，返回文本结果。"""

    async def async_execute(self, **kwargs: Any) -> str:
        """
        异步执行工具。

        默认使用 asyncio.to_thread 在线程池中运行同步 execute()，
        子类可覆写此方法提供原生异步实现（如 async HTTP 请求）。
        """
        return await asyncio.to_thread(self.execute, **kwargs)

    def to_openai_tool(self) -> Dict[str, Any]:
        """
        将当前工具转为 OpenAI function-calling 格式。

        当定义了 parameters 时，使用 ToolParameter 列表生成精确的
        JSON Schema；否则使用默认的 input: string 参数。
        """
        if self.parameters:
            properties: Dict[str, Any] = {}
            required: List[str] = []
            for param in self.parameters:
                prop: Dict[str, Any] = {
                    "type": param.type,
                    "description": param.description,
                }
                if param.default is not None:
                    prop["default"] = param.default
                properties[param.name] = prop
                if param.required:
                    required.append(param.name)
            params_schema: Dict[str, Any] = {"type": "object", "properties": properties}
            if required:
                params_schema["required"] = required
        else:
            params_schema = {
                "type": "object",
                "properties": {
                    "input": {
                        "type": "string",
                        "description": f"工具的输入参数。{self.description}",
                    }
                },
                "required": ["input"],
            }

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": params_schema,
            },
        }

    def __call__(self, **kwargs: Any) -> str:
        return self.execute(**kwargs)


class FunctionTool(BaseTool):
    """将普通函数包装为工具。"""

    def __init__(
        self,
        func: Callable[..., str],
        name: str = "",
        description: str = "",
        parameters: Optional[List[ToolParameter]] = None,
    ) -> None:
        super().__init__()
        self._func = func
        if name:
            self.name = name
        if description:
            self.description = description
        if parameters is not None:
            self.parameters = parameters

    def execute(self, **kwargs: Any) -> str:
        try:
            return self._func(**kwargs)
        except Exception as e:
            raise ToolExecuteError(f"工具 '{self.name}' 执行失败: {e}") from e


class ToolRegistry:
    """工具注册中心。"""

    def __init__(self) -> None:
        self._tools: Dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"工具 '{tool.name}' 已注册")
        self._tools[tool.name] = tool

    def register_func(self, func: Callable[..., str], name: str = "", description: str = "") -> FunctionTool:
        tool = FunctionTool(func, name=name, description=description)
        self.register(tool)
        return tool

    def get(self, name: str) -> BaseTool:
        tool = self._tools.get(name)
        if tool is None:
            raise KeyError(f"未找到工具 '{name}'")
        return tool

    def list_descriptions(self) -> str:
        lines = [f"- {t.name}: {t.description}" for t in self._tools.values()]
        return "\n".join(lines)

    def execute(self, name: str, **kwargs: Any) -> str:
        return self.get(name).execute(**kwargs)

    async def async_execute(self, name: str, **kwargs: Any) -> str:
        """异步执行单个工具。"""
        tool = self.get(name)
        return await tool.async_execute(**kwargs)

    async def async_execute_all(
        self, calls: List[tuple]
    ) -> List[tuple]:
        """
        并行执行多个工具调用。

        Args:
            calls: [(tool_name, kwargs_dict), ...]

        Returns:
            [(tool_name, result_string), ...] 保持输入顺序。
            若单个工具执行失败，对应位置为 Exception 对象。
        """
        async def _exec_one(name: str, kw: Dict[str, Any]):
            try:
                result = await self.async_execute(name, **kw)
                return (name, result)
            except Exception as e:
                return (name, e)

        return await asyncio.gather(*(_exec_one(name, kw) for name, kw in calls))

    @property
    def all(self) -> Dict[str, BaseTool]:
        return dict(self._tools)


# ── 记忆系统 ──────────────────────────────────────────────────────────────

@dataclass
class MemoryRecord:
    """一条记忆记录。"""
    type: str          # thought / action / observation / reflection / result
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class AgentMemory:
    """
    智能体的记忆模块。
    维护对话历史（messages）和内部轨迹（records）两条线。
    """

    def __init__(self) -> None:
        self.messages: List[Message] = []
        self.records: List[MemoryRecord] = []

    def add_message(self, role: str, content: str, **kwargs: Any) -> None:
        self.messages.append(Message(role=role, content=content, **kwargs))

    def add_record(self, type_: str, content: str, **kwargs: Any) -> None:
        self.records.append(MemoryRecord(type=type_, content=content, metadata=kwargs))

    def get_recent_messages(self, n: int = 10) -> List[Message]:
        return self.messages[-n:]

    def get_trajectory(self, sep: str = "\n---\n") -> str:
        """返回完整执行轨迹（用于提示词注入或调试）。"""
        parts = [f"[{r.type}] {r.content}" for r in self.records]
        return sep.join(parts)

    def clear(self) -> None:
        self.messages.clear()
        self.records.clear()


# ── Agent 配置 ────────────────────────────────────────────────────────────

@dataclass
class AgentConfig:
    """智能体通用配置。"""
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    max_steps: int = 10
    temperature: float = 0.0
    stream: bool = True
    parallel_tools: bool = False


# ── Agent 事件类型（流式输出） ──────────────────────────────────────────────

@dataclass
class AgentEvent:
    """流式事件基类。"""
    type: str = ""


@dataclass
class LLMTokenEvent(AgentEvent):
    """LLM 输出的单个 token。"""
    type: str = "token"
    token: str = ""


@dataclass
class ThoughtEvent(AgentEvent):
    """Agent 的思考/推理内容。"""
    type: str = "thought"
    content: str = ""
    step: int = 0


@dataclass
class ActionEvent(AgentEvent):
    """工具调用动作。"""
    type: str = "action"
    tool_name: str = ""
    tool_input: str = ""
    step: int = 0


@dataclass
class ObservationEvent(AgentEvent):
    """工具执行结果。"""
    type: str = "observation"
    content: str = ""
    tool_name: str = ""
    step: int = 0


@dataclass
class PlanEvent(AgentEvent):
    """规划阶段产出的步骤列表。"""
    type: str = "plan"
    steps: List[str] = field(default_factory=list)


@dataclass
class ReflectionEvent(AgentEvent):
    """反思阶段的反馈内容。"""
    type: str = "reflection"
    feedback: str = ""
    iteration: int = 0


@dataclass
class SubTaskEvent(AgentEvent):
    """子任务派发与结果。"""
    type: str = "subtask"
    agent_name: str = ""
    sub_task: str = ""
    result: str = ""


@dataclass
class FinalResultEvent(AgentEvent):
    """最终结果。"""
    type: str = "finish"
    result: str = ""


# ═══════════════════════════════════════════════════════════════════════
# BaseAgent — 所有智能体的基类
# ═══════════════════════════════════════════════════════════════════════

class BaseAgent(ABC):
    """
    智能体基类。
    子类只需实现 _run_impl()，框架自动处理 LLM 初始化、记忆管理、配置。
    """

    def __init__(
        self,
        llm: Optional[HelloAgentsLLM] = None,
        config: Optional[AgentConfig] = None,
        tool_registry: Optional[ToolRegistry] = None,
    ) -> None:
        self.config = config or AgentConfig()
        self.llm = llm or HelloAgentsLLM(
            model=self.config.model,
            api_key=self.config.api_key,
            base_url=self.config.base_url,
        )
        self.tools = tool_registry or ToolRegistry()
        self.memory = AgentMemory()
        self._step = 0

    def run(self, task: str) -> str:
        """外部入口：运行智能体。"""
        self._step = 0
        self.memory.add_message("user", task)
        self.memory.add_record("task", task)
        result = self._run_impl(task)
        self.memory.add_record("result", result)
        return result

    @abstractmethod
    def _run_impl(self, task: str) -> str:
        """子类实现具体的 Agent 逻辑。"""

    def _llm_call(self, messages: List[Message], **override: Any) -> str:
        """封装一次 LLM 调用。"""
        temperature = override.get("temperature", self.config.temperature)
        stream = override.get("stream", self.config.stream)
        dict_messages = messages_to_dicts(messages)
        response = self.llm.think(messages=dict_messages, temperature=temperature, stream=stream)
        if response is None:
            raise RuntimeError("LLM 调用返回空")
        return response

    def _step_check(self) -> None:
        """递增步骤计数并在超限时抛出。"""
        self._step += 1
        if self._step > self.config.max_steps:
            raise RuntimeError(f"达到最大步骤限制 ({self.config.max_steps})")

    # ── 流式方法 ────────────────────────────────────────────────────────

    def run_stream(self, task: str) -> Iterator[AgentEvent]:
        """流式入口：运行智能体，逐步产出 AgentEvent。"""
        self._step = 0
        self.memory.add_message("user", task)
        self.memory.add_record("task", task)
        for event in self._run_impl_stream(task):
            yield event
        self.memory.add_record("result", "（流式完成）")

    @abstractmethod
    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]:
        """子类实现具体的流式 Agent 逻辑。"""

    def _llm_call_stream(
        self, messages: List[Message], **override: Any,
    ) -> Iterator[AgentEvent]:
        """流式 LLM 调用，逐 token yield LLMTokenEvent。"""
        temperature = override.get("temperature", self.config.temperature)
        dict_messages = messages_to_dicts(messages)

        if hasattr(self.llm, "stream_think"):
            token_stream = self.llm.stream_think(messages=dict_messages, temperature=temperature)
        else:
            # fallback：无 stream_think 时回退到 think() 返回完整文本
            response = self.llm.think(messages=dict_messages, temperature=temperature, stream=False)
            token_stream = iter([response or ""])

        for token in token_stream:
            if token:
                yield LLMTokenEvent(token=token)
