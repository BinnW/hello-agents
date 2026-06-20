"""
hello_agents — HelloAgents 框架核心层
======================================

提供 Provider Layer（多提供商）、Core Layer（工具/记忆/配置/事件）、BaseAgent 基类。
"""

from hello_agents.message import Message, MessageRole, messages_to_dicts
from hello_agents.memory import (
    MemoryType,
    MemoryItem,
    MemorySearchResult,
    MemoryConfig,
    BaseEmbedding,
    BaseMemoryStore,
    BaseMemory,
    HashEmbedding,
    TFIDFEmbedding,
    InMemoryStore,
    SQLiteMemoryStore,
    QdrantVectorStore,
    Neo4jGraphStore,
    WorkingMemory,
    EpisodicMemory,
    SemanticMemory,
    PerceptualMemory,
    MemoryManager,
)

from hello_agents.core import (
    # ── Provider Layer ──
    ProviderType,
    PROVIDER_DEFAULT_URLS,
    _ENV_KEY_MAP,
    _read_env_key,
    _infer_model_id,
    ProviderConfig,
    BaseProvider,
    OpenAICompatibleProvider,
    OpenAIProvider,
    MinimaxProvider,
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
    # ── Core Layer ──
    ToolExecuteError,
    ToolParameter,
    BaseTool,
    FunctionTool,
    ToolRegistry,
    MemoryRecord,
    AgentMemory,
    AgentConfig,
    # ── Event types ──
    AgentEvent,
    LLMTokenEvent,
    ThoughtEvent,
    ActionEvent,
    ObservationEvent,
    PlanEvent,
    ReflectionEvent,
    SubTaskEvent,
    FinalResultEvent,
    # ── BaseAgent ──
    BaseAgent,
    # ── Async helper ──
    _run_async,
)

from hello_agents.tool_chain import (
    ToolChainStep,
    ToolChain,
    ToolChainManager,
    ToolChainExecuteError,
)
