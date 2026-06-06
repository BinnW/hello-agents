# HelloAgents 框架架构文档

> 版本: v0.8.1 | 创建日期: 2026-04-26 | 最后更新: 2026-06-06

---

## 一、架构概览

```
hello-agents/
├── hello_agents/                      ← 核心框架层
│   ├── __init__.py                  # 重新导出核心符号
│   ├── llm.py                       # HelloAgentsLLM — OpenAI 兼容 LLM 客户端
│   ├── message.py                   # Message 统一消息格式 (68 行)
│   ├── core.py                      # Provider Layer + Core Layer + Events (790 行)
│   ├── tool_chain.py                # 工具调用链 ToolChain + ToolChainManager (246 行)
│   │   ├── Provider Layer           # 多提供商系统
│   │   │   ├── ProviderType         — 7 种提供商标识
│   │   │   ├── ProviderConfig       — 统一配置结构
│   │   │   ├── BaseProvider         — 提供商标配抽象 (ABC)
│   │   │   ├── OpenAICompatibleProvider — OpenAI 协议共享基类
│   │   │   │   ├── OpenAIProvider
│   │   │   │   ├── MindScopeProvider
│   │   │   │   ├── DeepSeekProvider
│   │   │   │   ├── ZhipuAIProvider
│   │   │   │   └── VLLMProvider
│   │   │   ├── AnthropicProvider    — Anthropic SDK 独立实现
│   │   │   ├── OllamaProvider       — Ollama HTTP 独立实现
│   │   │   ├── ProviderFactory      — 工厂模式创建
│   │   │   ├── ProviderAutoDetector — 三级优先级自动检测
│   │   │   └── LLMHub               — 对外统一中枢入口
│   │   │
│   │   ├── Core Layer               # 核心抽象层
│   │   │   ├── BaseTool             — 工具基类 (ABC)
│   │   │   ├── FunctionTool         — 函数包装工具
│   │   │   ├── ToolRegistry         — 工具注册中心
│   │   │   ├── AgentMemory          — 记忆模块
│   │   │   ├── MemoryRecord         — 记忆记录
│   │   │   ├── AgentConfig          — 配置数据类
│   │   │   └── BaseAgent            — 智能体基类 (ABC)
│   │   │
│   │   └── Event Layer              # 流式事件系统 (v0.3.0)
│   │       ├── AgentEvent           — 事件基类
│   │       ├── LLMTokenEvent        — Token 流
│   │       ├── ThoughtEvent         — 思考内容
│   │       ├── ActionEvent          — 工具调用
│   │       ├── ObservationEvent     — 工具结果
│   │       ├── PlanEvent            — 规划步骤
│   │       ├── ReflectionEvent      — 反思反馈
│   │       ├── SubTaskEvent         — 子任务
│   │       └── FinalResultEvent     — 最终结果
│   │
│   └── tools/                       ← 内置工具集 (v0.8.0 并入框架)
│       ├── __init__.py
│       ├── calculator.py            # 数学计算工具 CalculatorTool
│       └── search.py                # 多源搜索工具 MultiSourceSearchTool
│
├── hello_agents_impl/              ← Agent 模式实现层
│   ├── __init__.py                  # 重新导出所有 Agent + 框架符号
│   ├── factory.py                   # create_agent() 表驱动工厂函数 (116 行)
│   ├── react_agent.py               # ReActAgent (134 行)
│   ├── plan_solve_agent.py          # PlanAndSolveAgent (108 行)
│   ├── reflection_agent.py          # ReflectionAgent (107 行)
│   ├── orchestrator_agent.py        # OrchestratorAgent (136 行)
│   ├── simple_agent.py              # SimpleAgent (179 行)  ← v0.3.0
│   └── function_call_agent.py       # FunctionCallAgent (311 行) ← v0.4.0
│
├── tests/                           ← 测试
│   ├── __init__.py
│   ├── test_core.py                # 65 条自测用例
│   ├── test_tool_chain.py          # 22 条工具调用链测试
│   ├── test_calculator.py          # 17 条数学计算工具测试
│   └── test_search.py              # 10 条多源搜索工具测试
│
├── examples/                        ← 示例脚本
│   ├── hello_agents_ins.py
│   ├── autogen_ins.py
│   ├── langgraph_prac.py
│   └── lg_prac.py
│
├── README.md
├── pyproject.toml
├── REQUIREMENTS.md
├── ARCHITECTURE.md                # 本文档
├── TEST.md
└── AGENTS.md
```

### 设计原则

1. **分层清晰**: Framework 层提供可复用的抽象，Impl 层基于抽象实现具体 Agent 模式
2. **依赖注入**: LLM、ToolRegistry、AgentConfig 均可从外部注入
3. **单一入口**: `BaseAgent.run(task) → str` 是所有 Agent 的统一同步入口
4. **双模式运行**: 每种 Agent 同时提供 `_run_impl()` (返回 str) 和 `_run_impl_stream()` (yield AgentEvent)
5. **Pythonic**: 使用 dataclass、ABC、Iterator 等 Python 特性

### 依赖关系

```
HelloAgentsLLM (hello_agents/llm.py)
      ↑
hello_agents/core.py
  ├── message.py (独立模块，被 core.py re-export)
  ├── Provider Layer (LLMHub → 7 个 Provider)
  ├── Core Layer (Tool/Registry/Memory/Config/BaseAgent)
  └── Event Layer (9 种 AgentEvent)
      ↑
hello_agents_impl/ (6 种 Agent 模式 + factory)
      ↑
外部使用者 (import hello_agents_impl)
```

---

## 二、组件设计

### 2.1 Message (`@dataclass`) — 独立模块 `message.py`

统一消息格式，屏蔽 OpenAI API 格式差异。提供 `messages_to_dicts()` 桥接到 API 所需的 dict 格式。

| 字段 | 类型 | 说明 |
|------|------|------|
| role | str | system / user / assistant / tool |
| content | str | 消息内容 |
| name | Optional[str] | 工具名称（tool 角色使用） |
| tool_call_id | Optional[str] | 工具调用 ID（OpenAI 兼容） |
| timestamp | float | 创建时间戳（自动） |
| metadata | Dict[str, Any] | 附加元数据 |

`MessageRole` 枚举限制四种合法角色，非法角色在构造时抛出 `ValueError`。

### 2.2 工具系统

```
ToolParameter (@dataclass)          ← v0.5.0
  ├── name: str
  ├── type: str = "string"
  ├── description: str = ""
  ├── required: bool = False
  └── default: Any = None

BaseTool (ABC)
  ├── name: str
  ├── description: str
  ├── parameters: List[ToolParameter]  ← v0.5.0
  ├── execute(**kwargs) → str
  └── to_openai_tool() → Dict         ← v0.5.0 补全实现

FunctionTool(BaseTool)
  ├── 包装普通函数 callable
  └── 支持传入 ToolParameter 列表     ← v0.5.0

ToolRegistry
  ├── register(tool) / register_func(fn)
  ├── get(name) → BaseTool
  ├── execute(name, **kwargs) → str
  └── list_descriptions() → str
```

每个工具是独立对象，通过 ToolRegistry 统一管理。异常统一包装为 `ToolExecuteError`。

`to_openai_tool()` 在定义了 `parameters` 时生成精确的 JSON Schema（含类型、描述、必填、默认值），否则回退到默认 `input: string` 单一参数 schema。

### 2.3 AgentMemory

维护两条数据线：

| 线路 | 类型 | 用途 |
|------|------|------|
| messages | `List[Message]` | 对话上下文 |
| records | `List[MemoryRecord]` | 内部轨迹（思考/行动/观察） |

提供 `get_trajectory()` 输出完整执行轨迹，便于提示词注入和调试。

### 2.4 BaseAgent

```python
class BaseAgent(ABC):
    # 构造
    def __init__(self, llm=None, config=None, tool_registry=None)

    # 同步入口
    def run(self, task: str) -> str              # 统一入口，重置步骤+写入 memory
    def _run_impl(self, task: str) -> str        # 子类实现具体逻辑

    # 流式入口 (v0.3.0)
    def run_stream(self, task: str) -> Iterator[AgentEvent]
    def _run_impl_stream(self, task: str) -> Iterator[AgentEvent]

    # 内部辅助
    def _llm_call(self, messages) -> str          # 封装 LLM 调用
    def _llm_call_stream(self, messages) -> Iterator[AgentEvent]  # 流式 LLM 调用
    def _step_check(self) -> None                 # 步骤递增 + 超限检查
```

### 2.5 流式事件系统 (v0.3.0)

9 种事件类型，覆盖 Agent 执行全流程：

| 事件类型 | 字段 | 用途 |
|---------|------|------|
| `AgentEvent` | type | 事件基类 |
| `LLMTokenEvent` | token | LLM 单个 token |
| `ThoughtEvent` | content, step | 思考/推理 |
| `ActionEvent` | tool_name, tool_input, step | 工具调用 |
| `ObservationEvent` | content, tool_name, step | 工具结果 |
| `PlanEvent` | steps | 规划步骤列表 |
| `ReflectionEvent` | feedback, iteration | 反思反馈 |
| `SubTaskEvent` | agent_name, sub_task, result | 子任务 |
| `FinalResultEvent` | result | 最终结果 |

事件流示例（ReActAgent）：
```
LLMTokenEvent* → ThoughtEvent → ActionEvent → ObservationEvent → ... → FinalResultEvent
```

### 2.6 六种 Agent 模式

| 模式 | 适用场景 | 核心循环 | 新增版本 |
|------|---------|---------|----------|
| ReActAgent | 需要工具调用的多步推理 | Thought → Action → Observation → ... → Finish | v0.1.0 |
| PlanAndSolveAgent | 复杂任务分解执行 | Planner 分解 → Executor 逐步执行 | v0.1.0 |
| ReflectionAgent | 代码生成、写作等需自省 | 生成 → 反思 → 优化 → 迭代 | v0.1.0 |
| OrchestratorAgent | 多角色协作 | 拆解 → 分派子Agent → 汇总 | v0.1.0 |
| SimpleAgent | 通用对话、快速原型 | 自由对话 + 可选工具（文本解析） | v0.3.0 |
| FunctionCallAgent | 需要可靠工具调用 | 自由对话 + OpenAI 原生 function calling | v0.4.0 |

#### Agent 模式对比

| 特性 | FunctionCallAgent | SimpleAgent | ReActAgent | PlanAndSolveAgent | ReflectionAgent |
|------|-------------------|-------------|------------|-------------------|-----------------|
| 格式约束 | 无（模型自动） | 无（自由对话） | 严格（Thought/Action） | 计划/执行阶段 | 生成/反思/优化 |
| 工具调用 | OpenAI native function calling | `Tool: Name[input]` | `Action: Name[input]` | 无 | 无 |
| 工具调用可靠性 | 高（结构化 JSON） | 中（依赖 LLM 格式遵循） | 中（依赖 LLM 格式遵循） | — | — |
| 便利方法 | — | chat / chat_stream / use_tool | — | — | — |
| 可扩展钩子 | 4 (tool schemas/content/args/types) | 3 (prompt/parse/execute) | 1 (parse_action) | 0 | 0 |

#### FunctionCallAgent (v0.4.0)

基于 OpenAI 原生 function calling 机制。通过 `_call_with_tools()` 直接调用 OpenAI API 传入 tools 参数，模型返回 `tool_calls`（结构化 JSON），省去文本解析环节。

```python
class FunctionCallAgent(BaseAgent):
    # RFC-014 核心方法
    def _build_tool_schemas()            # 工具 → OpenAI function schema
    def _extract_message_content(msg)    # 安全提取 content
    def _parse_function_call_arguments() # JSON → dict
    def _convert_parameter_types()      # str → int/float/bool
```

### 2.7 Provider Layer (多提供商系统)

#### 类继承关系

```
BaseProvider (ABC)
├── OpenAICompatibleProvider  ← 复用 openai SDK
│   ├── OpenAIProvider        (env: OPENAI_API_KEY)
│   ├── MindScopeProvider     (env: DASHSCOPE_API_KEY)
│   ├── DeepSeekProvider      (env: DEEPSEEK_API_KEY)
│   ├── ZhipuAIProvider       (env: ZHIPUAI_API_KEY)
│   └── VLLMProvider          (local: http://localhost:8000/v1)
├── AnthropicProvider         ← 使用 anthropic SDK
└── OllamaProvider            ← 使用 requests HTTP 直连
```

#### 产品差异矩阵

| 提供商 | API 协议 | SDK/客户端 | 默认 base_url |
|--------|---------|-----------|---------------|
| OpenAI | OpenAI | `openai` | `https://api.openai.com/v1` |
| MindScope | OpenAI 兼容 | `openai` | `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| DeepSeek | OpenAI 兼容 | `openai` | `https://api.deepseek.com/v1` |
| 智谱AI | OpenAI 兼容 | `openai` | `https://open.bigmodel.cn/api/paas/v4` |
| Anthropic | Anthropic 原生 | `anthropic` | — |
| VLLM | OpenAI 兼容 | `openai` | `http://localhost:8000/v1` |
| Ollama | Ollama 原生 | `requests` | `http://localhost:11434` |

#### ProviderAutoDetector 优先级

1. 显式传入 `provider_type` — 直接使用
2. 检测专属环境变量 `*_API_KEY` — 按序：OPENAI → DASHSCOPE → DEEPSEEK → ZHIPUAI → ANTHROPIC
3. 检测本地 Ollama 服务 — `GET http://localhost:11434/api/tags`
4. 以上均无 — 抛出 `RuntimeError`

### 2.8 工厂函数 (表驱动, v0.8.1 重构)

使用 `_AgentPattern` dataclass 注册表 + `_AGENT_PATTERNS` 字典替代 if/elif 链。新增 Agent 模式只需在表中添加一行：

```
_AGENT_PATTERNS = {
    "function_call": _AgentPattern(cls=FunctionCallAgent, param_defaults={"max_turns": 5, "system_prompt": ""}),
    "simple":       _AgentPattern(cls=SimpleAgent,       param_defaults={"max_turns": 5, "system_prompt": ""}),
    "react":        _AgentPattern(cls=ReActAgent),
    "plan_solve":   _AgentPattern(cls=PlanAndSolveAgent),
    "reflection":   _AgentPattern(cls=ReflectionAgent,    param_defaults={"max_iterations": 3}),
    "orchestrator": _AgentPattern(cls=OrchestratorAgent),
}
```

create_agent() 统一逻辑：匹配 pattern → 合并参数默认值 + 用户 kwargs 覆盖 → 构造 Agent 实例。可用模式列表由 `_AGENT_PATTERNS.keys()` 自动生成。

```python
def create_agent(
    pattern: str,   # function_call / simple / react / plan_solve / reflection / orchestrator
    tools: Optional[List[BaseTool]] = None,
    sub_agents: Optional[Dict[str, BaseAgent]] = None,
    **kwargs,
) -> BaseAgent
```

---

## 三、代码变更记录

### 2026-06-06 — v0.8.1 安装问题修复 + README 更新

**修复内容:**

- 修复 `ModuleNotFoundError: No module named 'hello_agents.message'` — 由 PyPI 同名包 `hello-agents==0.1.1` (jjyaoao) 冲突引起
- 解决方式: `pip uninstall hello-agents -y && pip install -e "."` 确保只有本项目 v0.8.1 存在于 venv
- README 新增版本号、表驱动工厂、可编辑安装说明

---

### 2026-05-31 — v0.8.1 工厂函数表驱动重构

**修改文件:**
- `hello_agents_impl/factory.py` — if/elif 链 → `_AGENT_PATTERNS` 表驱动（+57 / -21 行）
- `pyproject.toml` — 版本号 0.8.0 → 0.8.1
- `REQUIREMENTS.md` — RFC-009 表驱动设计说明
- `ARCHITECTURE.md` — 本文档 2.8 章节 + 变更记录

**重构内容:**
1. 新增 `_AgentPattern` dataclass（cls + param_defaults）
2. `_AGENT_PATTERNS` 字典注册 6 种 Agent 模式，O(1) 查表替代 O(n) if/elif
3. 参数默认值集中管理，`for key in entry.param_defaults` 统一覆盖
4. 错误消息中的可用模式列表由 `_AGENT_PATTERNS.keys()` 自动生成
5. 新增 Agent 模式只需在表中添加一行，无需修改 create_agent() 逻辑

**测试: 全部 114 条通过**

---

### 2026-05-28 — v0.8.0 目录重组：GitHub 基线

**目录重组:**
- `hello_agents_framework/` → `hello_agents/`（包名简化）
- `helloagents.py` → `core.py`（避免与包名冗余）
- `basic_llm.py` → `hello_agents/llm.py`（集成到框架包内，使用 01-basic-prac 规范版本）
- `tools/` → `hello_agents/tools/`（内置工具并入框架包）
- `hello_agents_test/` → `tests/`（统一测试目录）
- 示例脚本移至 `examples/`（autogen_ins.py, langgraph_prac.py, lg_prac.py）
- 文档重命名：`HELLOAGENTS_ARCHITECTURE.md` → `ARCHITECTURE.md`，`HELLOAGENTS_TEST.md` → `TEST.md`

**新增文件:**
- `pyproject.toml` — 包元数据与依赖声明
- `README.md` — 项目概述

**所有 114 条测试通过**

---

### 2026-05-24 — v0.6.0 RFC-016 数学计算工具

**新增文件:**
- `tools/__init__.py` — 工具包初始化
- `tools/my_calculator_tool.py` — CalculatorTool 类 (~130 行)
- `tools/test_calculator_tool.py` — 独立测试文件 (17 条用例)

**实现内容:**
1. `CalculatorTool` 继承 `BaseTool` + `ToolParameter`，定义 `expression` 参数
2. 安全表达式评估：受限命名空间 `{"__builtins__": {}}` + `_SAFE_NAMESPACE`
3. 支持基本运算、18 个数学函数、3 个数学常数
4. 通过 `ToolRegistry` 注册，通过 `FunctionCallAgent` 以 function call 形式调用

**测试: 17 条用例全通过**

---

### 2026-05-24 — v0.6.0 RFC-017 多源搜索工具

**新增文件:**
- `tools/my_search_tool.py` — MultiSourceSearchTool 类 (~252 行)
- `tools/test_search_tool.py` — 独立测试文件 (10 条用例)

**修改文件:**
- `tools/__init__.py` — 导出 MultiSourceSearchTool
- `REQUIREMENTS.md` — RFC-017 状态更新
- `HELLOAGENTS_ARCHITECTURE.md` — 本文档更新

**实现内容:**
1. `MultiSourceSearchTool` 继承 `BaseTool` + `ToolParameter`，定义 `query` 和 `max_results` 参数
2. 聚合 Tavily 和 SerpAPI 两个搜索源，带自动降级机制（Tavily → SerpAPI）
3. 统一输出格式：搜索查询 + 搜索时间(UTC) + 数据来源 + 结果列表(标题/链接/摘要)
4. SerpAPI 智能提取：answer_box / knowledge_graph 优先，再取有机搜索结果
5. 通过 `ToolRegistry` 注册，通过 `FunctionCallAgent` 以 function call 形式调用

**测试: 10 条用例全通过**

---

### 2026-05-25 — v0.7.0 RFC-018 工具调用链及异步工具调用框架

**新增文件:**
- `hello_agents_framework/tool_chain.py` — ToolChainStep, ToolChain, ToolChainManager 类 (~246 行)
- `hello_agents_test/test_tool_chain.py` — 独立测试文件 (22 条用例)

**修改文件:**
- `hello_agents_framework/helloagents.py` — 新增 BaseTool.async_execute(), ToolRegistry.async_execute/async_execute_all(), _run_async(), AgentConfig.parallel_tools
- `hello_agents_framework/__init__.py` — 导出 ToolChainStep, ToolChain, ToolChainManager, ToolChainExecuteError, _run_async
- `hello_agents_impl/__init__.py` — 重新导出 ToolChain 相关类
- `hello_agents_impl/function_call_agent.py` — 新增 _execute_tool_calls_parallel()，_run_impl/_run_impl_stream 并行分支
- `hello_agents_test/helloagents_test.py` — 新增 4 条并行执行测试 (总计 65 条)
- `REQUIREMENTS.md` — RFC-018 状态更新
- `HELLOAGENTS_ARCHITECTURE.md` — 本文档更新

**实现内容:**
1. `ToolChainStep` dataclass + `ToolChain` 类：有序工具序列，支持 `$input` / `$prev` / `$N` 引用语法
2. `ToolChainManager` 使用字典 `{name: ToolChain}` 管理多个调用链
3. `BaseTool.async_execute()` 使用 asyncio.to_thread 包装同步 execute()
4. `ToolRegistry.async_execute_all()` 使用 asyncio.gather 并行执行多个工具
5. `FunctionCallAgent` 支持 parallel_tools=True 时并行执行多个 tool_calls
6. `_run_async()` 安全运行协程，处理嵌套事件循环

**测试: 22 + 4 = 26 条新用例全通过，原有 61 条全通过 (总计 87 条)**

---

### 2026-05-24 — v0.5.0 RFC-015 工具基类及注册机制增强

**修改文件:**
- `hello_agents_framework/helloagents.py` — 新增 ToolParameter 数据类，BaseTool.to_openai_tool() 补全实现，FunctionTool 支持 parameters 参数
- `hello_agents_framework/__init__.py` — 导出 ToolParameter
- `hello_agents_impl/__init__.py` — 导出 ToolParameter
- `hello_agents_impl/function_call_agent.py` — _build_tool_schemas() 集成 to_openai_tool()
- `hello_agents_test/helloagents_test.py` — 新增 6 条测试用例
- `REQUIREMENTS.md` — RFC-015 状态更新
- `HELLOAGENTS_ARCHITECTURE.md` — 本文档更新

**实现内容:**
1. `ToolParameter` 数据类：name, type, description, required, default 五个字段
2. `BaseTool.parameters` 类属性，支持 List[ToolParameter]
3. `to_openai_tool()` 完整实现：有 parameters 生成精确 JSON Schema，无 parameters 回退默认 input:string
4. `FunctionTool` 构造器新增 `parameters` 参数
5. `FunctionCallAgent._build_tool_schemas()` 优先调用 `to_openai_tool()`

**测试: 61 条用例全通过**

---

### 2026-05-10 — v0.4.0 RFC-014 FunctionCallAgent

**新增文件:**
- `hello_agents_impl/function_call_agent.py` — FunctionCallAgent 类 (311 行)

**修改文件:**
- `hello_agents_impl/__init__.py` — 导出 FunctionCallAgent
- `hello_agents_impl/factory.py` — 新增 `create_agent('function_call')`
- `hello_agents_test/helloagents_test.py` — 新增 11 条测试 + Mock 辅助类
- `REQUIREMENTS.md` — RFC-014 状态更新
- `HELLOAGENTS_ARCHITECTURE.md` — 本文档更新

**实现内容:**
1. 四个 RFC-014 核心方法: `_build_tool_schemas`, `_extract_message_content`, `_parse_function_call_arguments`, `_convert_parameter_types`
2. 通过 `_get_openai_client()` 支持 HelloAgentsLLM 和 LLMHub 两种 LLM 注入
3. `_call_with_tools()` 直接调用 OpenAI API 传入 tools 参数
4. `_build_assistant_tool_calls_dict()` 构建含 tool_calls 的 assistant 消息（绕过 Message 的 tool_calls 限制）
5. 同步 + 流式双模式支持

**测试: 55 条用例全通过**

---

### 2026-05-06 — v0.3.0 RFC-013 SimpleAgent + 目录重构

**目录重构:**
- 单文件 `helloagents.py` (~750 行) 拆分为 package 结构：
  - `hello_agents_framework/` — 核心层（message.py + helloagents.py）
  - `hello_agents_impl/` — Agent 实现层（5 种 Agent + factory）
  - `hello_agents_test/` — 测试（helloagents_test.py）

**新增文件:**
- `hello_agents_impl/simple_agent.py` — SimpleAgent (179 行)
- `hello_agents_framework/__init__.py`
- `hello_agents_impl/__init__.py`
- `hello_agents_test/__init__.py`

**修改文件:**
- 各 Agent 实现从 `helloagents.py` 拆分到独立文件
- `factory.py` — 新增 `create_agent('simple')`
- `REQUIREMENTS.md` — RFC-013 状态更新

**实现内容:**
1. SimpleAgent: 自由对话 + 可选工具（`Tool: Name[input]` 文本解析）
2. 3 个便利方法: `chat()`, `chat_stream()`, `use_tool()`
3. 3 个可扩展钩子: `_build_system_prompt()`, `_parse_tool_call()`, `_execute_tool()`

**测试: 44 条用例全通过**

---

### 2026-05-04 — v0.2.1 RFC-012 Streaming 输出支持

**修改文件:**
- `01-basic-prac/basic_llm.py` — 新增 `stream_think()` 方法（逐 token yield，不打印）
- `02-framework/helloagents.py` — 新增 ~200 行（9 个事件类, LLMHub.stream_think, BaseAgent 流式方法, 4 个 pattern 的 `_run_impl_stream()`）
- `02-framework/helloagents_test.py` — 新增 9 条流式测试 + MockLLM

**实现内容:**
1. 9 个事件类型: AgentEvent → LLMTokenEvent / ThoughtEvent / ActionEvent / ObservationEvent / PlanEvent / ReflectionEvent / SubTaskEvent / FinalResultEvent
2. `BaseAgent.run_stream()` 流式入口 + `_llm_call_stream()` 流式 LLM 调用
3. 每种 Agent 模式实现 `_run_impl_stream()`:
   - ReActAgent: token → thought → action → observation → finish
   - PlanAndSolveAgent: token → plan → finish
   - ReflectionAgent: token → reflection → finish
   - OrchestratorAgent: plan → subtask → finish
4. `run()` 向后兼容，仍返回 `str`
5. `LLMHub.stream_think()` 委托 provider.chat_stream()

**测试: 33 条用例 / 24 通过 / 9 条待 mock → 后续全部通过**

---

### 2026-04-30 — v0.2.0 RFC-011 多提供商系统

**修改文件:**
- `helloagents.py` — 新增 ~300 行 Provider Layer（11 个模块）
- `HELLOAGENTS_TEST.md` — 20 条测试用例
- `TERMINOLOGY.md` — Provider Layer 术语与监测规则

**实现内容:**
1. ProviderType 枚举 (7 种) + ProviderConfig 自动填充
2. BaseProvider 抽象 + OpenAICompatibleProvider 共享基类（复用 HelloAgentsLLM）
3. 7 个具体 Provider: OpenAI / MindScope / DeepSeek / ZhipuAI / Anthropic / VLLM / Ollama
4. ProviderFactory 工厂 + ProviderAutoDetector 三级优先级检测
5. LLMHub 统一入口（接口兼容 HelloAgentsLLM.think()）
6. Anthropic 消息格式转换（system → 顶层）+ Ollama HTTP 直连流式

**测试: 20 条用例 / 16 通过 / 4 条待 mock**

---

### 2026-04-26 — v0.1.0 初始版本

**创建文件:**
- `02-framework/helloagents.py` — 框架核心代码 (~400 行)
- `02-framework/HELLOAGENTS_ARCHITECTURE.md` — 架构文档
- `02-framework/REQUIREMENTS.md` — 需求文档

**实现内容:**
1. Core Layer: Message, BaseTool, FunctionTool, ToolRegistry, AgentMemory, AgentConfig, BaseAgent
2. 4 种 Agent 模式: ReActAgent, PlanAndSolveAgent, ReflectionAgent, OrchestratorAgent
3. `create_agent()` 工厂函数
4. 复用 `01-basic-prac/basic_llm.py` 中的 HelloAgentsLLM
