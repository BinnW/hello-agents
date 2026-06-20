# HelloAgents 框架架构文档

> 版本: v0.8.3 | 创建日期: 2026-04-26 | 最后更新: 2026-06-20

---

## 一、架构概览

```
hello-agents/
├── hello_agents/                    # 核心框架包
│   ├── __init__.py                  # 重新导出核心框架符号
│   ├── llm.py                       # HelloAgentsLLM: OpenAI 兼容 LLM 客户端
│   ├── message.py                   # Message / MessageRole / messages_to_dicts
│   ├── core.py                      # Provider Layer + Core Layer + Event Layer + BaseAgent
│   ├── tool_chain.py                # ToolChainStep + ToolChain + ToolChainManager
│   ├── memory/                      # 独立记忆系统
│   │   ├── __init__.py              # 记忆系统公共导出
│   │   ├── schema.py                # MemoryType / MemoryItem / MemoryConfig / MemoryRecord
│   │   ├── base.py                  # BaseMemory / BaseMemoryStore / BaseEmbedding
│   │   ├── embeddings.py            # TFIDFEmbedding 及嵌入扩展点
│   │   ├── stores.py                # InMemoryStore / SQLiteMemoryStore
│   │   ├── vector_stores.py         # QdrantVectorStore
│   │   ├── graph_stores.py          # Neo4jGraphStore
│   │   ├── types.py                 # Working / Episodic / Semantic / Perceptual Memory
│   │   └── manager.py               # MemoryManager / AgentMemory 兼容层
│   └── tools/                       # 内置工具集
│       ├── __init__.py
│       ├── calculator.py            # CalculatorTool
│       ├── memory.py                # MemoryTool
│       └── search.py                # MultiSourceSearchTool
│
├── hello_agents_impl/               # Agent 模式实现层
│   ├── __init__.py                  # 重新导出 Agent 与框架符号
│   ├── factory.py                   # create_agent() 表驱动工厂函数
│   ├── simple_agent.py              # SimpleAgent
│   ├── react_agent.py               # ReActAgent
│   ├── reflection_agent.py          # ReflectionAgent
│   ├── plan_solve_agent.py          # PlanAndSolveAgent
│   ├── orchestrator_agent.py        # OrchestratorAgent
│   └── function_call_agent.py       # FunctionCallAgent
│
├── tests/                           # 测试套件
│   ├── test_core.py
│   ├── test_tool_chain.py
│   ├── test_calculator.py
│   └── test_search.py
│
├── examples/                        # 示例脚本
├── README.md
├── pyproject.toml
├── REQUIREMENTS.md
├── ARCHITECTURE.md
├── TEST.md
└── AGENTS.md
```

### 分层边界

```
hello_agents/llm.py
  └── HelloAgentsLLM
        ↑ 被 OpenAICompatibleProvider 和 BaseAgent 默认构造路径使用

hello_agents/core.py
  ├── Provider Layer
  │   ├── ProviderType / ProviderConfig
  │   ├── BaseProvider / OpenAICompatibleProvider
  │   ├── 8 个 Provider 实现
  │   ├── ProviderFactory / ProviderAutoDetector
  │   └── LLMHub
  ├── Core Layer
  │   ├── ToolParameter / BaseTool / FunctionTool / ToolRegistry
  │   ├── AgentConfig
  │   ├── 从 hello_agents.memory 兼容导出 MemoryRecord / AgentMemory
  │   └── BaseAgent
  └── Event Layer
      └── 9 种 AgentEvent

hello_agents/tool_chain.py
  └── ToolChainStep / ToolChain / ToolChainManager

hello_agents/memory/
  ├── schema.py / base.py
  ├── embeddings.py / stores.py
  ├── vector_stores.py / graph_stores.py
  ├── types.py
  └── manager.py

hello_agents_impl/
  └── 6 种 Agent 模式 + create_agent()
```

### 设计原则

1. **框架层与实现层分离**: `hello_agents` 提供可复用抽象，`hello_agents_impl` 只实现具体 Agent 模式。
2. **依赖注入优先**: `BaseAgent` 支持注入 `llm`、`AgentConfig`、`ToolRegistry`；`create_agent()` 当前按 kwargs 构造 `HelloAgentsLLM` 和 `AgentConfig`。
3. **统一同步入口**: 所有 Agent 都通过 `BaseAgent.run(task) -> str` 对外提供同步执行能力。
4. **事件化流式入口**: 所有 Agent 都提供 `run_stream(task) -> Iterator[AgentEvent]`。其中 ReAct/Simple/Plan/Reflection 可产出 LLM token 事件；FunctionCallAgent 的流式入口主要产出工具调用与结果事件，并不等价于 OpenAI token streaming。
5. **工具能力内聚**: 单个工具由 `BaseTool` 描述，工具集合由 `ToolRegistry` 管理，有序流水线由 `ToolChain` 管理。

---

## 二、组件设计

### 2.1 Message

`hello_agents/message.py` 定义框架内部统一消息格式，并通过 `messages_to_dicts()` 转换为 OpenAI 兼容 dict 列表。

| 字段 | 类型 | 说明 |
|------|------|------|
| role | str | system / user / assistant / tool |
| content | str | 消息内容 |
| name | Optional[str] | 工具名称，常用于 tool 角色 |
| tool_call_id | Optional[str] | OpenAI tool call ID |
| timestamp | float | 创建时间戳 |
| metadata | Dict[str, Any] | 扩展元数据 |

`MessageRole` 枚举限制合法角色；非法角色在 `Message.__post_init__()` 中抛出 `ValueError`。

### 2.2 LLM 客户端与模型中枢

当前仓库存在两条模型调用路径：

| 组件 | 文件 | 职责 |
|------|------|------|
| `HelloAgentsLLM` | `hello_agents/llm.py` | OpenAI 兼容客户端，直接持有 `openai.OpenAI` client |
| `LLMHub` | `hello_agents/core.py` | 多 Provider 中枢，通过 `ProviderFactory` 创建具体 provider |

`BaseAgent` 默认构造 `HelloAgentsLLM`。如果外部显式注入 `LLMHub`，普通 Agent 可通过 `think()` / `stream_think()` 使用它；`FunctionCallAgent` 仅支持 `HelloAgentsLLM` 或 OpenAI 兼容 Provider 包装出的底层 OpenAI client。

注意：`HelloAgentsLLM.think()` 的实现默认偏流式收集；即使传入 `stream=False`，当前实现仍按 chunk 迭代响应对象。架构层应将它视作“OpenAI 兼容基础客户端”，而不是完整的多 Provider 抽象。

### 2.3 Provider Layer

Provider Layer 位于 `hello_agents/core.py`，当前支持 8 种提供商：

```
BaseProvider (ABC)
├── OpenAICompatibleProvider
│   ├── OpenAIProvider        (OPENAI_API_KEY)
│   ├── MinimaxProvider       (MINIMAX_API_KEY)
│   ├── MindScopeProvider     (DASHSCOPE_API_KEY)
│   ├── DeepSeekProvider      (DEEPSEEK_API_KEY)
│   ├── ZhipuAIProvider       (ZHIPUAI_API_KEY)
│   └── VLLMProvider          (VLLM_API_KEY, local default)
├── AnthropicProvider         (ANTHROPIC_API_KEY)
└── OllamaProvider            (local HTTP API)
```

| ProviderType | API 协议 | SDK/客户端 | 默认 base_url |
|--------------|----------|------------|---------------|
| openai | OpenAI | `openai` | `https://api.openai.com/v1` |
| minimax | OpenAI 兼容 | `openai` | `https://api.minimaxi.com/v1` |
| mindscope | OpenAI 兼容 | `openai` | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| deepseek | OpenAI 兼容 | `openai` | `https://api.deepseek.com/v1` |
| zhipuai | OpenAI 兼容 | `openai` | `https://open.bigmodel.cn/api/paas/v4` |
| anthropic | Anthropic 原生 | `anthropic` | 由 SDK 管理 |
| vllm | OpenAI 兼容 | `openai` | `http://localhost:8000/v1` |
| ollama | Ollama 原生 | `requests` | `http://localhost:11434` |

`ProviderAutoDetector.detect()` 的优先级：

1. 显式传入 `provider_type`
2. 按 `_ENV_KEY_MAP` 顺序检测环境变量：`OPENAI_API_KEY`、`MINIMAX_API_KEY`、`DASHSCOPE_API_KEY`、`DEEPSEEK_API_KEY`、`ZHIPUAI_API_KEY`、`ANTHROPIC_API_KEY`、`VLLM_API_KEY`
3. 检测本地 Ollama：`GET http://localhost:11434/api/tags`
4. 均不可用时抛出 `RuntimeError`

### 2.4 工具系统

```
ToolParameter
  ├── name: str
  ├── type: str = "string"
  ├── description: str = ""
  ├── required: bool = False
  └── default: Any = None

BaseTool
  ├── execute(**kwargs) -> str
  ├── async_execute(**kwargs) -> str
  └── to_openai_tool() -> Dict[str, Any]

FunctionTool(BaseTool)
  └── 将普通 callable 包装为工具

ToolRegistry
  ├── register(tool)
  ├── register_func(fn)
  ├── get(name)
  ├── execute(name, **kwargs)
  ├── async_execute(name, **kwargs)
  ├── async_execute_all(calls)
  ├── list_descriptions()
  └── all
```

`BaseTool.async_execute()` 默认使用 `asyncio.to_thread()` 包装同步 `execute()`，子类可覆写为原生异步实现。`ToolRegistry.async_execute_all()` 使用 `asyncio.gather()` 并行执行多个工具调用，并保持输入顺序返回。

`to_openai_tool()` 根据 `ToolParameter` 生成 OpenAI function calling schema；未声明参数时回退到单个 `input: string` 参数。

### 2.5 ToolChain

`hello_agents/tool_chain.py` 提供有序工具流水线能力，用于把多个工具串联成固定流程。

```
ToolChainStep
  ├── tool_name: str
  └── param_mapping: Dict[str, str]

ToolChain
  ├── execute(**initial_kwargs) -> str
  ├── async_execute(**initial_kwargs) -> str
  └── _resolve_params(...)

ToolChainManager
  ├── register(chain)
  ├── get(name)
  ├── execute(name, **initial_kwargs)
  ├── async_execute(name, **initial_kwargs)
  ├── remove(name)
  ├── list_names()
  └── all
```

`param_mapping` 支持以下引用：

| 引用 | 含义 |
|------|------|
| `$input` | 初始输入 kwargs；若存在同名参数则取同名值，否则转为字符串 |
| `$prev` | 前一步工具输出 |
| `$N` | 第 N 步输出，0-indexed |
| 普通字符串 | 作为字面值传入 |

当某一步没有显式 `param_mapping` 时：第一步直接接收初始 kwargs；后续步骤优先把前一步输出传给目标工具的第一个 `ToolParameter`，否则传给默认 `input` 参数。

### 2.6 Memory Layer

RFC-019 将记忆系统从 `hello_agents/core.py` 中拆出为独立包 `hello_agents/memory/`。`core.py` 不再承载具体 Memory 实现，只从独立包重新导出 `MemoryRecord` 和 `AgentMemory`，保证已有 Agent 的 `self.memory.add_message()`、`add_record()`、`get_trajectory()`、`clear()` 调用保持兼容。

#### 2.6.1 基础结构

| 结构 | 文件 | 职责 |
|------|------|------|
| `MemoryType` | `memory/schema.py` | working / episodic / semantic / perceptual 四种记忆类型 |
| `MemoryItem` | `memory/schema.py` | 标准记忆项，包含 id、type、content、session_id、importance、metadata、timestamps、ttl |
| `MemorySearchResult` | `memory/schema.py` | 检索结果，绑定 MemoryItem、score、reason |
| `MemoryConfig` | `memory/schema.py` | TTL、容量、整合阈值、遗忘策略参数 |
| `MemoryRecord` | `memory/schema.py` | Agent 执行轨迹记录，兼容旧版 AgentMemory.records |

#### 2.6.2 抽象接口

| 接口 | 文件 | 职责 |
|------|------|------|
| `BaseMemory` | `memory/base.py` | 单类记忆的 add/search/update/remove/summary/stats/forget 操作 |
| `BaseMemoryStore` | `memory/base.py` | 记忆项持久化接口 |
| `BaseEmbedding` | `memory/base.py` | 文本向量化 / 相似度计算接口 |

首期实现以本地可测为主，默认路径不依赖 Qdrant、Neo4j、DashScope 或网络服务。外部存储和云端嵌入只保留接口扩展点。

#### 2.6.3 默认实现

| 模块 | 默认实现 | 说明 |
|------|----------|------|
| `embeddings.py` | `TFIDFEmbedding` | 轻量 TF-IDF 相关性计算，用作无密钥兜底 |
| `stores.py` | `InMemoryStore` | 默认单测和快速运行后端 |
| `stores.py` | `SQLiteMemoryStore` | 本地结构化持久化后端 |
| `types.py` | `WorkingMemory` | TTL 自动清理，评分结合文本相关性、时间衰减、重要性 |
| `types.py` | `EpisodicMemory` | 面向事件经验，评分结合相关性、时间近因性、重要性 |
| `types.py` | `SemanticMemory` | 面向概念规则，首期用本地图元数据和 TF-IDF 检索模拟结构化知识 |
| `types.py` | `PerceptualMemory` | 记录文本、图像、音频等模态元数据和文件后缀，不解析二进制内容 |

#### 2.6.4 外部后端增强

RFC-020 在 RFC-019 本地记忆系统基础上新增真实外部后端：

| 模块 | 实现 | 职责 |
|------|------|------|
| `vector_stores.py` | `QdrantVectorStore` | 管理 Qdrant collection，支持 upsert/search/delete/health_check |
| `graph_stores.py` | `Neo4jGraphStore` | 管理 Neo4j 节点和关系，支持 upsert/search/delete/health_check |
| `embeddings.py` | `HashEmbedding` | 本地 deterministic 向量输出，用于无云端依赖地实测 Qdrant 流程 |
| `schema.py` | `MemoryConfig` 扩展字段 | 保存 Qdrant / Neo4j 连接配置和 collection 命名 |

本地服务配置：

| 服务 | 配置 |
|------|------|
| Qdrant | `http://localhost:6333`，无 API key |
| Neo4j | `bolt://localhost:7687`，username=`neo4j`，password=`password123`，database=`neo4j` |

Qdrant collection 命名：

| 记忆类型 | Collection |
|----------|------------|
| 情景记忆 | `ha_epi` |
| 语义记忆 | `ha_sem` |
| 感知记忆（预留） | `ha_per` |

Neo4j 图模型：

| 节点/关系 | 用途 |
|-----------|------|
| `(:Memory {id, type, session_id, content, importance})` | 记忆节点 |
| `(:Concept {name})` | 概念节点 |
| `(:Session {id})` | 会话节点 |
| `(Memory)-[:IN_SESSION]->(Session)` | 会话归属 |
| `(Memory)-[:MENTIONS]->(Concept)` | 记忆提到概念 |
| `(Memory)-[:RELATED_TO]->(Memory)` | 记忆之间的关系 |

外部后端启用方式：

1. `MemoryConfig.enable_qdrant=True` 时，`EpisodicMemory` 和 `SemanticMemory` 将内容向量写入 Qdrant。
2. `MemoryConfig.enable_neo4j=True` 时，`SemanticMemory` 将概念、标签和关系元数据写入 Neo4j。
3. 当外部后端未启用时，继续使用 RFC-019 的本地 store + embedding fallback。
4. 集成测试默认要求本地 Docker 服务可用；服务不可用时直接失败，以暴露环境问题。

#### 2.6.5 MemoryManager

`MemoryManager` 位于 `memory/manager.py`，统一调度四类记忆：

```python
class MemoryManager:
    def add(...)
    def search(...)
    def summary(...)
    def stats(...)
    def update(...)
    def remove(...)
    def forget(...)
    def consolidate(...)
```

关键行为：

1. `add()` 根据 `memory_type` 或文件后缀选择目标记忆类型。
2. `search()` 跨类型检索并按 score 排序，支持 session_id、memory_type、top_k、metadata_filter。
3. `forget()` 支持基于重要性、时间和容量的遗忘策略。
4. `consolidate()` 默认将重要性超过 `0.7` 的工作记忆转换为情景记忆。
5. `AgentMemory` 作为兼容层保留 messages 和 records 两条线，并可组合 `MemoryManager` 承接更完整的记忆管理能力。
6. RFC-020 后，`MemoryManager` 可根据 `MemoryConfig` 初始化 Qdrant / Neo4j 外部后端并注入对应记忆类型。

#### 2.6.6 MemoryTool

`hello_agents/tools/memory.py` 提供 `MemoryTool`，采用单工具多 action 设计：

| action | 行为 |
|--------|------|
| `add` | 添加记忆 |
| `search` | 搜索记忆 |
| `summary` | 获取摘要 |
| `stats` | 获取统计信息 |
| `update` | 更新记忆 |
| `remove` | 删除记忆 |
| `forget` | 执行遗忘策略 |
| `consolidate` | 整合工作记忆到长期记忆 |

RAGTool、RAG 检索上下文拼装和完整 RAG 生成链路不属于 RFC-019，本轮不实现。

### 2.7 AgentMemory 兼容层

`AgentMemory` 维护两条数据线：

| 线路 | 类型 | 用途 |
|------|------|------|
| messages | `List[Message]` | 对话上下文 |
| records | `List[MemoryRecord]` | 内部轨迹，如 task / action / observation / result |

`get_trajectory()` 可输出完整轨迹，供调试或提示词注入使用。

### 2.8 BaseAgent

```python
class BaseAgent(ABC):
    def __init__(self, llm=None, config=None, tool_registry=None)

    def run(self, task: str) -> str
    def _run_impl(self, task: str) -> str

    def run_stream(self, task: str) -> Iterator[AgentEvent]
    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]

    def _llm_call(self, messages, **override) -> str
    def _llm_call_stream(self, messages, **override) -> Iterator[AgentEvent]
    def _step_check(self) -> None
```

`run()` 会重置步骤计数、写入 user message 和 task record，再调用子类 `_run_impl()`。`run_stream()` 使用相同生命周期，但由子类 `_run_impl_stream()` 逐步产出 `AgentEvent`。

### 2.9 Event Layer

| 事件类型 | 字段 | 用途 |
|----------|------|------|
| `AgentEvent` | type | 事件基类 |
| `LLMTokenEvent` | token | LLM token 或文本块 |
| `ThoughtEvent` | content, step | 思考/模型回复 |
| `ActionEvent` | tool_name, tool_input, step | 工具调用 |
| `ObservationEvent` | content, tool_name, step | 工具结果 |
| `PlanEvent` | steps | 规划步骤 |
| `ReflectionEvent` | feedback, iteration | 反思反馈 |
| `SubTaskEvent` | agent_name, sub_task, result | 子任务执行结果 |
| `FinalResultEvent` | result | 最终结果 |

典型 ReAct 流程：

```
LLMTokenEvent* -> ThoughtEvent -> ActionEvent -> ObservationEvent -> ... -> FinalResultEvent
```

FunctionCallAgent 的事件流更接近：

```
ActionEvent* -> ObservationEvent* -> ThoughtEvent -> FinalResultEvent
```

### 2.10 六种 Agent 模式

| 模式 | 适用场景 | 核心循环 |
|------|----------|----------|
| `SimpleAgent` | 通用对话、快速原型 | 自由对话，可选 `Tool: Name[input]` 文本工具调用 |
| `ReActAgent` | 多步推理和工具使用 | Thought -> Action -> Observation -> Finish |
| `PlanAndSolveAgent` | 复杂任务分解 | Planner 生成计划 -> Executor 逐步执行 |
| `ReflectionAgent` | 代码生成、写作优化 | 生成 -> 反思 -> 优化 -> 迭代 |
| `OrchestratorAgent` | 多智能体协作 | 协调者生成 JSON 调度计划 -> 子 Agent 顺序执行 -> 汇总 |
| `FunctionCallAgent` | 可靠工具调用 | OpenAI native function calling -> 工具结果回填 -> 最终回答 |

#### Agent 模式对比

| 特性 | FunctionCallAgent | SimpleAgent | ReActAgent | PlanAndSolveAgent | ReflectionAgent | OrchestratorAgent |
|------|-------------------|-------------|------------|-------------------|-----------------|-------------------|
| 格式约束 | 模型 tool_calls | 自由对话 | Thought/Action | Python list 计划 | 生成/反思/优化 | JSON 调度计划 |
| 工具调用 | OpenAI native | `Tool: Name[input]` | `Action: Name[input]` | 无 | 无 | 子 Agent 调用 |
| 调用可靠性 | 高 | 中 | 中 | 不涉及 | 不涉及 | 依赖 JSON 计划 |
| 流式特点 | 事件化工具流程 | token + 事件 | token + 事件 | token + 计划事件 | token + 反思事件 | 计划 + 子任务事件 |
| 可扩展钩子 | tool schemas / content / args / types | prompt / parse / execute | parse_action | 计划解析 | 迭代提示词 | plan parsing / sub_agents |

### 2.11 FunctionCallAgent

`FunctionCallAgent` 直接调用底层 OpenAI-compatible client 的 `chat.completions.create(..., tools=...)`，让模型返回结构化 `tool_calls`。

核心方法：

```python
def _build_tool_schemas() -> List[Dict[str, Any]]
def _extract_message_content(message) -> str
def _parse_function_call_arguments(arguments) -> Dict[str, Any]
def _convert_parameter_types(params) -> Dict[str, Any]
def _get_openai_client() -> tuple[Any, str]
def _execute_tool_calls_parallel(tool_calls) -> List[tuple]
```

当 `AgentConfig.parallel_tools=True` 且同轮存在多个 tool call 时，FunctionCallAgent 会通过 `ToolRegistry.async_execute_all()` 并行执行工具。

### 2.12 工厂函数

`hello_agents_impl/factory.py` 使用 `_AgentPattern` 注册表创建 6 种 Agent：

```python
_AGENT_PATTERNS = {
    "function_call": _AgentPattern(cls=FunctionCallAgent, param_defaults={"max_turns": 5, "system_prompt": ""}),
    "simple": _AgentPattern(cls=SimpleAgent, param_defaults={"max_turns": 5, "system_prompt": ""}),
    "react": _AgentPattern(cls=ReActAgent),
    "plan_solve": _AgentPattern(cls=PlanAndSolveAgent),
    "reflection": _AgentPattern(cls=ReflectionAgent, param_defaults={"max_iterations": 3}),
    "orchestrator": _AgentPattern(cls=OrchestratorAgent),
}
```

```python
def create_agent(
    pattern: str,
    tools: Optional[List[BaseTool]] = None,
    sub_agents: Optional[Dict[str, BaseAgent]] = None,
    **kwargs,
) -> BaseAgent
```

当前工厂函数会从 kwargs 中抽取 `AgentConfig` 字段构造配置，并从 `model/api_key/base_url` 构造 `HelloAgentsLLM`。这意味着 `BaseAgent` 支持外部 LLM 注入，但 `create_agent()` 当前未暴露 `llm` 参数。

---

## 三、历史路径说明

v0.8.0 目录重组后，历史文档和变更记录中的旧路径已迁移：

| 历史路径 | 当前路径 |
|----------|----------|
| `hello_agents_framework/helloagents.py` | `hello_agents/core.py` |
| `hello_agents_framework/tool_chain.py` | `hello_agents/tool_chain.py` |
| `hello_agents_framework/__init__.py` | `hello_agents/__init__.py` |
| `hello_agents_test/` | `tests/` |
| `tools/my_calculator_tool.py` | `hello_agents/tools/calculator.py` |
| `tools/my_search_tool.py` | `hello_agents/tools/search.py` |
| `HELLOAGENTS_ARCHITECTURE.md` | `ARCHITECTURE.md` |
| `HELLOAGENTS_TEST.md` | `TEST.md` |

---

## 四、代码变更记录

### 2026-06-20 — v0.8.3 RFC-020 Qdrant 与 Neo4j 记忆后端设计

**设计内容:**

1. 新增 `QdrantVectorStore`，用于真实向量写入、检索和删除。
2. 新增 `Neo4jGraphStore`，用于真实图节点、概念和关系写入、查询和删除。
3. 新增本地 deterministic `HashEmbedding`，用于无云端 embedding 依赖地实测 Qdrant 流程。
4. 改造 `EpisodicMemory` 为 SQLite/内存文档存储 + Qdrant 向量检索混合模式。
5. 改造 `SemanticMemory` 为 Qdrant 向量检索 + Neo4j 图关系查询混合模式。
6. 集成测试连接 `http://localhost:6333` 和 `bolt://localhost:7687`，默认服务不可用时失败。

### 2026-06-20 — v0.8.2 RFC-019 记忆系统设计

**设计内容:**

1. 新增独立包 `hello_agents/memory/`，承载 Memory schema、抽象接口、嵌入、存储、四类记忆和管理器。
2. `core.py` 中 Memory 具体实现迁移到独立包，保留兼容导出。
3. 首期以本地可测实现为主，默认使用 `InMemoryStore`、`SQLiteMemoryStore` 和 `TFIDFEmbedding`。
4. 新增 `MemoryTool`，采用单工具多 action 形式。
5. RAG 相关工具和生成链路放入下一需求，不在 RFC-019 实现。

### 2026-06-06 — 架构文档校准

**调整内容:**

1. 修正目录树缩进，明确 `Provider Layer / Core Layer / Event Layer` 属于 `core.py`，`tool_chain.py` 是独立模块。
2. Provider 数量从 7 个更新为 8 个，补充 `MinimaxProvider`、`MINIMAX_API_KEY`、`VLLM_API_KEY`。
3. 补充 `HelloAgentsLLM` 与 `LLMHub` 的边界说明。
4. 补充异步工具、ToolChain、FunctionCallAgent 并行工具调用说明。
5. Agent 对比表补齐 `OrchestratorAgent`。
6. 标注历史路径与当前路径的迁移关系。

### 2026-06-06 — v0.8.1 安装问题修复 + README 更新

**修复内容:**

- 修复 `ModuleNotFoundError: No module named 'hello_agents.message'`，由 PyPI 同名包 `hello-agents==0.1.1` 冲突引起。
- 解决方式: `pip uninstall hello-agents -y && pip install -e "."`，确保只有本项目 v0.8.1 存在于 venv。
- README 新增版本号、表驱动工厂、可编辑安装说明。

### 2026-05-31 — v0.8.1 工厂函数表驱动重构

**修改文件:**

- `hello_agents_impl/factory.py`
- `pyproject.toml`
- `REQUIREMENTS.md`
- `ARCHITECTURE.md`

**重构内容:**

1. 新增 `_AgentPattern` dataclass。
2. `_AGENT_PATTERNS` 字典注册 6 种 Agent 模式。
3. 参数默认值集中管理。
4. 错误消息中的可用模式列表由 `_AGENT_PATTERNS.keys()` 自动生成。
5. 新增 Agent 模式只需添加 `_AgentPattern` 注册项。

### 2026-05-28 — v0.8.0 目录重组

**目录重组:**

- `hello_agents_framework/` -> `hello_agents/`
- `helloagents.py` -> `core.py`
- `basic_llm.py` -> `hello_agents/llm.py`
- `tools/` -> `hello_agents/tools/`
- `hello_agents_test/` -> `tests/`
- 示例脚本移至 `examples/`
- 文档重命名为 `ARCHITECTURE.md` 和 `TEST.md`

**新增文件:**

- `pyproject.toml`
- `README.md`

### 2026-05-25 — v0.7.0 RFC-018 工具调用链及异步工具调用框架

**当前实现位置:**

- `hello_agents/tool_chain.py`
- `hello_agents/core.py`
- `hello_agents_impl/function_call_agent.py`
- `tests/test_tool_chain.py`
- `tests/test_core.py`

**实现内容:**

1. `ToolChainStep` + `ToolChain` 支持 `$input` / `$prev` / `$N` 引用。
2. `ToolChainManager` 管理多个调用链。
3. `BaseTool.async_execute()` 使用 `asyncio.to_thread()` 包装同步工具。
4. `ToolRegistry.async_execute_all()` 使用 `asyncio.gather()` 并行执行工具。
5. `FunctionCallAgent` 支持 `parallel_tools=True`。
6. `_run_async()` 处理嵌套事件循环。

### 2026-05-24 — v0.6.0 RFC-016 / RFC-017 内置工具

**当前实现位置:**

- `hello_agents/tools/calculator.py`
- `hello_agents/tools/search.py`
- `tests/test_calculator.py`
- `tests/test_search.py`

**实现内容:**

1. `CalculatorTool` 支持安全数学表达式求值。
2. `MultiSourceSearchTool` 聚合 Tavily 和 SerpAPI，并提供降级策略。
3. 两个工具均通过 `ToolParameter` 描述 schema，可被 FunctionCallAgent 直接转成 OpenAI tools。

### 2026-05-10 — v0.4.0 RFC-014 FunctionCallAgent

**当前实现位置:**

- `hello_agents_impl/function_call_agent.py`
- `hello_agents_impl/factory.py`
- `tests/test_core.py`

**实现内容:**

1. 基于 OpenAI native function calling。
2. 支持 `HelloAgentsLLM` 和 OpenAI 兼容 `LLMHub` provider。
3. 支持同步入口与事件化流式入口。
4. 支持顺序和并行工具执行。

### 2026-05-06 — v0.3.0 RFC-013 SimpleAgent + 模块拆分

**当前实现位置:**

- `hello_agents_impl/simple_agent.py`
- `hello_agents_impl/factory.py`
- `tests/test_core.py`

**实现内容:**

1. SimpleAgent 支持自由对话和可选文本工具调用。
2. 提供 `chat()`、`chat_stream()`、`use_tool()` 三个便利方法。
3. 提供 prompt 构建、工具解析、工具执行三个可覆写钩子。

### 2026-05-04 — v0.2.1 RFC-012 Streaming 输出支持

**当前实现位置:**

- `hello_agents/llm.py`
- `hello_agents/core.py`
- `hello_agents_impl/*.py`
- `tests/test_core.py`

**实现内容:**

1. 9 种事件类型。
2. `BaseAgent.run_stream()` 和 `_llm_call_stream()`。
3. 各 Agent 模式实现 `_run_impl_stream()`。
4. `LLMHub.stream_think()` 委托 provider 的 `chat_stream()`。
