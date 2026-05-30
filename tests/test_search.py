"""
test_search_tool.py — 多源搜索工具自测
======================================

验证 MultiSourceSearchTool 的功能完整性。覆盖工具定义、格式验证、
降级机制、ToolRegistry 注册、FunctionCallAgent 集成。

运行方式:
    cd hello-agents && PYTHONPATH=. python3 tests/test_search.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import json
from unittest.mock import MagicMock, patch

from hello_agents.core import ToolRegistry
from hello_agents.tools.search import MultiSourceSearchTool


# ── 工具定义测试 ────────────────────────────────────────────────────────────


def test_tool_name_and_description():
    """验证工具 name 和 description 定义正确。"""
    tool = MultiSourceSearchTool()
    assert tool.name == "multi_source_search"
    assert "Tavily" in tool.description
    assert "SerpAPI" in tool.description
    print("✅ 工具名称与描述正确")


def test_tool_parameters():
    """验证 ToolParameter 定义。"""
    tool = MultiSourceSearchTool()
    assert len(tool.parameters) == 2

    query_param = tool.parameters[0]
    assert query_param.name == "query"
    assert query_param.type == "string"
    assert query_param.required is True

    max_results_param = tool.parameters[1]
    assert max_results_param.name == "max_results"
    assert max_results_param.type == "integer"
    assert max_results_param.required is False
    assert max_results_param.default == 5
    print("✅ ToolParameter 定义正确")


def test_to_openai_tool():
    """验证 to_openai_tool() 生成正确的 OpenAI schema。"""
    tool = MultiSourceSearchTool()
    schema = tool.to_openai_tool()

    assert schema["type"] == "function"
    fn = schema["function"]
    assert fn["name"] == "multi_source_search"
    assert "query" in fn["parameters"]["properties"]
    assert "max_results" in fn["parameters"]["properties"]
    assert fn["parameters"]["required"] == ["query"]
    print("✅ to_openai_tool() 正常")


# ── 空查询测试 ──────────────────────────────────────────────────────────────


def test_empty_query():
    """空查询返回明确提示。"""
    tool = MultiSourceSearchTool()
    result = tool.execute(query="")
    assert "空查询" in result
    assert "搜索时间" in result
    print("✅ 空查询处理正常")


# ── 统一输出格式测试 ─────────────────────────────────────────────────────────


def test_tavily_output_format():
    """验证 Tavily 搜索结果的统一输出格式包含关键字段。"""
    tool = MultiSourceSearchTool()

    mock_formatted = (
        "搜索查询: 测试\n"
        "搜索时间: 2026-05-24T00:00:00Z\n"
        "数据来源: Tavily\n"
        "结果数量: 1\n"
        "\n"
        "[1] 测试标题\n"
        "    链接: https://example.com\n"
        "    摘要: 测试内容"
    )
    with patch("hello_agents.tools.search._tavily_search", return_value=mock_formatted):
        result = tool.execute(query="测试")
    assert "搜索查询:" in result
    assert "搜索时间:" in result
    assert "数据来源: Tavily" in result
    assert "测试标题" in result
    print("✅ Tavily 输出格式正常")


# ── max_results 边界测试 ────────────────────────────────────────────────────


def test_max_results_clamping():
    """max_results 在 1-10 范围内被夹紧。"""
    tool = MultiSourceSearchTool()

    # 用 Tavily mock 返回空结果来触发 SerpAPI mock，以此验证 max_results 被正确传递
    with patch("hello_agents.tools.search._tavily_search", side_effect=ValueError("no key")) as tm, \
         patch("hello_agents.tools.search._serpapi_search", return_value="mock serpapi ok") as sm:
        result = tool.execute(query="test", max_results=0)
        # max_results=0 应被 clamp 到 1
        sm.assert_called_once_with("test", 1)

        result2 = tool.execute(query="test", max_results=99)
        # max_results=99 应被 clamp 到 10
        sm.assert_called_with("test", 10)
    print("✅ max_results 边界处理正常")


# ── 降级机制测试 ─────────────────────────────────────────────────────────────


def test_degradation_tavily_to_serpapi():
    """Tavily 不可用时自动降级到 SerpAPI。"""
    tool = MultiSourceSearchTool()

    with patch("hello_agents.tools.search._tavily_search", side_effect=ValueError("TAVILY_API_KEY 未配置")), \
         patch("hello_agents.tools.search._serpapi_search", return_value="SerpAPI 搜索结果") as sm:
        result = tool.execute(query="测试搜索")
        sm.assert_called_once()
        assert "SerpAPI 搜索结果" in result
        assert "Tavily" not in result or "TAVILY" not in result
    print("✅ Tavily → SerpAPI 降级正常")


def test_degradation_all_fail():
    """所有搜索源均不可用时返回配置提示。"""
    tool = MultiSourceSearchTool()

    with patch("hello_agents.tools.search._tavily_search", side_effect=ValueError("TAVILY_API_KEY 未配置")), \
         patch("hello_agents.tools.search._serpapi_search", side_effect=ValueError("SERPAPI_API_KEY 未配置")):
        result = tool.execute(query="测试搜索")
        assert "所有搜索源均不可用" in result
        assert "TAVILY_API_KEY" in result
        assert "SERPAPI_API_KEY" in result
    print("✅ 全部降级失败处理正常")


# ── ToolRegistry 集成测试 ───────────────────────────────────────────────────


def test_tool_registry_integration():
    """ToolRegistry 注册与执行正常。"""
    registry = ToolRegistry()

    with patch("hello_agents.tools.search._tavily_search", return_value="registry 搜索结果"):
        registry.register(MultiSourceSearchTool())
        result = registry.execute("multi_source_search", query="集成测试")
        assert "搜索结果" in result

    desc = registry.list_descriptions()
    assert "multi_source_search" in desc
    print("✅ ToolRegistry 集成正常")


# ── FunctionCallAgent 集成测试 ──────────────────────────────────────────────


def _make_mock_llm(messages_sequence=None):
    """创建 Mock LLM, 模拟 OpenAI client 响应。"""
    if messages_sequence is None:
        messages_sequence = [MagicMock(content="无工具调用")]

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


def test_function_call_agent_integration():
    """MultiSourceSearchTool 通过 FunctionCallAgent 以 tool_calls 调用。"""
    from hello_agents_impl.function_call_agent import FunctionCallAgent

    tool = MultiSourceSearchTool()

    # 模拟 LLM 响应：第一次 tool_calls 搜索，第二次 final answer
    tool_call_msg = MagicMock()
    tool_call_msg.content = None
    tc = MagicMock()
    tc.id = "call_search_001"
    tc.function.name = "multi_source_search"
    tc.function.arguments = '{"query": "Python 3.13 新特性", "max_results": 3}'
    tool_call_msg.tool_calls = [tc]

    final_msg = MagicMock()
    final_msg.content = "Python 3.13 引入了多项新特性..."
    final_msg.tool_calls = None

    llm = _make_mock_llm(messages_sequence=[tool_call_msg, final_msg])

    with patch("hello_agents.tools.search._tavily_search",
               return_value="搜索查询: Python 3.13 新特性\n搜索时间: 2026-05-24T00:00:00Z\n数据来源: Tavily\n\n[1] Python 3.13 发布\n链接: https://example.com\n摘要: 新特性介绍"):
        agent = FunctionCallAgent(llm=llm, max_turns=5)
        agent.tools.register(tool)
        result = agent.run("Python 3.13 有什么新特性？")
        assert "Python 3.13" in result
    print("✅ FunctionCallAgent 集成正常")


def test_function_call_agent_multiple_searches():
    """多次搜索场景：连续使用搜索工具。"""
    from hello_agents_impl.function_call_agent import FunctionCallAgent

    tool = MultiSourceSearchTool()

    call1 = MagicMock()
    call1.content = None
    tc1 = MagicMock()
    tc1.id = "call_001"
    tc1.function.name = "multi_source_search"
    tc1.function.arguments = '{"query": "2026世界杯"}'
    call1.tool_calls = [tc1]

    call2 = MagicMock()
    call2.content = None
    tc2 = MagicMock()
    tc2.id = "call_002"
    tc2.function.name = "multi_source_search"
    tc2.function.arguments = '{"query": "2026世界杯 中国队"}'
    call2.tool_calls = [tc2]

    final = MagicMock()
    final.content = "根据搜索到的信息，2026世界杯..."
    final.tool_calls = None

    llm = _make_mock_llm(messages_sequence=[call1, call2, final])
    agent = FunctionCallAgent(llm=llm, max_turns=5)
    agent.tools.register(tool)

    with patch("hello_agents.tools.search._tavily_search",
               return_value="搜索查询: test\n搜索时间: 2026-05-24T00:00:00Z\n数据来源: Tavily\n\n[1] 结果\n链接: https://example.com\n摘要: test"):
        result = agent.run("2026世界杯中国队情况？")
        assert "2026世界杯" in result
    print("✅ 多步搜索正常")


def main():
    print("=" * 60)
    print("MultiSourceSearchTool — 多源搜索工具自测")
    print("=" * 60)

    # 工具定义
    test_tool_name_and_description()
    test_tool_parameters()
    test_to_openai_tool()

    # 边界情况
    test_empty_query()
    test_tavily_output_format()
    test_max_results_clamping()

    # 降级机制
    test_degradation_tavily_to_serpapi()
    test_degradation_all_fail()

    # ToolRegistry 集成
    test_tool_registry_integration()

    # FunctionCallAgent 集成
    print("\n--- FunctionCallAgent 集成 ---")
    test_function_call_agent_integration()
    test_function_call_agent_multiple_searches()

    print("\n" + "=" * 60)
    print("MultiSourceSearchTool 所有测试通过 ✅")
    print("=" * 60)


if __name__ == "__main__":
    main()
