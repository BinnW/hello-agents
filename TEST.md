# HelloAgents 框架 — 测试用例

> 版本: v0.2.0 | 创建日期: 2026-04-30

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
