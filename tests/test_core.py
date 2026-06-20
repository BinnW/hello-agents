"""
helloagents_test.py — HelloAgents 框架自测
===========================================

独立测试文件，覆盖 Core Layer、Patterns、Provider Layer 全部功能。

运行方式:
    cd hello-agents && PYTHONPATH=. python3 tests/test_core.py
"""

import os
import sys

# 确保可以导入 hello_agents 和 hello_agents_impl 包
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import hello_agents_impl as ha


def test_message():
    # 基本构造与 to_dict
    msg = ha.Message("user", "你好")
    d = msg.to_dict()
    assert d == {"role": "user", "content": "你好"}
    # messages_to_dicts
    result = ha.messages_to_dicts([msg])
    assert result == [{"role": "user", "content": "你好"}]
    # timestamp 自动设置
    assert isinstance(msg.timestamp, float) and msg.timestamp > 0
    # metadata 默认空字典
    assert msg.metadata == {}
    print("✅ Message 序列化、timestamp、metadata 正常")

def test_message_to_dict_full():
    """测试 to_dict 包含 name 和 tool_call_id。"""
    msg = ha.Message("tool", "result", name="search", tool_call_id="call_123")
    d = msg.to_dict()
    assert d == {"role": "tool", "content": "result", "name": "search", "tool_call_id": "call_123"}
    print("✅ Message.to_dict 完整字段正常")

def test_message_role_validation():
    """非法 role 应抛出 ValueError。"""
    try:
        ha.Message("invalid_role", "test")
        assert False, "应抛出 ValueError"
    except ValueError as e:
        assert "invalid_role" in str(e)
    print("✅ Message 非法 role 抛出 ValueError")

def test_message_role_enum():
    """MessageRole 枚举值验证。"""
    assert ha.MessageRole.SYSTEM == "system"
    assert ha.MessageRole.USER == "user"
    assert ha.MessageRole.ASSISTANT == "assistant"
    assert ha.MessageRole.TOOL == "tool"
    # 使用枚举值构造 Message
    msg = ha.Message(ha.MessageRole.SYSTEM, "sys msg")
    assert msg.role == "system"
    print("✅ MessageRole 枚举正常")

def test_message_metadata():
    """metadata 字段可写入自定义数据。"""
    msg = ha.Message("user", "hello", metadata={"source": "test", "id": 1})
    assert msg.metadata["source"] == "test"
    assert msg.metadata["id"] == 1
    print("✅ Message metadata 自定义数据正常")


def test_tool_registry():
    registry = ha.ToolRegistry()

    def upper(text: str) -> str:
        return text.upper()

    class ReverseTool(ha.BaseTool):
        name = "reverse"
        description = "反转字符串"

        def execute(self, text: str = "") -> str:
            return text[::-1]

    registry.register_func(upper, name="upper", description="转大写")
    registry.register(ReverseTool())

    assert registry.execute("upper", text="hello") == "HELLO"
    assert registry.execute("reverse", text="hello") == "olleh"
    print("✅ ToolRegistry 注册与执行正常")


def test_agent_memory():
    memory = ha.AgentMemory()
    memory.add_message("user", "task")
    memory.add_record("execution", "code v1")
    memory.add_record("reflection", "some feedback")
    assert len(memory.messages) == 1
    assert len(memory.records) == 2
    assert "code v1" in memory.get_trajectory()
    print("✅ AgentMemory 正常")


def test_create_agent():
    class ReverseTool(ha.BaseTool):
        name = "reverse"
        description = "反转字符串"

        def execute(self, text: str = "") -> str:
            return text[::-1]

    agent = ha.create_agent("react", tools=[ReverseTool()])
    assert isinstance(agent, ha.ReActAgent)
    print("✅ create_agent('react') → ReActAgent")

    agent2 = ha.create_agent("plan_solve")
    assert isinstance(agent2, ha.PlanAndSolveAgent)
    print("✅ create_agent('plan_solve') → PlanAndSolveAgent")

    agent3 = ha.create_agent("reflection")
    assert isinstance(agent3, ha.ReflectionAgent)
    print("✅ create_agent('reflection') → ReflectionAgent")

    agent4 = ha.create_agent("orchestrator")
    assert isinstance(agent4, ha.OrchestratorAgent)
    print("✅ create_agent('orchestrator') → OrchestratorAgent")


# ═══════════════════════════════════════════════════════════════════════
# Provider Layer
# ═══════════════════════════════════════════════════════════════════════

def test_provider_type_enum():
    assert ha.ProviderType.OPENAI == "openai"
    assert ha.ProviderType.ANTHROPIC == "anthropic"
    assert ha.ProviderType.OLLAMA == "ollama"
    assert len(list(ha.ProviderType)) == 8
    print("✅ ProviderType 枚举正常 (8 种)")


def test_provider_config():
    config = ha.ProviderConfig(provider_type=ha.ProviderType.OPENAI, model_id="gpt-4o")
    assert config.provider_type == ha.ProviderType.OPENAI
    assert config.model_id == "gpt-4o"
    assert config.base_url == "https://api.openai.com/v1"
    print("✅ ProviderConfig 正常")


def test_provider_factory_create():
    provider = ha.ProviderFactory.create(
        ha.ProviderType.OPENAI,
        ha.ProviderConfig(provider_type=ha.ProviderType.OPENAI, model_id="gpt-4o"),
    )
    assert isinstance(provider, ha.OpenAIProvider)
    print("✅ ProviderFactory.create → OpenAIProvider")

    provider_ds = ha.ProviderFactory.create(
        ha.ProviderType.DEEPSEEK,
        ha.ProviderConfig(provider_type=ha.ProviderType.DEEPSEEK, model_id="deepseek-chat"),
    )
    assert isinstance(provider_ds, ha.DeepSeekProvider)
    print("✅ ProviderFactory.create → DeepSeekProvider")

    provider_anthro = ha.ProviderFactory.create(
        ha.ProviderType.ANTHROPIC,
        ha.ProviderConfig(provider_type=ha.ProviderType.ANTHROPIC, model_id="claude-sonnet-4-6"),
    )
    assert isinstance(provider_anthro, ha.AnthropicProvider)
    print("✅ ProviderFactory.create → AnthropicProvider")

    provider_ollama = ha.ProviderFactory.create(
        ha.ProviderType.OLLAMA,
        ha.ProviderConfig(provider_type=ha.ProviderType.OLLAMA, model_id="llama3"),
    )
    assert isinstance(provider_ollama, ha.OllamaProvider)
    print("✅ ProviderFactory.create → OllamaProvider")


def test_provider_class_map():
    for pt in ha.ProviderType:
        assert pt in ha.PROVIDER_CLASS_MAP, f"{pt} 未在 PROVIDER_CLASS_MAP 中注册"
    print("✅ PROVIDER_CLASS_MAP 完整 (8/8)")


def test_auto_detector_explicit():
    result = ha.ProviderAutoDetector.detect(explicit=ha.ProviderType.OPENAI)
    assert result == ha.ProviderType.OPENAI
    print("✅ ProviderAutoDetector.detect(explicit=OPENAI) → OPENAI")


def test_auto_detector_env():
    saved_keys = {k: os.environ.pop(k, None) for k in ha._ENV_KEY_MAP}
    try:
        os.environ["DASHSCOPE_API_KEY"] = "test-key"
        result = ha.ProviderAutoDetector.detect()
        assert result == ha.ProviderType.MINDSCOPE, f"Expected MINDSCOPE, got {result}"
        del os.environ["DASHSCOPE_API_KEY"]

        os.environ["ANTHROPIC_API_KEY"] = "test-key"
        result = ha.ProviderAutoDetector.detect()
        assert result == ha.ProviderType.ANTHROPIC, f"Expected ANTHROPIC, got {result}"
        del os.environ["ANTHROPIC_API_KEY"]

        print("✅ ProviderAutoDetector 环境变量检测正确")

        try:
            ha.ProviderAutoDetector.detect()
            assert False, "应抛出 RuntimeError"
        except RuntimeError:
            print("✅ ProviderAutoDetector 无配置抛出 RuntimeError")
    finally:
        for k, v in saved_keys.items():
            if v is not None:
                os.environ[k] = v


def test_llmhub():
    hub = ha.LLMHub(provider_type=ha.ProviderType.OPENAI, model_id="gpt-4o")
    assert isinstance(hub.provider, ha.OpenAIProvider)
    print("✅ LLMHub → OpenAIProvider")


def test_invalid_provider_type():
    try:
        ha.ProviderFactory.create("invalid_type")  # type: ignore
        assert False, "应抛出异常"
    except ValueError:
        print("✅ 非法 provider_type 抛出 ValueError")


def test_class_hierarchy():
    assert issubclass(ha.OpenAIProvider, ha.OpenAICompatibleProvider)
    assert issubclass(ha.MindScopeProvider, ha.OpenAICompatibleProvider)
    assert issubclass(ha.DeepSeekProvider, ha.OpenAICompatibleProvider)
    assert issubclass(ha.ZhipuAIProvider, ha.OpenAICompatibleProvider)
    assert issubclass(ha.VLLMProvider, ha.OpenAICompatibleProvider)
    assert issubclass(ha.AnthropicProvider, ha.BaseProvider)
    assert not issubclass(ha.AnthropicProvider, ha.OpenAICompatibleProvider)
    assert issubclass(ha.OllamaProvider, ha.BaseProvider)
    assert not issubclass(ha.OllamaProvider, ha.OpenAICompatibleProvider)
    print("✅ T008 — 类继承关系正确")


def test_anthropic_message_convert():
    anthro_provider = ha.ProviderFactory.create(
        ha.ProviderType.ANTHROPIC,
        ha.ProviderConfig(provider_type=ha.ProviderType.ANTHROPIC, model_id="claude-sonnet-4-6"),
    )
    sys_msg, conv = anthro_provider._convert_messages([
        {"role": "system", "content": "You are helpful."},
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi"},
    ])
    assert sys_msg == "You are helpful."
    assert conv == [{"role": "user", "content": "Hello"}, {"role": "assistant", "content": "Hi"}]
    print("✅ T014 — Anthropic 消息格式转换正确")

    sys_msg2, conv2 = anthro_provider._convert_messages([
        {"role": "system", "content": "Rule 1."},
        {"role": "system", "content": "Rule 2."},
        {"role": "user", "content": "Hello"},
    ])
    assert sys_msg2 == "Rule 1.\nRule 2."
    print("✅ T014 — 多条 system 消息合并正确")


def test_anthropic_sdk_missing():
    import hello_agents.core as fw
    original = fw._has_anthropic
    fw._has_anthropic = False
    try:
        try:
            fw.AnthropicProvider(fw.ProviderConfig(provider_type=fw.ProviderType.ANTHROPIC, model_id="test"))
            assert False, "应抛出 ImportError"
        except ImportError as e:
            assert "pip install anthropic" in str(e)
            print("✅ T015 — Anthropic SDK 缺失抛出 ImportError")
    finally:
        fw._has_anthropic = original


def test_requests_missing():
    import hello_agents.core as fw
    original = fw._has_requests
    fw._has_requests = False
    try:
        try:
            fw.OllamaProvider(fw.ProviderConfig(provider_type=fw.ProviderType.OLLAMA, model_id="test"))
            assert False, "应抛出 ImportError"
        except ImportError as e:
            assert "pip install requests" in str(e)
            print("✅ T016 — requests 缺失抛出 ImportError")
    finally:
        fw._has_requests = original


def test_provider_factory_auto_detect():
    saved_keys = {k: os.environ.pop(k, None) for k in ha._ENV_KEY_MAP}
    try:
        os.environ["OPENAI_API_KEY"] = "test-key"
        p = ha.ProviderFactory.from_auto_detect(model_id="gpt-4o")
        assert isinstance(p, ha.OpenAIProvider)
        assert p.config.model_id == "gpt-4o"
        print("✅ T017 — ProviderFactory.from_auto_detect")
    finally:
        for k, v in saved_keys.items():
            if v is not None:
                os.environ[k] = v


# ═══════════════════════════════════════════════════════════════════════
# Mock LLM — 用于流式测试
# ═══════════════════════════════════════════════════════════════════════

class MockLLM:
    """注入给 Agent 的模拟 LLM，可定制 stream_think 和 think 返回值。"""

    def __init__(self, tokens=None, response=""):
        self.tokens = tokens or []  # 每元素为一个 _llm_call_stream 调用的完整文本
        self.response = response
        self._think_calls = []  # 记录 think 调用参数
        self._call_index = 0

    def stream_think(self, messages, temperature=0.0):
        if self._call_index < len(self.tokens):
            token = self.tokens[self._call_index]
            self._call_index += 1
            yield token
        else:
            yield ""

    def think(self, messages, stream=True, temperature=0.0):
        self._think_calls.append({"messages": messages, "temperature": temperature})
        if self._call_index < len(self.tokens):
            token = self.tokens[self._call_index]
            self._call_index += 1
            return token
        return self.response


def _make_react_agent(llm, tools=None):
    """创建一个预配置的 ReActAgent 用于测试。"""
    from hello_agents.core import AgentConfig, ToolRegistry
    config = AgentConfig(max_steps=5)
    registry = ToolRegistry()
    if tools:
        for t in tools:
            registry.register(t)
    agent = ha.ReActAgent(llm=llm, config=config, tool_registry=registry)
    # 预先写入 system + user 到 memory，因为 run_stream 需要 messages[0], messages[1]
    agent.memory.add_message("system", "test system prompt")
    agent.memory.add_message("user", "test task")
    return agent


# ── 流式自测 ────────────────────────────────────────────────────────────

def test_event_classes():
    """验证 9 种事件类型的字段。"""
    assert ha.LLMTokenEvent(token="hi").token == "hi"
    assert ha.LLMTokenEvent().type == "token"

    assert ha.ThoughtEvent(content="思考", step=3).step == 3
    assert ha.ThoughtEvent().type == "thought"

    assert ha.ActionEvent(tool_name="search", tool_input="q", step=1).tool_name == "search"
    assert ha.ActionEvent().type == "action"

    assert ha.ObservationEvent(content="结果", tool_name="search").tool_name == "search"
    assert ha.ObservationEvent().type == "observation"

    assert ha.PlanEvent(steps=["a", "b"]).steps == ["a", "b"]
    assert ha.PlanEvent().type == "plan"

    assert ha.ReflectionEvent(feedback="反馈", iteration=2).iteration == 2
    assert ha.ReflectionEvent().type == "reflection"

    assert ha.SubTaskEvent(agent_name="A", sub_task="T", result="R").result == "R"
    assert ha.SubTaskEvent().type == "subtask"

    assert ha.FinalResultEvent(result="42").result == "42"
    assert ha.FinalResultEvent().type == "finish"

    # AgentEvent 基类
    assert isinstance(ha.LLMTokenEvent(), ha.AgentEvent)
    assert isinstance(ha.FinalResultEvent(), ha.AgentEvent)
    print("✅ 9 种事件类型字段正确")


def test_llm_call_stream_yields_tokens():
    """_llm_call_stream 应产出 LLMTokenEvent。"""

    class TokenStreamLLM:
        def stream_think(self, messages, temperature=0.0):
            yield from ["Hello", " ", "World"]

    llm = TokenStreamLLM()
    agent = _make_react_agent(llm)
    events = list(agent._llm_call_stream([ha.Message("user", "hi")]))
    assert len(events) == 3
    assert all(isinstance(e, ha.LLMTokenEvent) for e in events)
    assert "".join(e.token for e in events) == "Hello World"
    print("✅ _llm_call_stream 产出 LLMTokenEvent")


def test_llm_call_stream_fallback():
    """无 stream_think 时回退到 think()。"""

    class ThinkOnlyLLM:
        def think(self, messages, stream=True, temperature=0.0):
            return "fallback text"

    llm = ThinkOnlyLLM()
    agent = _make_react_agent(llm)
    events = list(agent._llm_call_stream([ha.Message("user", "hi")]))
    assert len(events) == 1
    assert events[0].token == "fallback text"
    print("✅ _llm_call_stream fallback 正常")


def test_react_stream_finish():
    """ReActAgent 流式 — Finish 路径。"""
    llm = MockLLM(tokens=["Thought: done\nAction: Finish[42]"])
    agent = _make_react_agent(llm)
    events = list(agent._run_impl_stream("test"))

    event_types = [e.type for e in events]
    assert "token" in event_types
    assert "thought" in event_types
    assert "finish" in event_types, f"Expected finish, got {event_types}"
    finish_event = events[-1]
    assert isinstance(finish_event, ha.FinalResultEvent)
    assert finish_event.result == "42"
    print("✅ ReActAgent 流式 — Finish 路径正确")


def test_react_stream_tool_call():
    """ReActAgent 流式 — 工具调用路径。"""

    class EchoTool(ha.BaseTool):
        name = "echo"
        description = "回显"

        def execute(self, input: str = "") -> str:
            return input

    llm = MockLLM(tokens=[
        "Thought: test\nAction: echo[hello]",  # step 1 — tool call
        "Thought: done\nAction: Finish[done]",   # step 2 — finish
    ])
    agent = _make_react_agent(llm, tools=[EchoTool()])
    events = list(agent._run_impl_stream("test"))

    event_types = [e.type for e in events]
    assert "action" in event_types, f"Expected action, got {event_types}"
    assert "observation" in event_types, f"Expected observation, got {event_types}"
    assert "finish" in event_types

    action_events = [e for e in events if isinstance(e, ha.ActionEvent)]
    obs_events = [e for e in events if isinstance(e, ha.ObservationEvent)]
    assert action_events[0].tool_name == "echo"
    assert action_events[0].tool_input == "hello"
    assert "hello" in obs_events[0].content
    print("✅ ReActAgent 流式 — 工具调用路径正确")


def test_plan_solve_stream():
    """PlanAndSolveAgent 流式 — 产出 PlanEvent。"""
    llm = MockLLM(response='["步骤1", "步骤2"]')
    agent = ha.PlanAndSolveAgent(llm=llm, config=ha.AgentConfig(max_steps=3))
    agent.memory.add_message("user", "test task")
    agent.memory.add_record("task", "test task")
    events = list(agent._run_impl_stream("test task"))

    plan_events = [e for e in events if isinstance(e, ha.PlanEvent)]
    assert len(plan_events) == 1
    assert plan_events[0].steps == ["步骤1", "步骤2"]
    assert events[-1].type == "finish"
    print("✅ PlanAndSolveAgent 流式 — 产出 PlanEvent")


def test_reflection_stream():
    """ReflectionAgent 流式 — 产出 ReflectionEvent。"""
    llm = MockLLM(
        tokens=["code v1"],
        response="code v1",
    )
    agent = ha.ReflectionAgent(llm=llm, config=ha.AgentConfig(max_steps=5), max_iterations=2)
    agent.memory.add_message("user", "test task")
    agent.memory.add_record("task", "test task")

    # 注入自定义 LLM 来模拟反思过程
    class ReflectMockLLM:
        def __init__(self):
            self.call_count = 0
        def stream_think(self, messages, temperature=0.0):
            self.call_count += 1
            if self.call_count == 1:
                yield from ["code v1"]
            elif self.call_count == 2:
                self.call_count = 0  # reset for next iteration
                yield from ["无需改进"]
            else:
                yield from ["improved code"]

    agent.llm = ReflectMockLLM()
    events = list(agent._run_impl_stream("test task"))

    reflection_events = [e for e in events if isinstance(e, ha.ReflectionEvent)]
    assert len(reflection_events) == 1
    assert "无需改进" in reflection_events[0].feedback
    assert events[-1].type == "finish"
    print("✅ ReflectionAgent 流式 — 产出 ReflectionEvent")


def test_orchestrator_stream():
    """OrchestratorAgent 流式 — 产出 SubTaskEvent。"""

    class MockSubAgent(ha.BaseAgent):
        def _run_impl(self, task):
            return f"done: {task}"
        def _run_impl_stream(self, task):
            yield ha.FinalResultEvent(result=f"done: {task}")
            return
        def run(self, task):
            self.memory.add_message("user", task)
            self.memory.add_record("task", task)
            result = self._run_impl(task)
            self.memory.add_record("result", result)
            return result

    plan_llm = MockLLM(response='[{"agent": "sub1", "sub_task": "task1"}]')
    agent = ha.OrchestratorAgent(llm=plan_llm, config=ha.AgentConfig(max_steps=5))
    agent.register_agent("sub1", MockSubAgent(llm=plan_llm))
    agent.memory.add_message("user", "orchestrate")
    agent.memory.add_record("task", "orchestrate")

    events = list(agent._run_impl_stream("orchestrate"))

    plan_events = [e for e in events if isinstance(e, ha.PlanEvent)]
    assert len(plan_events) == 1

    subtask_events = [e for e in events if isinstance(e, ha.SubTaskEvent)]
    assert len(subtask_events) == 1
    assert subtask_events[0].agent_name == "sub1"
    assert subtask_events[0].sub_task == "task1"

    assert events[-1].type == "finish"
    print("✅ OrchestratorAgent 流式 — 产出 SubTaskEvent")


def test_backward_compat_run_returns_str():
    """run() 仍然返回 str（向后兼容）。"""
    llm = MockLLM(response="code")
    agent = ha.ReflectionAgent(llm=llm, config=ha.AgentConfig(max_steps=3), max_iterations=1)
    result = agent.run("write code")
    assert isinstance(result, str)
    assert "code" in result
    print("✅ run() 向后兼容 — 返回 str")


# ═══════════════════════════════════════════════════════════════════════
# SimpleAgent 自测
# ═══════════════════════════════════════════════════════════════════════

def _make_simple_agent(llm, tools=None, **kwargs):
    """创建一个预配置的 SimpleAgent 用于测试。"""
    config = ha.AgentConfig(max_steps=5)
    registry = ha.ToolRegistry()
    if tools:
        for t in tools:
            registry.register(t)
    agent = ha.SimpleAgent(llm=llm, config=config, tool_registry=registry, **kwargs)
    return agent


def test_simple_agent_no_tools():
    """SimpleAgent 无工具时直接返回 LLM 响应。"""
    llm = MockLLM(response="你好，有什么可以帮你的？")
    agent = _make_simple_agent(llm)
    result = agent.run("hello")
    assert "你好" in result
    print("✅ SimpleAgent 无工具 — 直接返回响应")


def test_simple_agent_with_tools():
    """SimpleAgent 工具调用路径。"""

    class CalcTool(ha.BaseTool):
        name = "calc"
        description = "计算数学表达式"

        def execute(self, input: str = "") -> str:
            return str(eval(input))

    llm = MockLLM(tokens=[
        "Tool: calc[2+3]",          # step 1 — tool call
        "结果是 5",                   # step 2 — final answer
    ])
    agent = _make_simple_agent(llm, tools=[CalcTool()])
    result = agent.run("2+3 等于多少？")
    assert "5" in result
    print("✅ SimpleAgent 工具调用 — 执行并返回最终答案")


def test_simple_agent_chat():
    """SimpleAgent.chat() 单轮对话便利方法。"""
    llm = MockLLM(response="Hello!")
    agent = _make_simple_agent(llm)
    result = agent.chat("hi")
    assert result == "Hello!"
    assert len(agent.memory.messages) == 2  # user + assistant
    print("✅ SimpleAgent.chat() 便利方法正常")


def test_simple_agent_chat_stream():
    """SimpleAgent.chat_stream() 单轮流式对话。"""

    class HelloLLM:
        def stream_think(self, messages, temperature=0.0):
            yield from ["Hello", " World"]

    llm = HelloLLM()
    agent = _make_simple_agent(llm)
    events = list(agent.chat_stream("hi"))
    assert events[-1].type == "finish"
    assert events[-1].result == "Hello World"
    print("✅ SimpleAgent.chat_stream() 便利方法正常")


def test_simple_agent_use_tool():
    """SimpleAgent.use_tool() 直接调用已注册工具。"""

    class UpperTool(ha.BaseTool):
        name = "upper"
        description = "转大写"

        def execute(self, input: str = "") -> str:
            return input.upper()

    llm = MockLLM()
    agent = _make_simple_agent(llm, tools=[UpperTool()])
    result = agent.use_tool("upper", input="hello")
    assert result == "HELLO"
    print("✅ SimpleAgent.use_tool() 便利方法正常")


def test_simple_agent_custom_prompt():
    """SimpleAgent 自定义系统提示词。"""
    custom_prompt = "你是一个 Python 专家。{tool_section}"
    llm = MockLLM(response="def hello(): return 'world'")

    class CodeTool(ha.BaseTool):
        name = "run"
        description = "运行代码"

        def execute(self, input: str = "") -> str:
            return f"output: {input}"

    agent = _make_simple_agent(llm, tools=[CodeTool()], system_prompt=custom_prompt)
    # 验证 tool_section 被注入到自定义 prompt 中
    system_msg = agent._build_system_prompt()
    assert "Python 专家" in system_msg
    assert "run" in system_msg
    print("✅ SimpleAgent 自定义 system_prompt + 工具注入正常")


def test_simple_agent_max_turns():
    """SimpleAgent 超过 max_turns 抛出 RuntimeError。"""
    llm = MockLLM(tokens=["Tool: echo[hi]", "Tool: echo[hi]", "Tool: echo[hi]"])

    class EchoTool(ha.BaseTool):
        name = "echo"
        description = "回显"

        def execute(self, input: str = "") -> str:
            return input

    agent = _make_simple_agent(llm, tools=[EchoTool()], max_turns=2)
    try:
        agent.run("test")
        assert False, "应抛出 RuntimeError"
    except RuntimeError as e:
        assert "最大对话轮数" in str(e)
    print("✅ SimpleAgent max_turns 超限抛出 RuntimeError")


def test_simple_agent_build_prompt_no_tools():
    """_build_system_prompt 无工具时包含提示。"""
    llm = MockLLM()
    agent = _make_simple_agent(llm)
    prompt = agent._build_system_prompt()
    assert "无可用工具" in prompt
    print("✅ SimpleAgent._build_system_prompt 无工具提示正常")


def test_simple_agent_run_stream():
    """SimpleAgent.run_stream() 流式入口。"""
    llm = MockLLM(tokens=["直接回答"])
    agent = _make_simple_agent(llm)
    events = list(agent.run_stream("test"))
    event_types = [e.type for e in events]
    assert "finish" in event_types
    finish = events[-1]
    assert isinstance(finish, ha.FinalResultEvent)
    assert finish.result == "直接回答"
    print("✅ SimpleAgent.run_stream() 流式入口正常")


def test_simple_agent_run_stream_tool_call():
    """SimpleAgent.run_stream() 流式 — 工具调用路径。"""

    class EchoTool(ha.BaseTool):
        name = "echo"
        description = "回显"

        def execute(self, input: str = "") -> str:
            return input

    llm = MockLLM(tokens=[
        "Tool: echo[hello world]",
        "完成",
    ])
    agent = _make_simple_agent(llm, tools=[EchoTool()])
    events = list(agent.run_stream("test"))

    event_types = [e.type for e in events]
    assert "action" in event_types, f"Expected action, got {event_types}"
    assert "observation" in event_types, f"Expected observation, got {event_types}"
    assert "finish" in event_types

    action_events = [e for e in events if isinstance(e, ha.ActionEvent)]
    obs_events = [e for e in events if isinstance(e, ha.ObservationEvent)]
    assert action_events[0].tool_name == "echo"
    assert action_events[0].tool_input == "hello world"
    assert "hello world" in obs_events[0].content
    print("✅ SimpleAgent.run_stream() 流式 — 工具调用路径正确")


def test_create_agent_simple():
    """create_agent('simple') 返回 SimpleAgent。"""
    agent = ha.create_agent("simple")
    assert isinstance(agent, ha.SimpleAgent)
    print("✅ create_agent('simple') → SimpleAgent")


# ═══════════════════════════════════════════════════════════════════════
# FunctionCallAgent 自测
# ═══════════════════════════════════════════════════════════════════════


class MockToolCall:
    """模拟 OpenAI tool_call 对象。"""
    def __init__(self, id, name, arguments):
        self.id = id
        self.function = MockFunction(name, arguments)


class MockFunction:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


class MockMessage:
    """模拟 OpenAI ChatCompletionMessage。"""
    def __init__(self, content=None, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls


class MockToolClient:
    """模拟 OpenAI 客户端，支持 tools 参数。"""
    def __init__(self, messages_sequence=None):
        self.messages_sequence = messages_sequence or []
        self._call_index = 0
        self.chat = MockChat(self)

    def get_next_message(self):
        if self._call_index < len(self.messages_sequence):
            msg = self.messages_sequence[self._call_index]
            self._call_index += 1
            return msg
        return MockMessage(content="")


class MockChat:
    def __init__(self, client):
        self.completions = MockCompletions(client)


class MockCompletions:
    def __init__(self, client):
        self._client = client

    def create(self, model, messages, tools=None, temperature=0.0):
        msg = self._client.get_next_message()
        return MockResponse(msg)


class MockResponse:
    def __init__(self, message):
        self.choices = [MockChoice(message)]


class MockChoice:
    def __init__(self, message):
        self.message = message


class FunctionCallMockLLM:
    """模拟 HelloAgentsLLM，提供 client 和 model 属性。"""
    def __init__(self, messages_sequence=None):
        self.model = "test-model"
        self._client = MockToolClient(messages_sequence)

    @property
    def client(self):
        return self._client


def _make_function_call_agent(llm=None, tools=None, **kwargs):
    """创建预配置的 FunctionCallAgent 用于测试。"""
    config = ha.AgentConfig(max_steps=5)
    registry = ha.ToolRegistry()
    if tools:
        for t in tools:
            registry.register(t)
    return ha.FunctionCallAgent(llm=llm, config=config, tool_registry=registry, **kwargs)


def test_function_call_agent_build_schemas():
    """_build_tool_schemas 生成正确的 OpenAI function calling schema。"""

    class EchoTool(ha.BaseTool):
        name = "echo"
        description = "回显输入内容"

        def execute(self, input: str = "") -> str:
            return input

    llm = FunctionCallMockLLM()
    agent = _make_function_call_agent(llm, tools=[EchoTool()])
    schemas = agent._build_tool_schemas()

    assert len(schemas) == 1
    assert schemas[0]["type"] == "function"
    assert schemas[0]["function"]["name"] == "echo"
    assert schemas[0]["function"]["description"] == "回显输入内容"
    assert schemas[0]["function"]["parameters"]["type"] == "object"
    assert "input" in schemas[0]["function"]["parameters"]["properties"]
    assert schemas[0]["function"]["parameters"]["required"] == ["input"]
    print("✅ FunctionCallAgent._build_tool_schemas 正确")


def test_function_call_agent_extract_content():
    """_extract_message_content 正确提取文本。"""
    llm = FunctionCallMockLLM()
    agent = _make_function_call_agent(llm)

    msg_with_content = MockMessage(content="Hello world")
    assert agent._extract_message_content(msg_with_content) == "Hello world"

    msg_without_content = MockMessage(content=None)
    assert agent._extract_message_content(msg_without_content) == ""

    msg_empty = MockMessage(content="")
    assert agent._extract_message_content(msg_empty) == ""
    print("✅ FunctionCallAgent._extract_message_content 正确")


def test_function_call_agent_parse_arguments():
    """_parse_function_call_arguments 正确解析 JSON 参数。"""
    llm = FunctionCallMockLLM()
    agent = _make_function_call_agent(llm)

    # 正常 JSON
    result = agent._parse_function_call_arguments('{"input": "hello"}')
    assert result == {"input": "hello"}

    # 已经是 dict
    result = agent._parse_function_call_arguments({"input": "world"})
    assert result == {"input": "world"}

    # 非标准 JSON，fallback 到 input
    result = agent._parse_function_call_arguments("plain text")
    assert result == {"input": "plain text"}
    print("✅ FunctionCallAgent._parse_function_call_arguments 正确")


def test_function_call_agent_convert_types():
    """_convert_parameter_types 正确转换参数类型。"""
    llm = FunctionCallMockLLM()
    agent = _make_function_call_agent(llm)

    # int
    result = agent._convert_parameter_types({"count": "42"})
    assert result["count"] == 42
    assert isinstance(result["count"], int)

    # float
    result = agent._convert_parameter_types({"price": "3.14"})
    assert result["price"] == 3.14
    assert isinstance(result["price"], float)

    # bool
    result = agent._convert_parameter_types({"flag": "true"})
    assert result["flag"] is True

    # 保持非字符串
    result = agent._convert_parameter_types({"data": [1, 2, 3]})
    assert result["data"] == [1, 2, 3]
    print("✅ FunctionCallAgent._convert_parameter_types 正确")


def test_function_call_agent_no_tools():
    """FunctionCallAgent 无工具时直接返回文本响应。"""
    llm = FunctionCallMockLLM(messages_sequence=[
        MockMessage(content="你好，有什么可以帮助你的？"),
    ])
    agent = _make_function_call_agent(llm)
    result = agent.run("hello")
    assert "你好" in result
    print("✅ FunctionCallAgent 无工具 — 直接返回文本")


def test_function_call_agent_with_tools():
    """FunctionCallAgent 工具调用路径。"""

    class CalcTool(ha.BaseTool):
        name = "calc"
        description = "计算数学表达式"

        def execute(self, input: str = "") -> str:
            return str(eval(input))

    llm = FunctionCallMockLLM(messages_sequence=[
        MockMessage(
            content=None,
            tool_calls=[MockToolCall("call_1", "calc", '{"input": "2+3"}')],
        ),
        MockMessage(content="结果是 5"),
    ])
    agent = _make_function_call_agent(llm, tools=[CalcTool()])
    result = agent.run("2+3 等于多少？")
    assert "5" in result
    print("✅ FunctionCallAgent 工具调用 — 执行并返回最终答案")


def test_function_call_agent_max_turns():
    """FunctionCallAgent 超过 max_turns 抛出 RuntimeError。"""
    tool_calls = [MockToolCall("call_1", "echo", '{"input": "hi"}')]

    class EchoTool(ha.BaseTool):
        name = "echo"
        description = "回显"

        def execute(self, input: str = "") -> str:
            return input

    llm = FunctionCallMockLLM(messages_sequence=[
        MockMessage(content=None, tool_calls=tool_calls),
        MockMessage(content=None, tool_calls=tool_calls),
        MockMessage(content=None, tool_calls=tool_calls),
    ])
    agent = _make_function_call_agent(llm, tools=[EchoTool()], max_turns=2)
    try:
        agent.run("test")
        assert False, "应抛出 RuntimeError"
    except RuntimeError as e:
        assert "最大对话轮数" in str(e)
    print("✅ FunctionCallAgent max_turns 超限抛出 RuntimeError")


def test_function_call_agent_run_stream():
    """FunctionCallAgent.run_stream() 无工具时流式入口。"""
    llm = FunctionCallMockLLM(messages_sequence=[
        MockMessage(content="直接回答"),
    ])
    agent = _make_function_call_agent(llm)
    events = list(agent.run_stream("test"))
    event_types = [e.type for e in events]
    assert "finish" in event_types
    finish = events[-1]
    assert isinstance(finish, ha.FinalResultEvent)
    assert finish.result == "直接回答"
    print("✅ FunctionCallAgent.run_stream() 无工具 — 流式正常")


def test_function_call_agent_run_stream_tool_call():
    """FunctionCallAgent.run_stream() 流式 — 工具调用路径。"""

    class EchoTool(ha.BaseTool):
        name = "echo"
        description = "回显"

        def execute(self, input: str = "") -> str:
            return input

    llm = FunctionCallMockLLM(messages_sequence=[
        MockMessage(
            content=None,
            tool_calls=[MockToolCall("call_1", "echo", '{"input": "hello world"}')],
        ),
        MockMessage(content="完成"),
    ])
    agent = _make_function_call_agent(llm, tools=[EchoTool()])
    events = list(agent.run_stream("test"))

    event_types = [e.type for e in events]
    assert "action" in event_types, f"Expected action, got {event_types}"
    assert "observation" in event_types, f"Expected observation, got {event_types}"
    assert "finish" in event_types

    action_events = [e for e in events if isinstance(e, ha.ActionEvent)]
    obs_events = [e for e in events if isinstance(e, ha.ObservationEvent)]
    assert action_events[0].tool_name == "echo"
    assert action_events[0].tool_input == '{"input": "hello world"}'
    assert "hello world" in obs_events[0].content
    print("✅ FunctionCallAgent.run_stream() 流式 — 工具调用路径正确")


def test_create_agent_function_call():
    """create_agent('function_call') 返回 FunctionCallAgent。"""
    agent = ha.create_agent("function_call")
    assert isinstance(agent, ha.FunctionCallAgent)
    print("✅ create_agent('function_call') → FunctionCallAgent")


def test_function_call_agent_custom_prompt():
    """FunctionCallAgent 自定义系统提示词。"""
    custom_prompt = "你是一个数学专家。"
    llm = FunctionCallMockLLM(messages_sequence=[
        MockMessage(content="42"),
    ])
    agent = _make_function_call_agent(llm, system_prompt=custom_prompt)
    result = agent.run("答案是什么？")
    assert "42" in result
    # 验证自定义 prompt 被使用
    assert agent.system_prompt == custom_prompt
    print("✅ FunctionCallAgent 自定义 system_prompt 正常")


# ── RFC-015 ToolParameter & to_openai_tool ──────────────────────────────

def test_tool_parameter_basic():
    """ToolParameter 基本创建和字段访问。"""
    param = ha.ToolParameter(
        name="text",
        type="string",
        description="要处理的文本",
        required=True,
    )
    assert param.name == "text"
    assert param.type == "string"
    assert param.description == "要处理的文本"
    assert param.required is True
    assert param.default is None
    print("✅ ToolParameter 基本字段正常")


def test_tool_parameter_defaults():
    """ToolParameter 默认值。"""
    param = ha.ToolParameter(name="count")
    assert param.name == "count"
    assert param.type == "string"
    assert param.description == ""
    assert param.required is False
    assert param.default is None
    print("✅ ToolParameter 默认值正常")


def test_base_tool_to_openai_with_params():
    """BaseTool.to_openai_tool() 使用 ToolParameter 生成精确 schema。"""

    class WeatherTool(ha.BaseTool):
        name = "get_weather"
        description = "查询指定城市的天气"
        parameters = [
            ha.ToolParameter(
                name="city",
                type="string",
                description="城市名称",
                required=True,
            ),
            ha.ToolParameter(
                name="unit",
                type="string",
                description="温度单位，celsius 或 fahrenheit",
                required=False,
                default="celsius",
            ),
        ]

        def execute(self, city: str = "", unit: str = "celsius") -> str:
            return f"{city}: 22°{unit[0].upper()}"

    tool = WeatherTool()
    schema = tool.to_openai_tool()

    assert schema["type"] == "function"
    fn = schema["function"]
    assert fn["name"] == "get_weather"
    assert fn["description"] == "查询指定城市的天气"
    params = fn["parameters"]
    assert params["type"] == "object"
    assert "city" in params["properties"]
    assert params["properties"]["city"]["type"] == "string"
    assert params["properties"]["city"]["description"] == "城市名称"
    assert "unit" in params["properties"]
    assert params["properties"]["unit"]["default"] == "celsius"
    assert params["required"] == ["city"]
    print("✅ BaseTool.to_openai_tool() 带 ToolParameter 正常")


def test_base_tool_to_openai_without_params():
    """BaseTool.to_openai_tool() 无 parameters 时生成默认 input:string schema。"""

    class SimpleTool(ha.BaseTool):
        name = "simple"
        description = "一个简单工具"

        def execute(self, input: str = "") -> str:
            return input.upper()

    tool = SimpleTool()
    schema = tool.to_openai_tool()

    assert schema["type"] == "function"
    fn = schema["function"]
    assert fn["name"] == "simple"
    params = fn["parameters"]
    assert "input" in params["properties"]
    assert params["properties"]["input"]["type"] == "string"
    assert params["required"] == ["input"]
    print("✅ BaseTool.to_openai_tool() 无 ToolParameter 回退默认 schema")


def test_function_tool_with_parameters():
    """FunctionTool 支持传入 ToolParameter 列表。"""

    def add(a: str, b: str) -> str:
        return str(float(a) + float(b))

    tool = ha.FunctionTool(
        func=add,
        name="add",
        description="计算两数之和",
        parameters=[
            ha.ToolParameter(name="a", type="number", description="第一个数", required=True),
            ha.ToolParameter(name="b", type="number", description="第二个数", required=True),
        ],
    )
    assert len(tool.parameters) == 2
    assert tool.parameters[0].name == "a"
    assert tool.parameters[1].name == "b"

    schema = tool.to_openai_tool()
    fn = schema["function"]
    assert "a" in fn["parameters"]["properties"]
    assert "b" in fn["parameters"]["properties"]
    assert fn["parameters"]["properties"]["a"]["type"] == "number"
    print("✅ FunctionTool 支持 ToolParameter 列表")


def test_function_call_agent_uses_to_openai_tool():
    """FunctionCallAgent._build_tool_schemas() 调用 to_openai_tool()。"""

    class CalculatorTool(ha.BaseTool):
        name = "calculate"
        description = "执行数学计算"
        parameters = [
            ha.ToolParameter(
                name="expression",
                type="string",
                description="数学表达式",
                required=True,
            ),
        ]

        def execute(self, expression: str = "") -> str:
            return f"result: {eval(expression)}"

    tool = CalculatorTool()
    llm = FunctionCallMockLLM()
    agent = _make_function_call_agent(llm, tools=[tool])
    schemas = agent._build_tool_schemas()

    assert len(schemas) == 1
    fn = schemas[0]["function"]
    assert fn["name"] == "calculate"
    # 使用 ToolParameter 定义，而非默认 input
    assert "expression" in fn["parameters"]["properties"]
    assert fn["parameters"]["properties"]["expression"]["type"] == "string"
    assert fn["parameters"]["required"] == ["expression"]
    print("✅ FunctionCallAgent._build_tool_schemas 集成 to_openai_tool() 正常")


# ── RFC-018 并行工具执行测试 ──────────────────────────────────────────────


def test_parallel_tool_execution():
    """parallel_tools=True 时多个 tool_call 并行执行。"""
    tool_call_msg = MockMessage(content=None, tool_calls=[
        MockToolCall(id="call_1", name="echo1", arguments='{"input": "a"}'),
        MockToolCall(id="call_2", name="echo2", arguments='{"input": "b"}'),
    ])
    final_msg = MockMessage(content="done", tool_calls=None)

    llm = FunctionCallMockLLM(messages_sequence=[tool_call_msg, final_msg])
    config = ha.AgentConfig(max_steps=5, parallel_tools=True)
    registry = ha.ToolRegistry()
    registry.register(_make_echo_tool("echo1"))
    registry.register(_make_echo_tool("echo2"))
    agent = ha.FunctionCallAgent(llm=llm, config=config, tool_registry=registry)
    result = agent.run("test")
    assert "done" in result
    print("✅ 并行工具执行正常")


def test_parallel_tool_execution_stream():
    """parallel_tools=True 流式模式：所有 ActionEvent 先于所有 ObservationEvent。"""
    tool_call_msg = MockMessage(content=None, tool_calls=[
        MockToolCall(id="call_1", name="echo1", arguments='{"input": "x"}'),
        MockToolCall(id="call_2", name="echo2", arguments='{"input": "y"}'),
    ])
    final_msg = MockMessage(content="done", tool_calls=None)

    llm = FunctionCallMockLLM(messages_sequence=[tool_call_msg, final_msg])
    config = ha.AgentConfig(max_steps=5, parallel_tools=True)
    registry = ha.ToolRegistry()
    registry.register(_make_echo_tool("echo1"))
    registry.register(_make_echo_tool("echo2"))
    agent = ha.FunctionCallAgent(llm=llm, config=config, tool_registry=registry)

    events = list(agent.run_stream("test"))
    action_events = [e for e in events if e.type == "action"]
    obs_events = [e for e in events if e.type == "observation"]

    assert len(action_events) == 2
    assert len(obs_events) == 2

    # 并行模式：所有 ActionEvent 排在所有 ObservationEvent 之前
    last_action_idx = max(i for i, e in enumerate(events) if e.type == "action")
    first_obs_idx = min(i for i, e in enumerate(events) if e.type == "observation")
    assert last_action_idx < first_obs_idx, "并行模式：ActionEvent 应在 ObservationEvent 之前"
    print("✅ 并行流式 — ActionEvent 先于 ObservationEvent")


def test_parallel_tool_single_tool_fallback():
    """仅一个 tool_call 时即使 parallel_tools=True 也正常工作。"""
    tool_call_msg = MockMessage(content=None, tool_calls=[
        MockToolCall(id="call_1", name="echo1", arguments='{"input": "single"}'),
    ])
    final_msg = MockMessage(content="ok", tool_calls=None)

    llm = FunctionCallMockLLM(messages_sequence=[tool_call_msg, final_msg])
    config = ha.AgentConfig(max_steps=5, parallel_tools=True)
    registry = ha.ToolRegistry()
    registry.register(_make_echo_tool("echo1"))
    agent = ha.FunctionCallAgent(llm=llm, config=config, tool_registry=registry)
    result = agent.run("test")
    assert "ok" in result
    print("✅ 单工具并行标志 — 回退到顺序执行正常")


def test_parallel_tools_default_false():
    """默认 parallel_tools=False 时顺序执行（向后兼容）。"""
    tool_call_msg = MockMessage(content=None, tool_calls=[
        MockToolCall(id="call_1", name="echo1", arguments='{"input": "a"}'),
        MockToolCall(id="call_2", name="echo2", arguments='{"input": "b"}'),
    ])
    final_msg = MockMessage(content="done", tool_calls=None)

    llm = FunctionCallMockLLM(messages_sequence=[tool_call_msg, final_msg])
    config = ha.AgentConfig(max_steps=5)  # parallel_tools defaults to False
    registry = ha.ToolRegistry()
    registry.register(_make_echo_tool("echo1"))
    registry.register(_make_echo_tool("echo2"))
    agent = ha.FunctionCallAgent(llm=llm, config=config, tool_registry=registry)

    events = list(agent.run_stream("test"))
    action_events = [e for e in events if e.type == "action"]
    obs_events = [e for e in events if e.type == "observation"]

    assert len(action_events) == 2
    assert len(obs_events) == 2

    # 顺序模式：ActionEvent 和 ObservationEvent 交错 (A, O, A, O)
    first_obs_idx = min(i for i, e in enumerate(events) if e.type == "observation")
    second_action_idx = max(i for i, e in enumerate(events) if e.type == "action")
    assert first_obs_idx < second_action_idx, "顺序模式：Action 和 Observation 应交错"
    print("✅ 默认顺序执行 — 向后兼容")


def _make_echo_tool(name: str = "echo"):
    """创建一个简单的 Echo 工具用于测试。"""
    class EchoTool(ha.BaseTool):
        parameters = [
            ha.ToolParameter(name="input", type="string", description="输入", required=True),
        ]
        def execute(self, input: str = "") -> str:
            return f"[{name}] {input}"

    tool = EchoTool()
    tool.name = name
    return tool


# ═══════════════════════════════════════════════════════════════════════

def main():
    print("=" * 60)
    print("HelloAgents 框架 — 组件自测")
    print("=" * 60)

    # Core Layer
    test_message()
    test_message_to_dict_full()
    test_message_role_validation()
    test_message_role_enum()
    test_message_metadata()
    test_tool_registry()
    test_agent_memory()
    test_create_agent()

    # Provider Layer
    print("\n--- Provider Layer 自测 ---")
    test_provider_type_enum()
    test_provider_config()
    test_provider_factory_create()
    test_provider_class_map()
    test_auto_detector_explicit()
    test_auto_detector_env()
    test_llmhub()
    test_invalid_provider_type()
    test_class_hierarchy()
    test_anthropic_message_convert()
    test_anthropic_sdk_missing()
    test_requests_missing()
    test_provider_factory_auto_detect()

    # Streaming Layer
    print("\n--- Streaming Layer 自测 ---")
    test_event_classes()
    test_llm_call_stream_yields_tokens()
    test_llm_call_stream_fallback()
    test_react_stream_finish()
    test_react_stream_tool_call()
    test_plan_solve_stream()
    test_reflection_stream()
    test_orchestrator_stream()
    test_backward_compat_run_returns_str()

    # SimpleAgent
    print("\n--- SimpleAgent 自测 ---")
    test_simple_agent_no_tools()
    test_simple_agent_with_tools()
    test_simple_agent_chat()
    test_simple_agent_chat_stream()
    test_simple_agent_use_tool()
    test_simple_agent_custom_prompt()
    test_simple_agent_max_turns()
    test_simple_agent_build_prompt_no_tools()
    test_simple_agent_run_stream()
    test_simple_agent_run_stream_tool_call()
    test_create_agent_simple()

    # FunctionCallAgent
    print("\n--- FunctionCallAgent 自测 ---")
    test_function_call_agent_build_schemas()
    test_function_call_agent_extract_content()
    test_function_call_agent_parse_arguments()
    test_function_call_agent_convert_types()
    test_function_call_agent_no_tools()
    test_function_call_agent_with_tools()
    test_function_call_agent_max_turns()
    test_function_call_agent_run_stream()
    test_function_call_agent_run_stream_tool_call()
    test_create_agent_function_call()
    test_function_call_agent_custom_prompt()

    # RFC-015 ToolParameter & to_openai_tool
    print("\n--- RFC-015 ToolParameter & to_openai_tool 自测 ---")
    test_tool_parameter_basic()
    test_tool_parameter_defaults()
    test_base_tool_to_openai_with_params()
    test_base_tool_to_openai_without_params()
    test_function_tool_with_parameters()
    test_function_call_agent_uses_to_openai_tool()

    # RFC-018 Parallel Tool Execution
    print("\n--- RFC-018 并行工具执行自测 ---")
    test_parallel_tool_execution()
    test_parallel_tool_execution_stream()
    test_parallel_tool_single_tool_fallback()
    test_parallel_tools_default_false()

    print("\n" + "=" * 60)
    print("所有组件自测通过 ✅")
    print("=" * 60)


if __name__ == "__main__":
    main()
