# HelloAgents 框架 — 需求文档

> 版本: v0.8.1 | 创建日期: 2026-04-26 | 最后更新: 2026-05-31

---

## 需求总览
需求总揽内容根据已实现和实现中需求的内容重新组织。

| RFC# | 标题 | 状态 | 优先级 |
|------|------|------|--------|
| RFC-001 | 统一消息格式 Message | ✅ done | P0 |
| RFC-002 | 工具系统 BaseTool + ToolRegistry | ✅ done | P0 |
| RFC-003 | 记忆模块 AgentMemory | ✅ done | P0 |
| RFC-004 | 智能体基类 BaseAgent | ✅ done | P0 |
| RFC-005 | ReActAgent 模式 | ✅ done | P0 |
| RFC-006 | PlanAndSolveAgent 模式 | ✅ done | P0 |
| RFC-007 | ReflectionAgent 模式 | ✅ done | P0 |
| RFC-008 | OrchestratorAgent 模式 | ✅ done | P0 |
| RFC-009 | 工厂函数 create_agent() | ✅ done | P1 |
| RFC-010 | 步骤计数与超限检查 | ✅ done | P1 |
| RFC-011 | 支持多提供商 | ✅ done | P0 |
| RFC-012 | Streaming 输出支持 | ✅ done | P1 |
| RFC-013 | SimpleAgent 智能体实现 | ✅ done | P0 |
| RFC-014 | OpenAI Function Calling 工具格式 | ✅ done | P1 |
| RFC-015 | 工具基类及注册机制增强 | ✅ done | P1 |
| RFC-016 | 实践自定义工具开发，数学计算工具 | ✅ done | P1 |
| RFC-017 | 多源搜索工具 | ✅ done | P1 |
| RFC-018 | 工具调用链及异步工具调用框架 | ✅ done | P1 |

---

## 已实现需求 (v0.1.0)

### RFC-001: 统一消息格式 Message

**目标**: 定义框架内部统一的消息数据类，屏蔽 OpenAI / Anthropic 等底层 API 消息格式差异。

**验收标准**:
- [x] `Message` 数据类包含 role, content, name, tool_call_id 字段
- [x] 提供 `messages_to_dicts()` 函数将 Message 列表转为 OpenAI API dict 格式
- [x] 通过单元测试验证

---

### RFC-002: 工具系统 BaseTool + ToolRegistry

**目标**: 提供可扩展的工具抽象和注册机制。

**验收标准**:
- [x] `BaseTool` 抽象基类，子类实现 `execute()` 方法
- [x] `FunctionTool` 将普通函数包装为工具
- [x] `ToolRegistry` 支持注册、查询、执行
- [x] 重复注册工具报错
- [x] 执行不存在的工具报 KeyError
- [x] 工具执行异常统一包装为 ToolExecuteError

---

### RFC-003: 记忆模块 AgentMemory

**目标**: 维护 Agent 的对话历史和内部执行轨迹。

**验收标准**:
- [x] `AgentMemory` 维护 messages（对话历史）和 records（执行轨迹）两条线
- [x] `MemoryRecord` 包含 type, content, metadata
- [x] 提供 `get_trajectory()` 获取完整轨迹
- [x] 提供 `clear()` 清空记忆

---

### RFC-004: 智能体基类 BaseAgent

**目标**: 定义所有智能体的统一生命周期和公共能力。

**验收标准**:
- [x] `BaseAgent` 为抽象基类
- [x] 统一入口 `run(task) → str`
- [x] 子类实现 `_run_impl(task) → str`
- [x] 封装 LLM 调用：`_llm_call(messages) → str`
- [x] 封装步骤超限检查：`_step_check()`
- [x] 支持外部注入 llm, config, tool_registry

---

### RFC-005: ReActAgent 模式

**目标**: 实现 Thought → Action → Observation 循环，支持动态工具调用。

**验收标准**:
- [x] 解析 LLM 输出中的 Thought 和 Action 字段
- [x] 支持 `Action: ToolName[input]` 格式
- [x] 支持 `Action: Finish[最终答案]` 结束循环
- [x] 工具执行结果以 Observation 形式注入对话上下文
- [x] 达到最大步数后抛出异常

---

### RFC-006: PlanAndSolveAgent 模式

**目标**: 先规划再逐步执行，适用于复杂多步推理任务。

**验收标准**:
- [x] Planner 阶段：将任务分解为步骤列表（Python list）
- [x] Executor 阶段：按顺序执行每个步骤，历史结果注入后续步骤
- [x] 计划解析支持 ````python``` 格式
- [x] 计划解析支持 fallback（纯文本拆分）

---

### RFC-007: ReflectionAgent 模式

**目标**: 生成 → 反思 → 优化的迭代自省循环，适用于代码生成等场景。

**验收标准**:
- [x] 初始代码生成
- [x] 反思阶段：审查代码找出瓶颈
- [x] 优化阶段：根据反馈生成改进代码
- [x] 检测「无需改进」信号自动终止

---

### RFC-008: OrchestratorAgent 模式

**目标**: 多智能体编排，将任务拆解为子任务后分派子智能体执行。

**验收标准**:
- [x] 支持注册子智能体 `register_agent(name, agent)`
- [x] 协调者生成 JSON 调度计划
- [x] 按顺序执行子任务，历史结果注入后续子任务
- [x] 汇总并返回所有子任务结果

---

### RFC-009: 工厂函数 create_agent()

> 重构日期: 2026-05-31 — 表驱动重构

**目标**: 提供按模式名快捷创建智能体的工厂函数。

**设计**: 使用 `_AgentPattern` dataclass 注册表（`_AGENT_PATTERNS: Dict[str, _AgentPattern]`）替代 if/elif 链。
新增 Agent 模式只需在表中添加一行，无需修改 create_agent() 逻辑。模式名列表由 `_AGENT_PATTERNS.keys()` 自动生成。

**验收标准**:
- [x] 支持 react / plan_solve / reflection / orchestrator / simple / function_call 六种模式
- [x] 支持传入工具列表
- [x] 支持传入子智能体字典
- [x] 支持额外配置参数
- [x] 表驱动：新增模式只需添加 `_AgentPattern` 注册项
- [x] 错误消息中的可用模式列表自动生成

---

### RFC-010: 步骤计数与超限检查

**目标**: 防止 Agent 陷入无限循环。

**验收标准**:
- [x] `BaseAgent._step` 自动递增
- [x] `_step_check()` 在超限时抛出 RuntimeError
- [x] 可通过 AgentConfig.max_steps 配置

---

## 实现中需求

### RFC-011: 支持多提供商

> 状态: ✅ done | 优先级: P0 | 完成日期: 2026-04-30

在 HelloAgentsLLM 的基础上，新增一个更具适应性的模型调用中枢 LLMHub。

---

#### 需求拆解

**子需求 1 — 多提供商适配**: 实现 5 种云端 + 2 种本地 LLM 提供商的无缝切换。

**子需求 2 — 本地模型集成**: 引入 VLLM 和 Ollama 两种高性能本地部署方案。

**子需求 3 — 自动检测机制**: 根据环境信息智能推断所使用的 LLM 服务类型。

---

#### 模块拆解

| 模块 | 类型 | 职责 |
|------|------|------|
| `ProviderType` | enum | 定义 7 种提供商枚举值 |
| `ProviderConfig` | dataclass | 统一配置结构：base_url, api_key, model_id, extra 字段 |
| `BaseProvider` | ABC | 提供商标配抽象，定义 `chat(messages) → str` 统一接口 |
| `OpenAICompatibleProvider` | BaseProvider 子类 | OpenAI 兼容协议的共享基类（复用于 OpenAI / MindScope / DeepSeek / 智谱AI / VLLM），使用 `openai` SDK |
| `OpenAIProvider` | OpenAICompatibleProvider 子类 | OpenAI 官方 |
| `MindScopeProvider` | OpenAICompatibleProvider 子类 | 阿里 MindScope |
| `DeepSeekProvider` | OpenAICompatibleProvider 子类 | DeepSeek |
| `ZhipuAIProvider` | OpenAICompatibleProvider 子类 | 智谱AI (GLM) |
| `AnthropicProvider` | BaseProvider 子类 | Anthropic Claude，使用 `anthropic` SDK |
| `VLLMProvider` | OpenAICompatibleProvider 子类 | VLLM 本地部署（兼容 OpenAI API） |
| `OllamaProvider` | BaseProvider 子类 | Ollama 本地部署，使用 HTTP 请求调用原生 API |
| `ProviderFactory` | 工厂类 | 根据 ProviderType 或自动检测结果，创建对应的 Provider 实例 |
| `ProviderAutoDetector` | 工具类 | 自动检测逻辑：显式配置 → 特定服务商环境变量 → 本地 Ollama |
| `LLMHub` | 中枢类 | 组合 ProviderFactory + BaseProvider，提供统一的 `think()` 调用入口 |

---

#### 架构关系图

```
LLMHub (中枢入口)
  ├── ProviderAutoDetector  (自动检测)
  │     └── 优先级: 显式配置 > 服务商环境变量 > 本地 Ollama
  ├── ProviderFactory  (工厂创建)
  │     └── 输入: ProviderType → 输出: BaseProvider 实例
  └── BaseProvider  (抽象接口)
        ├── OpenAICompatibleProvider  (OpenAI 协议共享基类)
        │     ├── OpenAIProvider
        │     ├── MindScopeProvider
        │     ├── DeepSeekProvider
        │     ├── ZhipuAIProvider
        │     └── VLLMProvider
        ├── AnthropicProvider  (独立 SDK → anthropic)
        └── OllamaProvider  (独立 HTTP 客户端)
```

#### 产品差异矩阵

| 提供商 | API 协议 | SDK/客户端 | 特有参数 |
|--------|---------|-----------|---------|
| OpenAI | OpenAI | `openai` | organization |
| MindScope | OpenAI 兼容 | `openai` | — |
| DeepSeek | OpenAI 兼容 | `openai` | — |
| 智谱AI | OpenAI 兼容 | `openai` | — |
| Anthropic | Anthropic 原生 | `anthropic` | max_tokens 必须 |
| VLLM | OpenAI 兼容 | `openai` | — |
| Ollama | Ollama 原生 | HTTP (requests) | — |

#### 已确认设计决策

1. ✅ 每个提供商独立实现，使用工厂模式保证可扩展性
2. ✅ Anthropic 引入官方 `anthropic` SDK
3. ✅ 自动检测优先级：显式配置 > 特定服务商环境变量 > 本地 Ollama

**验收标准**:
- [x] ProviderType 枚举定义 7 种提供商
- [x] ProviderConfig 自动填充 base_url / api_key / model_id
- [x] BaseProvider 抽象接口 chat() + chat_stream()
- [x] OpenAICompatibleProvider 共享基类（复用 HelloAgentsLLM）
- [x] 5 个 OpenAI 兼容子类：OpenAI / MindScope / DeepSeek / ZhipuAI / VLLM
- [x] AnthropicProvider 使用 anthropic SDK，含消息格式转换
- [x] OllamaProvider 使用 HTTP 直连，支持流式
- [x] ProviderFactory 工厂模式创建，支持 7 种类型
- [x] ProviderAutoDetector 三级优先级自动检测
- [x] LLMHub 统一入口，接口兼容 HelloAgentsLLM.think()
- [x] 可选依赖优雅降级（anthropic / requests 未安装时提示 pip install）
- [x] 20 条测试用例，16 条通过（4 条待 mock）

**代码变更**:
- 修改 `02-framework/helloagents.py` — 新增 ~300 行 Provider Layer
- 新增 `02-framework/HELLOAGENTS_TEST.md` — 测试用例文档
- 更新 `02-framework/HELLOAGENTS_ARCHITECTURE.md` — 架构章节
- 更新 `02-framework/REQUIREMENTS.md` — 本文档

---

### RFC-012: Streaming 输出支持

> 状态: ✅ done | 优先级: P1 | 完成日期: 2026-05-04

在 `run()` 返回完整 `str` 的基础上，新增 `run_stream()` 方法，返回 `Iterator[AgentEvent]`，逐步产出中间结果（LLM token、思考、动作、观察等）。底层复用已有的 `chat_stream()` 流式能力。

**模块拆解**:

| 模块 | 类型 | 职责 |
|------|------|------|
| `AgentEvent` | dataclass 基类 | 流式事件基类，含 `type` 字段 |
| `LLMTokenEvent` | dataclass | LLM 输出的单个 token |
| `ThoughtEvent` | dataclass | 推理/思考内容 |
| `ActionEvent` | dataclass | 工具调用动作 |
| `ObservationEvent` | dataclass | 工具执行结果 |
| `PlanEvent` | dataclass | 规划阶段步骤列表 |
| `ReflectionEvent` | dataclass | 反思阶段反馈 |
| `SubTaskEvent` | dataclass | 子任务派发与结果 |
| `FinalResultEvent` | dataclass | 最终结果 |
| `stream_think()` | method (HelloAgentsLLM) | 逐 token yield，不打印不收集 |
| `stream_think()` | method (LLMHub) | 委托 provider.chat_stream() |
| `run_stream()` | method (BaseAgent) | 流式公开入口 → `_run_impl_stream()` |
| `_llm_call_stream()` | method (BaseAgent) | 流式 LLM 调用，yield `LLMTokenEvent` |
| `_run_impl_stream()` | abstract method | 各 Agent 模式实现流式逻辑 |

**事件流设计**:
- **ReActAgent**: `LLMTokenEvent* → ThoughtEvent → ActionEvent → ObservationEvent → ... → FinalResultEvent`
- **PlanAndSolveAgent**: `PlanEvent → LLMTokenEvent* → FinalResultEvent`
- **ReflectionAgent**: `LLMTokenEvent* → ReflectionEvent → ... → FinalResultEvent`
- **OrchestratorAgent**: `PlanEvent → SubTaskEvent* → FinalResultEvent`

**验收标准**:
- [x] 9 个事件类型的字段与类型正确
- [x] `HelloAgentsLLM.stream_think()` 逐 token yield，不打印
- [x] `LLMHub.stream_think()` 委托 provider
- [x] `BaseAgent.run_stream()` 设置 memory 并委托 `_run_impl_stream()`
- [x] `_llm_call_stream()` 产出 `LLMTokenEvent`，无 `stream_think` 时 fallback
- [x] `ReActAgent._run_impl_stream()` 产出完整事件序列
- [x] `PlanAndSolveAgent._run_impl_stream()` 产出 `PlanEvent`
- [x] `ReflectionAgent._run_impl_stream()` 产出 `ReflectionEvent`
- [x] `OrchestratorAgent._run_impl_stream()` 产出 `SubTaskEvent`
- [x] `run()` 仍然返回 `str`，向后兼容
- [x] 9 条流式测试用例全部通过（33 条总计）

**代码变更**:
- 修改 `01-basic-prac/basic_llm.py` — 新增 `stream_think()` 方法
- 修改 `02-framework/helloagents.py` — 新增 ~200 行（9 个事件类、LLMHub.stream_think()、BaseAgent 流式方法、4 个 pattern 的 `_run_impl_stream()`）
- 修改 `02-framework/helloagents_test.py` — 新增 9 条流式测试用例 + MockLLM
- 更新 `02-framework/REQUIREMENTS.md` — 本文档

### RFC-012: 框架接口实现 (已废弃)
在构建HelloAgentsLLM之后，还需要一系列配套的接口和组件来处理数据流、管理配置、应对异常，并为上层应用的构建提供一个清晰、统一的结构。
- Message类：定义了框架内统一的消息格式，确保了智能体与模型之间信息传递的标准化。
- Config类：单独编写一个config.py文件，提供了一个中心化的配置管理方案，使框架的行为易于调整和扩展。将所有需要硬编码配置的内容集中管理，并支持从环境变量中读取。硬编码的内容就包括了.env文件。配置的设计需要分层设计，并且提供默认值。
- Agent 抽象基类：Agent 类是整个框架的顶层抽象，它定义了一个智能体应该具备的通用行为和属性，但并不关心具体的实现方式。目的是强制所有智能体的实现必须按照统一的标准。


### RFC-013: SimpleAgent 智能体实现

> 状态: ✅ done | 优先级: P0 | 完成日期: 2026-05-06

在现有 4 种 Agent 模式基础上，新增 SimpleAgent — 一个更简单、更易扩展的智能体实现。

---

#### 需求拆解

**子需求 1 — 简单对话逻辑**: 不强制 Thought/Action 格式解析，支持自由对话。

**子需求 2 — 可选工具调用**: 有工具时注入到系统提示词，使用 `Tool: ToolName[input]` 格式调用。

**子需求 3 — 流式响应**: 实现 `_run_impl_stream()` 支持流式输出。

**子需求 4 — 便利方法**: 提供 `chat()`、`chat_stream()`、`use_tool()` 快捷方法。

---

#### 模块拆解

| 模块 | 类型 | 职责 |
|------|------|------|
| `SIMPLE_AGENT_SYSTEM_PROMPT` | str | 默认系统提示词模板，含 `{tool_section}` 占位符 |
| `SimpleAgent` | BaseAgent 子类 | 简易智能体，支持对话 + 可选工具调用 |
| `SimpleAgent.system_prompt` | str | 可自定义的系统提示词 |
| `SimpleAgent.max_turns` | int | 最大对话轮数（默认 5） |
| `SimpleAgent._build_system_prompt()` | method | 构建增强系统提示词，自动注入工具信息 |
| `SimpleAgent._parse_tool_call()` | method | 解析 `Tool: ToolName[input]` 格式 |
| `SimpleAgent._execute_tool()` | method | 执行工具并返回统一格式的观察结果 |
| `SimpleAgent.chat()` | method | 单轮对话便利方法 |
| `SimpleAgent.chat_stream()` | method | 单轮流式对话便利方法 |
| `SimpleAgent.use_tool()` | method | 直接调用已注册工具的便利方法 |

---

#### 与其他 Agent 模式对比

| 特性 | SimpleAgent | ReActAgent | PlanAndSolveAgent | ReflectionAgent |
|------|------------|------------|-------------------|-----------------|
| 格式约束 | 无（自由对话） | 严格（Thought/Action） | 计划/执行阶段 | 生成/反思/优化 |
| 工具调用 | `Tool: Name[input]` | `Action: Name[input]` | 无 | 无 |
| 便利方法 | chat / chat_stream / use_tool | 无 | 无 | 无 |
| 可扩展钩子 | 3 个 (_build_system_prompt, _parse_tool_call, _execute_tool) | 1 个 (_parse_action) | 0 | 0 |
| 适用场景 | 通用对话、快速原型 | 多步推理 | 需要先规划的任务 | 代码生成与优化 |

---

**验收标准**:
- [x] 无工具时直接返回 LLM 对话响应
- [x] 有工具时自动注入工具信息到系统提示词
- [x] 解析 `Tool: ToolName[input]` 格式并执行工具
- [x] 工具执行结果以统一格式返回给 LLM
- [x] 超过 max_turns 抛出 RuntimeError
- [x] `_build_system_prompt()` 支持自定义 prompt + 工具占位符
- [x] `chat()` 单轮对话返回 str
- [x] `chat_stream()` 单轮流式对话产出 AgentEvent
- [x] `use_tool()` 直接调用已注册工具
- [x] `run()` 向后兼容，返回 str
- [x] `run_stream()` 产出完整事件序列（含 token/thought/action/observation/finish）
- [x] `create_agent('simple')` 工厂支持
- [x] 11 条测试用例全部通过（44 条总计）

**代码变更**:
- 新增 `02-framework/simple_agent.py` — SimpleAgent 类（~160 行，独立模块）
- 修改 `02-framework/helloagents.py` — 移除内联 SimpleAgent，改为 `from simple_agent import SimpleAgent`
- 修改 `02-framework/helloagents_test.py` — 新增 11 条 SimpleAgent 测试用例
- 修改 `02-framework/REQUIREMENTS.md` — 本文档

---

### RFC-014：FunctionCallAgent实现

> 状态: ✅ done | 优先级: P1 | 完成日期: 2026-05-10

基于OpenAI原生函数调用机制，使用该机制构建Agent。

---

#### 需求拆解

**子需求 1 — 构建 Function Calling Schema**: 通过工具的 name 和 description 构建 OpenAI function calling schema。

**子需求 2 — 提取响应文本**: 从 OpenAI ChatCompletionMessage 中安全提取 content（处理 None 情况）。

**子需求 3 — 解析函数调用参数**: 解析模型返回的 JSON 字符串参数为 dict。

**子需求 4 — 参数类型转换**: 将 JSON 字符串值转换为适当的 Python 类型（int/float/bool）。

---

#### 模块拆解

| 模块 | 类型 | 职责 |
|------|------|------|
| `FUNCTION_CALL_SYSTEM_PROMPT` | str | 默认系统提示词 |
| `FunctionCallAgent` | BaseAgent 子类 | 基于 OpenAI Function Calling 的智能体 |
| `FunctionCallAgent.system_prompt` | str | 可自定义的系统提示词 |
| `FunctionCallAgent.max_turns` | int | 最大对话轮数（默认 5） |
| `FunctionCallAgent._build_tool_schemas()` | method | 构建 OpenAI function calling schema 列表 |
| `FunctionCallAgent._extract_message_content()` | method | 从 ChatCompletionMessage 提取文本 |
| `FunctionCallAgent._parse_function_call_arguments()` | method | 解析 JSON 字符串参数 |
| `FunctionCallAgent._convert_parameter_types()` | method | 转换参数类型（int/float/bool） |
| `FunctionCallAgent._get_openai_client()` | method | 获取底层 OpenAI 客户端 |
| `FunctionCallAgent._call_with_tools()` | method | 调用 LLM 并携带 tools 参数 |
| `FunctionCallAgent._execute_tool_call()` | method | 执行单个 function call |
| `FunctionCallAgent._build_assistant_tool_calls_dict()` | method | 将 tool_calls 转为 API dict 格式 |

---

#### 与其他 Agent 模式对比

| 特性 | FunctionCallAgent | SimpleAgent | ReActAgent |
|------|-------------------|-------------|------------|
| 工具调用机制 | OpenAI native function calling | `Tool: Name[input]` 文本解析 | `Action: Name[input]` 文本解析 |
| 格式约束 | 无（模型自动决定） | 无（自由对话） | 严格（Thought/Action） |
| 工具调用可靠性 | 高（结构化 JSON） | 中（依赖 LLM 格式遵循） | 中（依赖 LLM 格式遵循） |
| 适用场景 | 需要可靠工具调用 | 通用对话、快速原型 | 多步推理 |

---

**验收标准**:
- [x] `_build_tool_schemas()` 生成正确的 OpenAI function calling schema 格式
- [x] `_extract_message_content()` 正确处理 content 为 None 和空字符串
- [x] `_parse_function_call_arguments()` 兼容标准 JSON、dict、纯文本 fallback
- [x] `_convert_parameter_types()` 支持 int/float/bool 三种类型转换
- [x] 无工具时直接返回 LLM 文本响应
- [x] 有工具时模型自动通过 tool_calls 调用工具
- [x] 工具执行结果正确注入对话上下文
- [x] 超过 max_turns 抛出 RuntimeError
- [x] `run_stream()` 产出完整事件序列（action/observation/finish）
- [x] `create_agent('function_call')` 工厂支持
- [x] 自定义 system_prompt 生效
- [x] 11 条测试用例全部通过（55 条总计）

**代码变更**:
- 新增 `02-framework/hello_agents_impl/function_call_agent.py` — FunctionCallAgent 类（~270 行）
- 修改 `02-framework/hello_agents_impl/__init__.py` — 导出 FunctionCallAgent
- 修改 `02-framework/hello_agents_impl/factory.py` — 添加 function_call pattern
- 修改 `02-framework/hello_agents_test/helloagents_test.py` — 新增 11 条 FunctionCallAgent 测试用例 + Mock 辅助类
- 修改 `02-framework/REQUIREMENTS.md` — 本文档

### RFC-015：工具基类及注册机制增强

> 状态: ✅ done | 优先级: P1 | 完成日期: 2026-05-24

增强工具系统的元数据描述能力，让工具能精确声明参数需求。

---

#### 需求拆解

**子需求 1 — ToolParameter 类**: 新增 `ToolParameter` 数据类，表示工具参数定义，包含 name、type、description、required、default 五个字段。

**子需求 2 — 补全 to_openai_tool()**: 在 `BaseTool.to_openai_tool()` 中实现完整的 OpenAI function calling schema 生成逻辑，替代 `raise NotImplementedError`。

---

#### 模块拆解

| 模块 | 类型 | 职责 |
|------|------|------|
| `ToolParameter` | dataclass | 工具参数定义：name, type, description, required, default |
| `BaseTool.parameters` | List[ToolParameter] | 类属性，描述 execute() 的参数需求 |
| `BaseTool.to_openai_tool()` | method | 根据 parameters 生成 OpenAI function calling schema |
| `FunctionTool(parameters=...)` | 构造参数 | 支持传入 ToolParameter 列表 |

---

#### to_openai_tool() 行为

- **有 parameters 时**: 根据 ToolParameter 列表生成精确的 JSON Schema（含类型、描述、必填、默认值）
- **无 parameters 时**: 回退到默认 `input: string` 单一参数 schema（向后兼容）

**验收标准**:
- [x] `ToolParameter` 数据类包含 name, type, description, required, default 五个字段
- [x] `ToolParameter` 默认值：type="string", description="", required=False, default=None
- [x] `BaseTool.parameters` 类属性支持 ToolParameter 列表
- [x] `BaseTool.to_openai_tool()` 有参数时生成精确 JSON Schema
- [x] `BaseTool.to_openai_tool()` 无参数时回退默认 input:string schema
- [x] `FunctionTool` 构造器支持 `parameters` 参数
- [x] `FunctionCallAgent._build_tool_schemas()` 调用 `to_openai_tool()`
- [x] 6 条测试用例全部通过（61 条总计）

**代码变更**:
- 修改 `hello_agents_framework/helloagents.py` — 新增 ToolParameter，实现 to_openai_tool()
- 修改 `hello_agents_framework/__init__.py` — 导出 ToolParameter
- 修改 `hello_agents_impl/__init__.py` — 导出 ToolParameter
- 修改 `hello_agents_impl/function_call_agent.py` — _build_tool_schemas() 集成 to_openai_tool()
- 修改 `hello_agents_test/helloagents_test.py` — 新增 6 条测试用例
- 更新 `REQUIREMENTS.md` — 本文档

### RFC-016：实践自定义工具开发，数学计算工具

> 状态: ✅ done | 优先级: P1 | 完成日期: 2026-05-24

基于 BaseTool + ToolParameter 开发一个安全、可用的数学计算工具，展示完整的自定义工具开发流程。

---

#### 需求拆解

**子需求 1 — tools 目录**: 创建 `tools/` 独立目录，与 framework/impl/test 并列，存放应用级自定义工具。

**子需求 2 — CalculatorTool 实现**: 基于 `BaseTool` + `ToolParameter` 开发数学计算工具，支持基本运算、数学函数、常数，使用受限命名空间安全评估表达式。

**子需求 3 — 工具注册机制集成**: 通过 `ToolRegistry` 注册工具，通过 `FunctionCallAgent` 以 function call 形式调用。

**子需求 4 — 测试文件**: 提供 `test_calculator_tool.py` 验证工具功能。

---

#### 模块拆解

| 模块 | 类型 | 职责 |
|------|------|------|
| `tools/` | 目录 | 应用级自定义工具目录 |
| `tools/__init__.py` | 包初始化 | 导出 CalculatorTool |
| `tools/my_calculator_tool.py` | BaseTool 子类 | 数学计算核心逻辑 |
| `tools/test_calculator_tool.py` | 测试文件 | 独立可运行的测试 |

---

#### CalculatorTool 设计

| 特性 | 说明 |
|------|------|
| 基类 | `BaseTool` |
| 参数 | `expression: string` (必填) |
| 安全机制 | 受限命名空间 `{"__builtins__": {}}` + `_SAFE_NAMESPACE`，阻止任意代码执行 |
| 支持运算 | + - * / ** // % |
| 支持函数 | sqrt, pow, sin, cos, tan, log, exp, abs, round, min, max, ceil, floor, factorial, gcd, lcm 等 |
| 支持常数 | pi, e, tau |

**验收标准**:
- [x] `tools/` 目录独立存在，与 framework/impl/test 并列
- [x] `CalculatorTool` 继承 `BaseTool`，定义 `name`、`description`、`parameters`
- [x] 支持基本四则运算（+ - * / ** // %）
- [x] 支持数学函数（sqrt, pow, sin, cos, log, exp 等）
- [x] 支持数学常数（pi, e, tau）
- [x] 安全评估：阻止 `__import__`、`open` 等任意代码执行
- [x] 错误处理：空表达式、除以零、语法错误、未定义变量
- [x] `to_openai_tool()` 生成正确 OpenAI schema（通过 ToolParameter）
- [x] 注册到 `ToolRegistry` 并正确执行
- [x] 通过 `FunctionCallAgent` 以 function call 形式调用
- [x] 支持多步计算场景（多次工具调用）
- [x] `test_calculator_tool.py` 17 条测试全部通过

**代码变更**:
- 新增 `02-framework/tools/__init__.py` — 工具包初始化
- 新增 `02-framework/tools/my_calculator_tool.py` — CalculatorTool (~130 行)
- 新增 `02-framework/tools/test_calculator_tool.py` — 测试文件 (~310 行)
- 更新 `02-framework/REQUIREMENTS.md` — 本文档

### RFC-017：多源搜索工具

> 状态: ✅ done | 优先级: P1 | 完成日期: 2026-05-24

基于 BaseTool + ToolParameter 开发多源搜索工具，聚合 Tavily 和 SerpAPI 搜索，带自动降级机制和统一输出格式。

---

#### 需求拆解

**子需求 1 — Tavily 搜索集成**: 优先使用 Tavily API 进行搜索，返回结构化结果。

**子需求 2 — SerpAPI 搜索集成**: 作为备用搜索源，在 Tavily 不可用时自动降级。

**子需求 3 — 降级机制**: 按优先级尝试搜索后端（Tavily → SerpAPI），任一成功即返回；全部失败则提示用户配置正确的 API。

**子需求 4 — 统一输出格式**: 所有搜索源输出格式统一，包含搜索查询、搜索时间、数据来源、结果摘要。

---

#### 模块拆解

| 模块 | 类型 | 职责 |
|------|------|------|
| `MultiSourceSearchTool` | BaseTool 子类 | 多源搜索工具核心逻辑 |
| `MultiSourceSearchTool._SEARCH_BACKENDS` | List[str] | 降级优先级列表 ["tavily", "serpapi"] |
| `_tavily_search()` | 模块函数 | Tavily API 搜索调用 |
| `_serpapi_search()` | 模块函数 | SerpAPI (Google) 搜索调用 |
| `_format_tavily_response()` | 模块函数 | Tavily 响应 → 统一格式 |
| `_format_serpapi_response()` | 模块函数 | SerpAPI 响应 → 统一格式 |
| `_build_empty_result()` | 模块函数 | 空查询 / 无结果统一输出 |

---

#### MultiSourceSearchTool 设计

| 特性 | 说明 |
|------|------|
| 基类 | `BaseTool` |
| 参数 | `query: string` (必填), `max_results: integer` (可选, 默认5, 范围1-10) |
| 降级顺序 | Tavily → SerpAPI |
| 输出格式 | 搜索查询 + 搜索时间(UTC) + 数据来源 + 结果列表(标题/链接/摘要) |
| 错误处理 | API Key 未配置、库未安装、网络异常三种异常统一捕获 |

**降级逻辑**:
1. 尝试 Tavily 搜索 → 成功则返回，标记 "(使用 TAVILY 搜索)"
2. Tavily 失败 → 自动降级到 SerpAPI → 成功则返回，标记 "(使用 SERPAPI 搜索)"
3. 全部失败 → 返回错误详情 + API 配置指引

**统一输出格式**:
```
搜索查询: {query}
搜索时间: {ISO 8601 UTC}
数据来源: {backend_name}
结果数量: {n}

[1] {title}
    链接: {url}
    摘要: {snippet}
...
```

**验收标准**:
- [x] 工具名称 `multi_source_search`，描述包含 Tavily 和 SerpAPI
- [x] `ToolParameter` 定义 2 个参数：query (必填, string), max_results (可选, integer, 默认5)
- [x] `to_openai_tool()` 生成正确的 OpenAI function calling schema
- [x] Tavily 搜索正常返回格式化结果
- [x] SerpAPI 搜索正常返回格式化结果（含 answer_box / knowledge_graph 优先提取）
- [x] Tavily 不可用时自动降级到 SerpAPI
- [x] 所有搜索源不可用时返回配置提示（含 TAVILY_API_KEY、SERPAPI_API_KEY）
- [x] 空查询返回明确提示
- [x] max_results 自动夹紧到 [1, 10] 范围
- [x] 注册到 ToolRegistry 正常执行
- [x] 通过 FunctionCallAgent 以 tool_calls 形式调用
- [x] 支持多步搜索场景（连续多次工具调用）
- [x] 统一输出格式包含搜索查询、搜索时间、数据来源、结果摘要
- [x] `test_search_tool.py` 10 条测试全部通过

**代码变更**:
- 新增 `02-framework/tools/my_search_tool.py` — MultiSourceSearchTool (~252 行)
- 新增 `02-framework/tools/test_search_tool.py` — 测试文件 (~296 行)
- 修改 `02-framework/tools/__init__.py` — 导出 MultiSourceSearchTool
- 更新 `02-framework/REQUIREMENTS.md` — 本文档
- 更新 `02-framework/HELLOAGENTS_ARCHITECTURE.md` — 架构文档


### RFC-018：工具调用链及异步工具调用框架

> 状态: ✅ done | 优先级: P1 | 完成日期: 2026-05-25

新增工具调用链（ToolChain）和异步工具执行框架，支持工具串联管道和并行工具调用。

---

#### 需求拆解

**子需求 1 — 工具调用链（ToolChain）**: 将多个工具按顺序串联，前一步输出自动传递给下一步，支持显式参数映射。使用字典 `{chain_name: ToolChain}` 管理多个调用链。

**子需求 2 — 调用链管理（ToolChainManager）**: 提供 register/get/execute/remove/list 接口管理已注册的调用链。

**子需求 3 — 单个工具异步执行**: `BaseTool.async_execute()` 将同步 execute() 包装为 async，使用 `asyncio.to_thread`。

**子需求 4 — 多个工具异步并行执行**: `ToolRegistry.async_execute_all()` 同时执行多个工具，使用 `asyncio.gather` 并行调度。

**子需求 5 — FunctionCallAgent 并行工具集成**: 当 LLM 返回多个 tool_calls 且 `parallel_tools=True` 时，并行执行所有工具。

---

#### 模块拆解

| 模块 | 类型 | 职责 |
|------|------|------|
| `ToolChainStep` | dataclass | 调用链步骤：tool_name + param_mapping |
| `ToolChain` | class | 有序工具序列，支持 execute() 和 async_execute() |
| `ToolChainManager` | class | 管理多个 ToolChain（dict 存储），register/get/execute/remove/list |
| `ToolChainExecuteError` | Exception | 调用链执行失败异常 |
| `BaseTool.async_execute()` | method | 异步工具执行（asyncio.to_thread 包装） |
| `ToolRegistry.async_execute()` | method | 异步执行单个已注册工具 |
| `ToolRegistry.async_execute_all()` | method | 并行执行多个工具（asyncio.gather） |
| `_run_async()` | function | 安全运行协程（处理嵌套事件循环） |
| `AgentConfig.parallel_tools` | field | 控制 FunctionCallAgent 是否并行执行工具（默认 False） |
| `FunctionCallAgent._execute_tool_calls_parallel()` | method | 并行执行多个 tool_call |

---

#### ToolChain param_mapping 引用语法

| 引用 | 含义 |
|------|------|
| `"$input"` | 调用链的初始 kwargs（匹配同名 key） |
| `"$prev"` | 前一步的输出文本 |
| `"$N"` | 第 N 步（0-indexed）的输出文本 |
| 其他字符串 | 字面值，直接传入 |

当 `param_mapping` 为空时，自动将前一步输出传入第一步参数的名称。

---

#### 架构关系

```
ToolChainManager {chain_name: ToolChain}
    └── ToolChain
          ├── ToolChainStep[0] → tool.execute(**resolved_params)
          ├── ToolChainStep[1] → tool.execute(**resolved_params)
          └── ...

FunctionCallAgent [parallel_tools=True]
    └── _execute_tool_calls_parallel(tool_calls)
          └── ToolRegistry.async_execute_all(calls)
                └── asyncio.gather(
                      tool1.async_execute(**args1),
                      tool2.async_execute(**args2),
                      ...
                    )
```

**验收标准**:
- [x] `ToolChainStep` dataclass 包含 tool_name 和 param_mapping 字段
- [x] `ToolChain` 支持同步 execute() 和异步 async_execute()
- [x] `ToolChain` 空步骤/空名称抛出 ValueError，不存在的工具抛出 ToolChainExecuteError
- [x] `ToolChain` 支持 `$input`、`$prev`、`$N` 引用语法和字面值参数
- [x] `ToolChainManager` 使用字典 `{name: ToolChain}` 管理调用链
- [x] `ToolChainManager` 支持 register/get/execute/remove/list/all 操作
- [x] `BaseTool.async_execute()` 返回与 execute() 相同的结果
- [x] `ToolRegistry.async_execute_all()` 并行执行多个工具，结果保持输入顺序
- [x] `ToolRegistry.async_execute_all()` 单个工具失败不影响其他工具（return_exceptions=True）
- [x] `AgentConfig.parallel_tools` 默认 False
- [x] `FunctionCallAgent` parallel_tools=True 时并行执行多个 tool_calls
- [x] `FunctionCallAgent` 并行流式模式：所有 ActionEvent 先于所有 ObservationEvent
- [x] `FunctionCallAgent` 单 tool_call 时即使 parallel_tools=True 也正常工作
- [x] `FunctionCallAgent` 默认 parallel_tools=False 向后兼容（顺序执行）
- [x] `test_tool_chain.py` 22 条测试全部通过
- [x] `helloagents_test.py` 原有 61 条 + 新增 4 条 = 65 条测试全部通过

**代码变更**:
- 新增 `hello_agents_framework/tool_chain.py` — ToolChainStep, ToolChain, ToolChainManager (~200 行)
- 修改 `hello_agents_framework/helloagents.py` — 新增 async_execute/async_execute_all/_run_async/AgentConfig.parallel_tools (~40 行)
- 修改 `hello_agents_framework/__init__.py` — 导出 ToolChainStep, ToolChain, ToolChainManager, ToolChainExecuteError, _run_async
- 修改 `hello_agents_impl/__init__.py` — 重新导出 ToolChain 相关类
- 修改 `hello_agents_impl/function_call_agent.py` — 新增 _execute_tool_calls_parallel()，_run_impl/_run_impl_stream 分支 (~50 行)
- 新增 `hello_agents_test/test_tool_chain.py` — 独立测试文件 (22 条用例)
- 修改 `hello_agents_test/helloagents_test.py` — 新增 4 条并行执行测试
- 更新 `REQUIREMENTS.md` — 本文档
- 更新 `HELLOAGENTS_ARCHITECTURE.md` — 架构文档