"""
test_calculator_tool.py — 数学计算工具自测
===========================================

验证 CalculatorTool 的功能完整性。覆盖直接执行、工具注册、FunctionCallAgent 集成。

运行方式:
    cd hello-agents && PYTHONPATH=. python3 tests/test_calculator.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hello_agents.core import ToolRegistry, ToolParameter
from hello_agents.tools.calculator import CalculatorTool


def test_calculator_basic_arithmetic():
    """基本四则运算。"""
    tool = CalculatorTool()

    assert tool.execute(expression="2 + 3") == "5"
    assert tool.execute(expression="10 - 7") == "3"
    assert tool.execute(expression="4 * 5") == "20"
    assert tool.execute(expression="15 / 4") == "3.75"
    assert tool.execute(expression="2 ** 10") == "1024"
    assert tool.execute(expression="17 // 3") == "5"
    assert tool.execute(expression="17 % 3") == "2"
    print("✅ 基本四则运算正常")


def test_calculator_math_functions():
    """数学函数。"""
    tool = CalculatorTool()

    assert tool.execute(expression="sqrt(256)") == "16"
    assert tool.execute(expression="pow(2, 10)") == "1024"
    assert tool.execute(expression="abs(-42)") == "42"
    assert tool.execute(expression="round(3.14159, 2)") == "3.14"
    assert tool.execute(expression="min(3, 1, 4, 1, 5)") == "1"
    assert tool.execute(expression="max(3, 1, 4, 1, 5)") == "5"
    assert tool.execute(expression="sum([1, 2, 3, 4, 5])") == "15"
    print("✅ 数学函数正常")


def test_calculator_trig_functions():
    """三角函数。"""
    tool = CalculatorTool()
    import math

    assert math.isclose(float(tool.execute(expression="sin(pi/2)")), 1.0)
    assert math.isclose(float(tool.execute(expression="cos(pi)")), -1.0)
    assert math.isclose(float(tool.execute(expression="tan(0)")), 0.0, abs_tol=1e-9)
    print("✅ 三角函数正常")


def test_calculator_log_exp():
    """对数和指数函数。"""
    tool = CalculatorTool()
    import math

    assert math.isclose(float(tool.execute(expression="log(e)")), 1.0)
    assert math.isclose(float(tool.execute(expression="log2(8)")), 3.0)
    assert math.isclose(float(tool.execute(expression="log10(1000)")), 3.0)
    assert math.isclose(float(tool.execute(expression="exp(0)")), 1.0)
    print("✅ 对数和指数函数正常")


def test_calculator_constants():
    """数学常数。"""
    tool = CalculatorTool()
    import math

    assert math.isclose(float(tool.execute(expression="pi")), math.pi)
    assert math.isclose(float(tool.execute(expression="e")), math.e)
    assert math.isclose(float(tool.execute(expression="tau")), math.tau)
    print("✅ 数学常数正常")


def test_calculator_complex_expression():
    """复杂表达式。"""
    tool = CalculatorTool()
    import math

    assert math.isclose(float(tool.execute(expression="sqrt(16) + 3 * 4 - 10 / 2")), 11.0)
    assert math.isclose(float(tool.execute(expression="(2 + 3) * (4 + 5)")), 45.0)
    assert math.isclose(float(tool.execute(expression="sqrt(pow(3, 2) + pow(4, 2))")), 5.0)
    print("✅ 复杂表达式正常")


def test_calculator_safe_eval():
    """安全评估：阻止任意代码执行。"""
    tool = CalculatorTool()

    # 无 __builtins__，open/exec/import 不可用
    result = tool.execute(expression="1 + 1")
    assert result == "2"

    # 非法表达式应返回错误（不抛异常）
    err = tool.execute(expression="__import__('os').system('ls')")
    assert err.startswith("错误:")

    err = tool.execute(expression="open('/etc/passwd')")
    assert err.startswith("错误:")
    print("✅ 安全评估 — 阻止任意代码执行")


def test_calculator_error_cases():
    """错误处理。"""
    tool = CalculatorTool()

    # 空表达式
    err = tool.execute(expression="")
    assert "不能为空" in err

    # 除以零
    err = tool.execute(expression="1 / 0")
    assert "除以零" in err

    # 语法错误
    err = tool.execute(expression="2 + * 3")
    assert "语法无效" in err

    # 未定义变量
    err = tool.execute(expression="x + 1")
    assert err.startswith("错误:")

    print("✅ 错误处理正常")


def test_calculator_tool_parameters():
    """CalculatorTool 的 ToolParameter 定义。"""
    tool = CalculatorTool()

    assert len(tool.parameters) == 1
    param = tool.parameters[0]
    assert param.name == "expression"
    assert param.type == "string"
    assert param.required is True
    print("✅ ToolParameter 定义正确")


def test_calculator_to_openai_tool():
    """to_openai_tool() 生成正确的 OpenAI schema。"""
    tool = CalculatorTool()
    schema = tool.to_openai_tool()

    assert schema["type"] == "function"
    fn = schema["function"]
    assert fn["name"] == "calculator"
    assert "expression" in fn["parameters"]["properties"]
    assert fn["parameters"]["required"] == ["expression"]
    print("✅ to_openai_tool() 正常")


def test_calculator_tool_registry():
    """注册到 ToolRegistry 并执行。"""
    registry = ToolRegistry()
    registry.register(CalculatorTool())

    result = registry.execute("calculator", expression="100 / 4")
    assert result == "25"

    # 工具列表正确
    desc = registry.list_descriptions()
    assert "calculator" in desc
    print("✅ ToolRegistry 注册与执行正常")


# ── FunctionCallAgent 集成测试 ──────────────────────────────────────────

def _make_mock_llm(messages_sequence=None):
    """创建 Mock LLM，模拟 OpenAI client 响应（按序返回消息）。"""
    from unittest.mock import MagicMock

    if messages_sequence is None:
        messages_sequence = [MagicMock(content="42")]

    iterator = iter(messages_sequence)

    class _MockClient:
        class chat:
            class completions:
                @staticmethod
                def create(model, messages, tools, temperature):
                    class _Choice:
                        pass
                    choice = _Choice()
                    choice.message = next(iterator)
                    resp = MagicMock()
                    resp.choices = [choice]
                    return resp

    mock = MagicMock()
    mock.client = _MockClient()
    mock.model = "gpt-4o"
    return mock


def test_calculator_with_function_call_agent():
    """CalculatorTool 通过 FunctionCallAgent 使用 tool_calls 调用。"""
    from unittest.mock import MagicMock
    from hello_agents_impl.function_call_agent import FunctionCallAgent

    tool = CalculatorTool()

    # 模拟 LLM 响应：第一次 tool_calls，第二次 final answer
    tool_call_msg = MagicMock()
    tool_call_msg.content = None
    tc = MagicMock()
    tc.id = "call_001"
    tc.function.name = "calculator"
    tc.function.arguments = '{"expression": "sqrt(144) + 8"}'
    tool_call_msg.tool_calls = [tc]

    final_msg = MagicMock()
    final_msg.content = "计算结果是 20"
    final_msg.tool_calls = None

    llm = _make_mock_llm(messages_sequence=[tool_call_msg, final_msg])

    agent = FunctionCallAgent(llm=llm, max_turns=5)
    agent.tools.register(tool)

    result = agent.run("sqrt(144) 加 8 等于多少？")
    assert "20" in result
    print("✅ FunctionCallAgent 集成 — 数学计算正常")


def test_calculator_multiple_tool_calls():
    """多步计算场景：多次工具调用。"""
    from unittest.mock import MagicMock
    from hello_agents_impl.function_call_agent import FunctionCallAgent

    tool = CalculatorTool()

    # 第一次调用
    call1 = MagicMock()
    call1.content = None
    tc1 = MagicMock()
    tc1.id = "call_001"
    tc1.function.name = "calculator"
    tc1.function.arguments = '{"expression": "3 * 4"}'
    call1.tool_calls = [tc1]

    # 第二次调用
    call2 = MagicMock()
    call2.content = None
    tc2 = MagicMock()
    tc2.id = "call_002"
    tc2.function.name = "calculator"
    tc2.function.arguments = '{"expression": "12 + 8"}'
    call2.tool_calls = [tc2]

    # 最终答案
    final = MagicMock()
    final.content = "最终答案是 20"
    final.tool_calls = None

    llm = _make_mock_llm(messages_sequence=[call1, call2, final])
    agent = FunctionCallAgent(llm=llm, max_turns=5)
    agent.tools.register(tool)

    result = agent.run("计算 3*4 然后加 8")
    assert "20" in result
    print("✅ 多步计算正常")


def main():
    print("=" * 60)
    print("CalculatorTool — 自定义工具自测")
    print("=" * 60)

    # 核心功能
    test_calculator_basic_arithmetic()
    test_calculator_math_functions()
    test_calculator_trig_functions()
    test_calculator_log_exp()
    test_calculator_constants()
    test_calculator_complex_expression()

    # 安全与错误处理
    test_calculator_safe_eval()
    test_calculator_error_cases()

    # ToolParameter & to_openai_tool
    test_calculator_tool_parameters()
    test_calculator_to_openai_tool()

    # ToolRegistry 集成
    test_calculator_tool_registry()

    # FunctionCallAgent 集成
    print("\n--- FunctionCallAgent 集成 ---")
    test_calculator_with_function_call_agent()
    test_calculator_multiple_tool_calls()

    print("\n" + "=" * 60)
    print("CalculatorTool 所有测试通过 ✅")
    print("=" * 60)


if __name__ == "__main__":
    main()
