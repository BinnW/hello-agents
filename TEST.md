# HelloAgents 框架 — 测试用例

> 版本: v0.8.3 | 创建日期: 2026-04-30 | 最后更新: 2026-06-20

---

## 测试范围：RFC-011 多提供商系统

### T001 — ProviderType 枚举完整性

| 项目 | 内容 |
|------|------|
| 描述 | 验证 ProviderType 包含全部 7 种提供商 |
| 输入 | 枚举所有 ProviderType 成员 |
| 预期 | 包含 openai, mindscope, deepseek, zhipuai, anthropic, vllm, ollama |
| 状态 | ✅ 通过（自测 5.1） |

### T002 — ProviderConfig 默认值填充

| 项目 | 内容 |
|------|------|
| 描述 | 传入 provider_type 和 model_id，验证 base_url 自动填充 |
| 输入 | `ProviderConfig(provider_type=ProviderType.OPENAI, model_id="gpt-4o")` |
| 预期 | base_url 自动填充为 `https://api.openai.com/v1` |
| 状态 | ✅ 通过（自测 5.2）|

### T003 — ProviderFactory 创建 OpenAIProvider

| 项目 | 内容 |
|------|------|
| 描述 | 通过工厂方法创建 OpenAI 提供商实例 |
| 输入 | `ProviderFactory.create(ProviderType.OPENAI, config)` |
| 预期 | 返回 `OpenAIProvider` 实例 |
| 状态 | ✅ 通过（自测 5.3）|

### T004 — ProviderFactory 创建 DeepSeekProvider

| 项目 | 内容 |
|------|------|
| 描述 | 通过工厂方法创建 DeepSeek 提供商实例 |
| 输入 | `ProviderFactory.create(ProviderType.DEEPSEEK, config)` |
| 预期 | 返回 `DeepSeekProvider` 实例 |
| 状态 | ✅ 通过（自测 5.3）|

### T005 — ProviderFactory 创建 AnthropicProvider

| 项目 | 内容 |
|------|------|
| 描述 | 通过工厂方法创建 Anthropic 提供商实例 |
| 输入 | `ProviderFactory.create(ProviderType.ANTHROPIC, config)` |
| 预期 | 返回 `AnthropicProvider` 实例 |
| 状态 | ✅ 通过（自测 5.3）|

### T006 — ProviderFactory 创建 OllamaProvider

| 项目 | 内容 |
|------|------|
| 描述 | 通过工厂方法创建 Ollama 提供商实例 |
| 输入 | `ProviderFactory.create(ProviderType.OLLAMA, config)` |
| 预期 | 返回 `OllamaProvider` 实例 |
| 状态 | ✅ 通过（自测 5.3）|

### T007 — PROVIDER_CLASS_MAP 完整性

| 项目 | 内容 |
|------|------|
| 描述 | 验证 7 种 ProviderType 都在 PROVIDER_CLASS_MAP 中注册 |
| 输入 | 遍历所有 ProviderType 成员 |
| 预期 | 全部 7 种可成功创建 |
| 状态 | ✅ 通过（自测 5.4）|

### T008 — 三种 Provider 类继承关系

| 项目 | 内容 |
|------|------|
| 描述 | 验证 OpenAI 兼容类 / Anthropic / Ollama 的类层次结构 |
| 输入 | `isinstance` 检查 7 个 provider |
| 预期 | OpenAI/MindScope/DeepSeek/ZhipuAI/VLLM → OpenAICompatibleProvider; Anthropic → BaseProvider; Ollama → BaseProvider |
| 状态 | ✅ 通过（自测 5.9）|

### T009 — ProviderAutoDetector 显式传入

| 项目 | 内容 |
|------|------|
| 描述 | 显式传入 provider_type 应直接返回，不执行后续检测 |
| 输入 | `ProviderAutoDetector.detect(explicit=ProviderType.OPENAI)` |
| 预期 | 返回 ProviderType.OPENAI |
| 状态 | ✅ 通过（自测 5.5）|

### T010 — ProviderAutoDetector 环境变量检测

| 项目 | 内容 |
|------|------|
| 描述 | 设置 DASHSCOPE_API_KEY 后，检测应返回 MINDSCOPE |
| 输入 | 仅设置 `os.environ["DASHSCOPE_API_KEY"]` |
| 预期 | 返回 ProviderType.MINDSCOPE |
| 状态 | ✅ 通过（自测 5.6）|

### T011 — ProviderAutoDetector 无配置报错

| 项目 | 内容 |
|------|------|
| 描述 | 无任何环境变量且无本地 Ollama 时，应抛出 RuntimeError |
| 输入 | 清空所有 *_API_KEY 环境变量 |
| 预期 | 抛出 RuntimeError |
| 状态 | ✅ 通过（自测 5.6）|

### T012 — LLMHub 初始化

| 项目 | 内容 |
|------|------|
| 描述 | 验证 LLMHub 初始化后内部 provider 类型正确 |
| 输入 | `LLMHub(provider_type=ProviderType.OPENAI, model_id="gpt-4o")` |
| 预期 | hub.provider 为 OpenAIProvider 实例 |
| 状态 | ✅ 通过（自测 5.7）|

### T013 — 非法 provider_type

| 项目 | 内容 |
|------|------|
| 描述 | 传入非法 provider_type 应抛出 ValueError |
| 输入 | `ProviderFactory.create("invalid_type")` |
| 预期 | 抛出 ValueError |
| 状态 | ✅ 通过（自测 5.8）|

### T014 — Anthropic 消息格式转换

| 项目 | 内容 |
|------|------|
| 描述 | AnthropicProvider._convert_messages 正确将 system 消息提取到顶层 |
| 输入 | `[{"role":"system","content":"sys"}, {"role":"user","content":"hello"}]` |
| 预期 | 返回 system="sys", converted=[{"role":"user","content":"hello"}] |
| 状态 | ✅ 通过（自测 5.10）|

### T015 — Anthropic SDK 缺失时优雅报错

| 项目 | 内容 |
|------|------|
| 描述 | 未安装 anthropic SDK 时创建 AnthropicProvider 应报 ImportError |
| 输入 | 模拟 `_has_anthropic=False`，创建 AnthropicProvider |
| 预期 | 抛出 ImportError 并提示 `pip install anthropic` |
| 状态 | ✅ 通过（自测 5.11）|

### T016 — Ollama requests 缺失时优雅报错

| 项目 | 内容 |
|------|------|
| 描述 | 未安装 requests 时创建 OllamaProvider 应报 ImportError |
| 输入 | 模拟 `_has_requests=False`，创建 OllamaProvider |
| 预期 | 抛出 ImportError 并提示 `pip install requests` |
| 状态 | ✅ 通过（自测 5.12）|

### T017 — ProviderFactory.from_auto_detect

| 项目 | 内容 |
|------|------|
| 描述 | 通过自动检测创建 Provider |
| 输入 | 设置 OPENAI_API_KEY 环境变量 + `ProviderFactory.from_auto_detect()` |
| 预期 | 返回 OpenAIProvider 实例 |
| 状态 | ✅ 通过（自测 5.13）|

### T018 — OpenAICompatibleProvider 非流式调用

| 项目 | 内容 |
|------|------|
| 描述 | 使用 mock LLM 验证 chat() 返回预期文本 |
| 输入 | `provider.chat(messages, stream=False)` |
| 预期 | 返回非空字符串 |
| 状态 | ⏸️ 待 mock（需 pytest mock 框架） |

### T019 — OpenAICompatibleProvider 流式调用

| 项目 | 内容 |
|------|------|
| 描述 | 使用 mock LLM 验证 chat_stream() 返回 Iterator |
| 输入 | `provider.chat_stream(messages)` |
| 预期 | 返回 Iterator[str]，迭代后得到内容 |
| 状态 | ⏸️ 待 mock（需 pytest mock 框架） |

### T020 — LLMHub.think 接口兼容性

| 项目 | 内容 |
|------|------|
| 描述 | 验证 LLMHub.think() 与 HelloAgentsLLM.think() 签名兼容 |
| 输入 | `LLMHub().think(messages, stream=True, temperature=0)` |
| 预期 | 返回 Optional[str]，流式模式打印并返回完整内容 |
| 状态 | ⏸️ 待 mock（需 pytest mock 框架） |

---

## 测试状态汇总

| 类别 | 总数 | ✅ 通过 | ⏸️ 待 mock |
|------|------|--------|------------|
| 单元测试 | 13 | 13 | 0 |
| 集成测试 | 3 | 0 | 3 |
| 错误处理 | 3 | 3 | 0 |
| 兼容性 | 1 | 0 | 1 |
| **合计** | **20** | **16** | **4** |

---

## 测试范围：RFC-019 记忆系统

> 状态：✅ 已通过。已完成代码实现，并执行三轮代码迭代优化。

### M001 — MemoryType 枚举完整性

| 项目 | 内容 |
|------|------|
| 描述 | 验证四类记忆类型完整存在 |
| 输入 | 枚举所有 MemoryType 成员 |
| 预期 | 包含 working、episodic、semantic、perceptual |
| 状态 | ✅ 通过 |

### M002 — MemoryItem 默认字段

| 项目 | 内容 |
|------|------|
| 描述 | 创建 MemoryItem 时自动生成 id、created_at、updated_at |
| 输入 | `MemoryItem(type=MemoryType.WORKING, content="hello")` |
| 预期 | id 非空，时间字段存在，importance 默认值有效 |
| 状态 | ✅ 通过 |

### M003 — AgentMemory 向后兼容

| 项目 | 内容 |
|------|------|
| 描述 | 旧版 AgentMemory 的 messages / records / trajectory 行为保持不变 |
| 输入 | add_message、add_record、get_recent_messages、get_trajectory、clear |
| 预期 | 现有 Agent 代码无需修改即可通过 |
| 状态 | ✅ 通过 |

### M004 — TFIDFEmbedding 相关性排序

| 项目 | 内容 |
|------|------|
| 描述 | 使用本地 TF-IDF 计算查询和文本相关性 |
| 输入 | query="python memory"，候选文本包含相关和不相关内容 |
| 预期 | 相关文本 score 更高 |
| 状态 | ✅ 通过 |

### M005 — InMemoryStore CRUD

| 项目 | 内容 |
|------|------|
| 描述 | 验证内存存储的添加、查询、更新、删除 |
| 输入 | add/list/get/update/remove |
| 预期 | 数据一致，删除后不可再查到 |
| 状态 | ✅ 通过 |

### M006 — SQLiteMemoryStore 持久化

| 项目 | 内容 |
|------|------|
| 描述 | 验证 SQLite 存储可写入并从新实例读取 |
| 输入 | 临时 db_path，写入 MemoryItem 后重新创建 store |
| 预期 | 能读取已写入记忆 |
| 状态 | ✅ 通过 |

### M007 — WorkingMemory TTL 清理

| 项目 | 内容 |
|------|------|
| 描述 | 工作记忆支持 TTL，到期后自动清理 |
| 输入 | ttl_seconds 为负数或极短值的 MemoryItem |
| 预期 | cleanup 后过期记忆不可检索 |
| 状态 | ✅ 通过 |

### M008 — 四类记忆 add/search

| 项目 | 内容 |
|------|------|
| 描述 | Working/Episodic/Semantic/Perceptual 均可添加并检索 |
| 输入 | 分别向四类记忆写入内容后按关键词搜索 |
| 预期 | 每类记忆返回对应 MemorySearchResult |
| 状态 | ✅ 通过 |

### M009 — MemoryManager 跨类型检索排序

| 项目 | 内容 |
|------|------|
| 描述 | MemoryManager.search 跨四类记忆检索并按 score 降序返回 |
| 输入 | 多条不同相关性和不同 importance 的记忆 |
| 预期 | top_k 数量正确，分数降序 |
| 状态 | ✅ 通过 |

### M010 — MemoryManager session_id 隔离

| 项目 | 内容 |
|------|------|
| 描述 | 检索时支持按会话隔离记忆 |
| 输入 | session A/B 分别写入内容，搜索指定 session_id |
| 预期 | 只返回指定会话记忆 |
| 状态 | ✅ 通过 |

### M011 — MemoryManager update/remove

| 项目 | 内容 |
|------|------|
| 描述 | 管理器支持更新和删除记忆 |
| 输入 | add 后 update content/metadata，再 remove |
| 预期 | 更新可见，删除成功 |
| 状态 | ✅ 通过 |

### M012 — MemoryManager forget by importance

| 项目 | 内容 |
|------|------|
| 描述 | 支持基于重要性的遗忘策略 |
| 输入 | 多条不同 importance 记忆，执行低重要性遗忘 |
| 预期 | 低于阈值的记忆被删除 |
| 状态 | ✅ 通过 |

### M013 — MemoryManager forget by time

| 项目 | 内容 |
|------|------|
| 描述 | 支持基于时间的遗忘策略 |
| 输入 | 多条不同 created_at 记忆，执行时间遗忘 |
| 预期 | 早于阈值的记忆被删除 |
| 状态 | ✅ 通过 |

### M014 — MemoryManager forget by capacity

| 项目 | 内容 |
|------|------|
| 描述 | 支持基于容量的遗忘策略 |
| 输入 | 写入超过 max_items 的记忆 |
| 预期 | 遗忘后总数不超过容量限制 |
| 状态 | ✅ 通过 |

### M015 — MemoryManager consolidate

| 项目 | 内容 |
|------|------|
| 描述 | 重要性超过阈值的工作记忆整合为情景记忆 |
| 输入 | working memory 中 importance > 0.7 的记忆 |
| 预期 | consolidate 后 episodic memory 包含对应内容 |
| 状态 | ✅ 通过 |

### M016 — MemoryManager summary/stats

| 项目 | 内容 |
|------|------|
| 描述 | 支持记忆摘要和统计信息 |
| 输入 | 添加多类记忆后调用 summary、stats |
| 预期 | summary 包含关键内容，stats 包含类型计数和总数 |
| 状态 | ✅ 通过 |

### M017 — PerceptualMemory 文件后缀识别

| 项目 | 内容 |
|------|------|
| 描述 | 感知记忆根据文件后缀记录模态 metadata |
| 输入 | image.png、audio.wav、note.txt |
| 预期 | metadata 中 modality 分别为 image、audio、text |
| 状态 | ✅ 通过 |

### M018 — MemoryTool schema

| 项目 | 内容 |
|------|------|
| 描述 | MemoryTool 生成正确 OpenAI function calling schema |
| 输入 | `MemoryTool().to_openai_tool()` |
| 预期 | 包含 action、content、query、memory_type、session_id、memory_id 等参数 |
| 状态 | ✅ 通过 |

### M019 — MemoryTool 多 action 调用

| 项目 | 内容 |
|------|------|
| 描述 | 单工具通过 action 分发 add/search/update/remove/stats 等操作 |
| 输入 | 连续调用 MemoryTool.execute(action=...) |
| 预期 | 各 action 返回可读文本，状态变化正确 |
| 状态 | ✅ 通过 |

### M020 — core.py 兼容导出

| 项目 | 内容 |
|------|------|
| 描述 | core.py 从独立 memory 包重新导出兼容符号 |
| 输入 | `from hello_agents.core import AgentMemory, MemoryRecord` |
| 预期 | 导入成功，行为与 M003 一致 |
| 状态 | ✅ 通过 |

### RFC-019 测试状态汇总

| 类别 | 总数 | ✅ 通过 | ⏸️ 待实现 |
|------|------|--------|------------|
| 数据结构 | 3 | 3 | 0 |
| 嵌入与存储 | 3 | 3 | 0 |
| 记忆类型 | 2 | 2 | 0 |
| 管理器 | 8 | 8 | 0 |
| 工具集成 | 3 | 3 | 0 |
| 兼容性 | 1 | 1 | 0 |
| **合计** | **20** | **20** | **0** |

---

## 测试范围：RFC-020 Qdrant 与 Neo4j 记忆后端

> 状态：✅ 已通过。已完成代码实现，并执行三轮代码迭代优化。

### B001 — HashEmbedding deterministic vector

| 项目 | 内容 |
|------|------|
| 描述 | 验证本地 hash embedding 输出维度稳定、同文本向量一致 |
| 输入 | `HashEmbedding(dim=64).embed("hello memory")` 两次 |
| 预期 | 两次向量完全一致，长度为 64，元素为 float |
| 状态 | ✅ 通过 |

### B002 — MemoryConfig 外部后端配置

| 项目 | 内容 |
|------|------|
| 描述 | 验证 MemoryConfig 支持 Qdrant 和 Neo4j 配置 |
| 输入 | enable_qdrant=True, enable_neo4j=True |
| 预期 | 默认 URL/URI/collection/database 与 RFC-020 配置一致 |
| 状态 | ✅ 通过 |

### B003 — Qdrant health_check

| 项目 | 内容 |
|------|------|
| 描述 | 验证能连接本地 Qdrant 服务 |
| 输入 | `QdrantVectorStore(url="http://localhost:6333").health_check()` |
| 预期 | 返回 True；若服务不可用则测试失败并提示启动 Docker |
| 状态 | ✅ 通过 |

### B004 — Qdrant collection 初始化

| 项目 | 内容 |
|------|------|
| 描述 | 验证 `ha_epi` / `ha_sem` collection 可创建或复用 |
| 输入 | ensure_collection("ha_epi"), ensure_collection("ha_sem") |
| 预期 | collection 存在，维度与 HashEmbedding 一致 |
| 状态 | ✅ 通过 |

### B005 — Qdrant upsert/search/delete

| 项目 | 内容 |
|------|------|
| 描述 | 验证向量写入、检索和删除闭环 |
| 输入 | 写入一条 memory vector 后按相近 query 搜索，再删除 |
| 预期 | 搜索命中 memory_id；删除后不再命中 |
| 状态 | ✅ 通过 |

### B006 — Neo4j health_check

| 项目 | 内容 |
|------|------|
| 描述 | 验证能连接本地 Neo4j 服务 |
| 输入 | `Neo4jGraphStore(uri="bolt://localhost:7687", username="neo4j", password="password123").health_check()` |
| 预期 | 返回 True；若服务不可用则测试失败并提示启动 Docker |
| 状态 | ✅ 通过 |

### B007 — Neo4j constraints 初始化

| 项目 | 内容 |
|------|------|
| 描述 | 验证 Memory / Concept / Session 唯一约束可创建或复用 |
| 输入 | `Neo4jGraphStore.ensure_schema()` |
| 预期 | 约束创建成功，重复调用不报错 |
| 状态 | ✅ 通过 |

### B008 — Neo4j upsert memory graph

| 项目 | 内容 |
|------|------|
| 描述 | 验证记忆节点、会话节点、概念节点和关系写入 |
| 输入 | upsert_memory(item, concepts=["python", "memory"]) |
| 预期 | Neo4j 中存在 Memory、Session、Concept 以及 IN_SESSION / MENTIONS 关系 |
| 状态 | ✅ 通过 |

### B009 — Neo4j search concepts

| 项目 | 内容 |
|------|------|
| 描述 | 验证可按概念查询相关记忆 |
| 输入 | search_related("python") |
| 预期 | 返回包含 python 概念的记忆节点 |
| 状态 | ✅ 通过 |

### B010 — Neo4j delete memory graph

| 项目 | 内容 |
|------|------|
| 描述 | 验证删除 memory_id 对应节点及关系 |
| 输入 | delete_memory(memory_id) |
| 预期 | Memory 节点和相关关系被删除 |
| 状态 | ✅ 通过 |

### B011 — EpisodicMemory Qdrant 集成

| 项目 | 内容 |
|------|------|
| 描述 | 情景记忆写入本地 store 的同时写入 Qdrant |
| 输入 | enable_qdrant=True 后 add/search episodic memory |
| 预期 | 搜索结果使用 Qdrant 向量相似度参与排序 |
| 状态 | ✅ 通过 |

### B012 — SemanticMemory Qdrant + Neo4j 集成

| 项目 | 内容 |
|------|------|
| 描述 | 语义记忆同时写入 Qdrant 和 Neo4j |
| 输入 | enable_qdrant=True, enable_neo4j=True 后 add/search semantic memory |
| 预期 | 搜索结果合并向量相似度和图相似度 |
| 状态 | ✅ 通过 |

### B013 — MemoryManager 外部后端启用

| 项目 | 内容 |
|------|------|
| 描述 | MemoryManager 根据 MemoryConfig 初始化 Qdrant / Neo4j 后端 |
| 输入 | `MemoryManager(MemoryConfig(enable_qdrant=True, enable_neo4j=True))` |
| 预期 | episodic memory 具备 vector_store，semantic memory 具备 vector_store 和 graph_store |
| 状态 | ✅ 通过 |

### B014 — MemoryManager fallback 回归

| 项目 | 内容 |
|------|------|
| 描述 | 未启用外部后端时，RFC-019 本地测试路径保持可用 |
| 输入 | 默认 MemoryManager add/search |
| 预期 | 不连接 Qdrant/Neo4j，仍可本地检索 |
| 状态 | ✅ 通过 |

### B015 — MemoryTool 外部后端透明使用

| 项目 | 内容 |
|------|------|
| 描述 | MemoryTool 使用带外部后端的 MemoryManager 时无需改变 action 参数 |
| 输入 | MemoryTool(manager=external_manager).execute(action="add/search") |
| 预期 | add/search 正常，结果可读 |
| 状态 | ✅ 通过 |

### B016 — 服务不可用时错误清晰

| 项目 | 内容 |
|------|------|
| 描述 | 当 Qdrant/Neo4j 配置错误或服务不可用时，错误提示明确 |
| 输入 | 错误 URL/URI 调用 health_check 或初始化 |
| 预期 | 返回 False 或抛出带服务名和连接信息的异常 |
| 状态 | ✅ 通过 |

### RFC-020 测试状态汇总

| 类别 | 总数 | ✅ 通过 | ⏸️ 待实现 |
|------|------|--------|------------|
| 配置与 embedding | 2 | 2 | 0 |
| Qdrant 集成 | 3 | 3 | 0 |
| Neo4j 集成 | 5 | 5 | 0 |
| Memory 集成 | 5 | 5 | 0 |
| 错误处理 | 1 | 1 | 0 |
| **合计** | **16** | **16** | **0** |
