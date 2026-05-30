"""
test_tool_chain.py — 工具调用链及异步工具执行自测
=================================================

验证 ToolChainStep, ToolChain, ToolChainManager 以及
BaseTool.async_execute(), ToolRegistry.async_execute_all() 的正确性。

运行方式:
    cd hello-agents && PYTHONPATH=. python3 tests/test_tool_chain.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asyncio
import time

from hello_agents.core import (
    BaseTool,
    FunctionTool,
    ToolRegistry,
    ToolParameter,
    AgentConfig,
)
from hello_agents.tool_chain import (
    ToolChain,
    ToolChainManager,
    ToolChainStep,
    ToolChainExecuteError,
)


# ── 辅助工具 ─────────────────────────────────────────────────────────────────


def _make_echo_tool(name: str = "echo"):
    class EchoTool(BaseTool):
        parameters = [
            ToolParameter(name="input", type="string", description="要回显的文本", required=True),
        ]

        def execute(self, input: str = "") -> str:
            return f"[{name}] {input}"

    tool = EchoTool()
    tool.name = name
    return tool


def _make_calc_tool():
    class CalcTool(BaseTool):
        parameters = [
            ToolParameter(name="expression", type="string", description="数学表达式", required=True),
        ]

        def execute(self, expression: str = "") -> str:
            try:
                code = compile(expression, "<calc>", "eval")
                result = eval(code, {"__builtins__": {}}, {})
                return str(result)
            except Exception as e:
                return f"计算错误: {e}"

    tool = CalcTool()
    tool.name = "calculator"
    return tool


def _make_delay_tool(name: str = "delay", delay: float = 0.1):
    class DelayTool(BaseTool):
        parameters = [
            ToolParameter(name="input", type="string", description="输入文本", required=True),
        ]

        def execute(self, input: str = "") -> str:
            time.sleep(delay)
            return f"[{name}] {input}"

    tool = DelayTool()
    tool.name = name
    return tool


def _make_registry_with_echo() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(_make_echo_tool("echo"))
    registry.register(_make_echo_tool("echo2"))
    registry.register(_make_echo_tool("echo3"))
    return registry


# ── ToolChainStep 测试 ──────────────────────────────────────────────────────


def test_tool_chain_step_creation():
    """基本创建。"""
    step = ToolChainStep(tool_name="search")
    assert step.tool_name == "search"
    assert step.param_mapping == {}
    print("✅ ToolChainStep 创建正常")


def test_tool_chain_step_with_param_mapping():
    """带 param_mapping 的创建。"""
    step = ToolChainStep(
        tool_name="calculator",
        param_mapping={"expression": "$prev"},
    )
    assert step.param_mapping["expression"] == "$prev"
    print("✅ ToolChainStep param_mapping 正常")


# ── ToolChain 执行测试 ─────────────────────────────────────────────────────


def test_tool_chain_single_step():
    """单步调用链。"""
    registry = _make_registry_with_echo()
    chain = ToolChain("hello", [ToolChainStep("echo")], registry)
    result = chain.execute(input="你好")
    assert "[echo] 你好" in result
    print("✅ 单步调用链正常")


def test_tool_chain_two_steps_default_passthrough():
    """两步调用链，无 param_mapping，默认传递前一步输出到第二步的第一个参数。"""
    registry = ToolRegistry()
    registry.register(_make_echo_tool("step1"))
    registry.register(_make_echo_tool("step2"))

    chain = ToolChain("passthrough", [
        ToolChainStep("step1"),
        ToolChainStep("step2"),
    ], registry)

    result = chain.execute(input="hello")
    # step1 输出 "[step1] hello"
    # step2 默认接收 step1 的输出作为 input 参数 → "[step2] [step1] hello"
    assert "step1" in result
    assert "step2" in result
    print("✅ 两步调用链 — 默认传递正常")


def test_tool_chain_two_steps_explicit_mapping():
    """两步调用链，显式 param_mapping 将前一步输出映射到特定参数。"""
    registry = ToolRegistry()
    registry.register(_make_echo_tool("step1"))

    class CustomTool(BaseTool):
        parameters = [
            ToolParameter(name="text", type="string", description="输入文本"),
        ]
        def execute(self, text: str = "") -> str:
            return f"[custom] 收到: {text}"

    custom = CustomTool()
    custom.name = "custom"
    registry.register(custom)

    chain = ToolChain("explicit", [
        ToolChainStep("step1"),
        ToolChainStep("custom", param_mapping={"text": "$prev"}),
    ], registry)

    result = chain.execute(input="hello")
    # step1 → "[step1] hello"
    # custom 收到 text="[step1] hello" → "[custom] 收到: [step1] hello"
    assert "[step1]" in result
    assert "[custom]" in result
    assert "收到" in result
    print("✅ 两步调用链 — 显式映射正常")


def test_tool_chain_ref_by_step_index():
    """通过 $0, $1 引用特定步骤的输出。"""
    registry = ToolRegistry()
    registry.register(_make_echo_tool("step0"))
    registry.register(_make_echo_tool("step1"))
    registry.register(_make_echo_tool("step2"))

    # step2 同时引用 step0 和 step1 的输出
    chain = ToolChain("ref_index", [
        ToolChainStep("step0"),
        ToolChainStep("step1"),
        ToolChainStep("step2", param_mapping={"input": "$0"}),
    ], registry)

    result = chain.execute(input="test")
    # step0 → "[step0] test"
    # step1 → "[step1] [step0] test"
    # step2 → "$0" 引用 step0 输出 → "[step2] [step0] test"
    assert "[step2] [step0]" in result
    print("✅ 步骤索引引用正常")


def test_tool_chain_three_steps_full_pipeline():
    """三步完整调用链，混合 $0/$1 索引引用。"""
    registry = ToolRegistry()
    registry.register(_make_echo_tool("first"))
    registry.register(_make_echo_tool("mid"))
    registry.register(_make_echo_tool("last"))

    chain = ToolChain("pipeline", [
        ToolChainStep("first"),
        ToolChainStep("mid"),
        ToolChainStep("last", param_mapping={"input": "$0"}),
    ], registry)

    result = chain.execute(input="start")
    # first → "[first] start" (index 0)
    # mid → "[mid] [first] start" (index 1)
    # last 收到 "$0" → "[last] [first] start"
    assert "[last]" in result
    assert "[first]" in result
    print("✅ 三步调用链正常")


def test_tool_chain_literal_param():
    """param_mapping 中使用普通字符串作为字面值。"""
    registry = ToolRegistry()
    registry.register(_make_echo_tool("echo"))

    chain = ToolChain("literal", [
        ToolChainStep("echo", param_mapping={"input": "固定文本"}),
    ], registry)

    result = chain.execute()
    assert "[echo] 固定文本" == result
    print("✅ 字面值参数正常")


# ── ToolChain 错误测试 ──────────────────────────────────────────────────────


def test_tool_chain_empty_steps_raises():
    """空步骤列表抛出 ValueError。"""
    registry = ToolRegistry()
    try:
        ToolChain("empty", [], registry)
        assert False, "应该抛出 ValueError"
    except ValueError as e:
        assert "步骤" in str(e)
    print("✅ 空步骤列表抛出 ValueError")


def test_tool_chain_empty_name_raises():
    """空名称抛出 ValueError。"""
    registry = ToolRegistry()
    try:
        ToolChain("", [ToolChainStep("echo")], registry)
        assert False, "应该抛出 ValueError"
    except ValueError as e:
        assert "名称" in str(e)
    print("✅ 空名称抛出 ValueError")


def test_tool_chain_nonexistent_tool():
    """调用不存在的工具抛出 ToolChainExecuteError。"""
    registry = ToolRegistry()
    try:
        chain = ToolChain("bad", [ToolChainStep("nonexistent")], registry)
        chain.execute(input="test")
        assert False, "应该抛出 ToolChainExecuteError"
    except ToolChainExecuteError as e:
        assert "nonexistent" in str(e)
    print("✅ 不存在的工具抛出 ToolChainExecuteError")


def test_tool_chain_invalid_step_ref():
    """引用不存在的步骤抛出 ToolChainExecuteError。"""
    registry = _make_registry_with_echo()
    chain = ToolChain("bad_ref", [
        ToolChainStep("echo", param_mapping={"input": "$999"}),
    ], registry)
    try:
        chain.execute(input="test")
        assert False, "应该抛出 ToolChainExecuteError"
    except ToolChainExecuteError as e:
        assert "不存在" in str(e)
    print("✅ 无效步骤引用抛出 ToolChainExecuteError")


# ── ToolChainManager 测试 ───────────────────────────────────────────────────


def test_manager_register_and_get():
    """注册并获取调用链。"""
    registry = _make_registry_with_echo()
    manager = ToolChainManager(registry)
    chain = ToolChain("test_chain", [ToolChainStep("echo")], registry)
    manager.register(chain)

    retrieved = manager.get("test_chain")
    assert retrieved.name == "test_chain"
    print("✅ 注册与获取正常")


def test_manager_duplicate_name_raises():
    """重复注册抛出 ValueError。"""
    registry = _make_registry_with_echo()
    manager = ToolChainManager(registry)
    chain = ToolChain("dup", [ToolChainStep("echo")], registry)
    manager.register(chain)
    try:
        manager.register(chain)
        assert False, "应该抛出 ValueError"
    except ValueError as e:
        assert "已存在" in str(e)
    print("✅ 重复注册抛出 ValueError")


def test_manager_get_missing_raises():
    """获取不存在的调用链抛出 KeyError。"""
    registry = ToolRegistry()
    manager = ToolChainManager(registry)
    try:
        manager.get("missing")
        assert False, "应该抛出 KeyError"
    except KeyError:
        pass
    print("✅ 获取不存在的调用链抛出 KeyError")


def test_manager_execute_by_name():
    """按名称执行调用链。"""
    registry = _make_registry_with_echo()
    manager = ToolChainManager(registry)
    chain = ToolChain("echo_chain", [ToolChainStep("echo")], registry)
    manager.register(chain)

    result = manager.execute("echo_chain", input="管理器测试")
    assert "[echo] 管理器测试" in result
    print("✅ 按名称执行正常")


def test_manager_list_names_and_remove():
    """列出名称和移除调用链。"""
    registry = _make_registry_with_echo()
    manager = ToolChainManager(registry)
    chain1 = ToolChain("c1", [ToolChainStep("echo")], registry)
    chain2 = ToolChain("c2", [ToolChainStep("echo2")], registry)
    manager.register(chain1)
    manager.register(chain2)

    names = manager.list_names()
    assert "c1" in names
    assert "c2" in names
    assert len(names) == 2

    manager.remove("c1")
    assert "c1" not in manager.list_names()
    assert "c2" in manager.list_names()
    print("✅ 列出名称与移除正常")


def test_manager_all_property():
    """all 属性返回所有调用链字典。"""
    registry = _make_registry_with_echo()
    manager = ToolChainManager(registry)
    chain = ToolChain("only", [ToolChainStep("echo")], registry)
    manager.register(chain)

    all_chains = manager.all
    assert isinstance(all_chains, dict)
    assert "only" in all_chains
    assert all_chains["only"] is chain
    print("✅ all 属性正常")


# ── 异步工具执行测试 ────────────────────────────────────────────────────────


def test_base_tool_async_execute():
    """BaseTool.async_execute() 返回与 execute() 相同的结果。"""
    tool = _make_echo_tool("echo")

    sync_result = tool.execute(input="测试")
    async_result = asyncio.run(tool.async_execute(input="测试"))

    assert sync_result == async_result
    print("✅ BaseTool.async_execute() 正常")


def test_tool_registry_async_execute():
    """ToolRegistry.async_execute() 正常。"""
    registry = _make_registry_with_echo()

    async def _run():
        return await registry.async_execute("echo", input="异步测试")

    result = asyncio.run(_run())
    assert "[echo] 异步测试" == result
    print("✅ ToolRegistry.async_execute() 正常")


def test_tool_registry_async_execute_all():
    """ToolRegistry.async_execute_all() 并行执行多个工具。"""
    registry = ToolRegistry()
    registry.register(_make_echo_tool("a"))
    registry.register(_make_echo_tool("b"))
    registry.register(_make_echo_tool("c"))

    calls = [
        ("a", {"input": "1"}),
        ("b", {"input": "2"}),
        ("c", {"input": "3"}),
    ]

    async def _run():
        return await registry.async_execute_all(calls)

    results = asyncio.run(_run())
    assert len(results) == 3
    assert results[0][0] == "a"
    assert results[1][0] == "b"
    assert results[2][0] == "c"
    assert "[a] 1" == results[0][1]
    assert "[b] 2" == results[1][1]
    assert "[c] 3" == results[2][1]
    print("✅ async_execute_all 正常")


def test_async_execute_all_order_preserved():
    """并行执行结果保持输入顺序。"""
    registry = ToolRegistry()
    # 使用不同延迟的工具来确保并行执行
    registry.register(_make_delay_tool("slow", delay=0.1))
    registry.register(_make_delay_tool("fast", delay=0.02))
    registry.register(_make_delay_tool("mid", delay=0.05))

    calls = [
        ("slow", {"input": "s"}),
        ("fast", {"input": "f"}),
        ("mid", {"input": "m"}),
    ]

    async def _run():
        return await registry.async_execute_all(calls)

    start = time.time()
    results = asyncio.run(_run())
    elapsed = time.time() - start

    # 并行执行总时间应接近最慢的那个 (~0.1s)，而非三者之和 (~0.17s)
    assert elapsed < 0.15, f"并行执行太慢: {elapsed:.2f}s（应为 ~0.1s）"

    # 结果顺序应与输入一致
    assert results[0][0] == "slow"
    assert results[1][0] == "fast"
    assert results[2][0] == "mid"
    assert "[slow] s" in results[0][1]
    assert "[fast] f" in results[1][1]
    assert "[mid] m" in results[2][1]
    print("✅ 并行执行顺序保持正常")


def test_async_execute_all_error_handling():
    """并行执行中单个工具失败不影响其他工具。"""
    registry = ToolRegistry()
    registry.register(_make_echo_tool("good"))

    class BrokenTool(BaseTool):
        parameters = [
            ToolParameter(name="input", type="string", description="", required=True),
        ]

        def execute(self, input: str = "") -> str:
            raise RuntimeError("工具内部错误")

    broken = BrokenTool()
    broken.name = "broken"
    registry.register(broken)

    calls = [
        ("good", {"input": "ok"}),
        ("broken", {"input": "x"}),
    ]

    async def _run():
        return await registry.async_execute_all(calls)

    results = asyncio.run(_run())
    assert len(results) == 2
    assert results[0][0] == "good"
    assert "[good] ok" == results[0][1]
    assert results[1][0] == "broken"
    assert isinstance(results[1][1], Exception)
    print("✅ 并行执行错误处理正常")


# ── ToolChain 异步执行测试 ──────────────────────────────────────────────────


def test_tool_chain_async_execute():
    """ToolChain.async_execute() 返回与 execute() 相同的结果。"""
    registry = _make_registry_with_echo()
    chain = ToolChain("async_test", [ToolChainStep("echo")], registry)

    sync_result = chain.execute(input="同步")
    async_result = asyncio.run(chain.async_execute(input="同步"))

    assert sync_result == async_result
    print("✅ ToolChain.async_execute() 正常")


def test_manager_async_execute():
    """ToolChainManager.async_execute() 正常。"""
    registry = _make_registry_with_echo()
    manager = ToolChainManager(registry)
    chain = ToolChain("mgr_async", [ToolChainStep("echo")], registry)
    manager.register(chain)

    async def _run():
        return await manager.async_execute("mgr_async", input="管理器异步")

    result = asyncio.run(_run())
    assert "[echo] 管理器异步" == result
    print("✅ ToolChainManager.async_execute() 正常")


# ── AgentConfig.parallel_tools 测试 ─────────────────────────────────────────


def test_agent_config_parallel_tools_default():
    """AgentConfig 默认 parallel_tools=False。"""
    config = AgentConfig()
    assert config.parallel_tools is False
    print("✅ AgentConfig.parallel_tools 默认 False")


def test_agent_config_parallel_tools_custom():
    """AgentConfig 可设置 parallel_tools=True。"""
    config = AgentConfig(parallel_tools=True)
    assert config.parallel_tools is True
    print("✅ AgentConfig.parallel_tools 可设置为 True")


def main():
    print("=" * 60)
    print("ToolChain + Async Tool — 自测")
    print("=" * 60)

    # ToolChainStep
    print("\n--- ToolChainStep ---")
    test_tool_chain_step_creation()
    test_tool_chain_step_with_param_mapping()

    # ToolChain 执行
    print("\n--- ToolChain 执行 ---")
    test_tool_chain_single_step()
    test_tool_chain_two_steps_default_passthrough()
    test_tool_chain_two_steps_explicit_mapping()
    test_tool_chain_ref_by_step_index()
    test_tool_chain_three_steps_full_pipeline()
    test_tool_chain_literal_param()

    # ToolChain 错误
    print("\n--- ToolChain 错误 ---")
    test_tool_chain_empty_steps_raises()
    test_tool_chain_empty_name_raises()
    test_tool_chain_nonexistent_tool()
    test_tool_chain_invalid_step_ref()

    # ToolChainManager
    print("\n--- ToolChainManager ---")
    test_manager_register_and_get()
    test_manager_duplicate_name_raises()
    test_manager_get_missing_raises()
    test_manager_execute_by_name()
    test_manager_list_names_and_remove()
    test_manager_all_property()

    # 异步工具执行
    print("\n--- 异步工具执行 ---")
    test_base_tool_async_execute()
    test_tool_registry_async_execute()
    test_tool_registry_async_execute_all()
    test_async_execute_all_order_preserved()
    test_async_execute_all_error_handling()

    # ToolChain 异步执行
    print("\n--- ToolChain 异步执行 ---")
    test_tool_chain_async_execute()
    test_manager_async_execute()

    # AgentConfig
    print("\n--- AgentConfig ---")
    test_agent_config_parallel_tools_default()
    test_agent_config_parallel_tools_custom()

    print("\n" + "=" * 60)
    print("ToolChain + Async Tool 所有测试通过 ✅")
    print("=" * 60)


if __name__ == "__main__":
    main()
