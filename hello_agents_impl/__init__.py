"""
hello_agents_impl — HelloAgents 智能体实现层
=============================================

提供 5 种内置 Agent 模式 + 工厂函数。
同时重新导出框架核心层，方便测试代码在一个 import 中获取所有符号。
"""

# 重新导出框架核心（方便测试代码使用单个 import）
from hello_agents.message import Message, MessageRole, messages_to_dicts
from hello_agents.core import (
    HelloAgentsLLM,
    ProviderType,
    PROVIDER_DEFAULT_URLS,
    _ENV_KEY_MAP,
    _read_env_key,
    _infer_model_id,
    ProviderConfig,
    BaseProvider,
    OpenAICompatibleProvider,
    OpenAIProvider,
    MindScopeProvider,
    DeepSeekProvider,
    ZhipuAIProvider,
    VLLMProvider,
    AnthropicProvider,
    OllamaProvider,
    PROVIDER_CLASS_MAP,
    ProviderFactory,
    ProviderAutoDetector,
    LLMHub,
    ToolExecuteError,
    ToolParameter,
    BaseTool,
    FunctionTool,
    ToolRegistry,
    MemoryRecord,
    AgentMemory,
    AgentConfig,
    AgentEvent,
    LLMTokenEvent,
    ThoughtEvent,
    ActionEvent,
    ObservationEvent,
    PlanEvent,
    ReflectionEvent,
    SubTaskEvent,
    FinalResultEvent,
    BaseAgent,
)

# Agent 实现类
from hello_agents_impl.react_agent import ReActAgent
from hello_agents_impl.plan_solve_agent import PlanAndSolveAgent
from hello_agents_impl.reflection_agent import ReflectionAgent
from hello_agents_impl.orchestrator_agent import OrchestratorAgent
from hello_agents_impl.simple_agent import SimpleAgent
from hello_agents_impl.function_call_agent import FunctionCallAgent

# 工厂函数
from hello_agents_impl.factory import create_agent

# 工具调用链
from hello_agents.tool_chain import (
    ToolChainStep,
    ToolChain,
    ToolChainManager,
    ToolChainExecuteError,
)
