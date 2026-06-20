"""
my_search_tool.py — 多源搜索工具
==================================

基于 BaseTool + ToolParameter 的多源搜索工具，聚合 Tavily 和 SerpAPI 搜索，
带自动降级机制和统一输出格式。

用法:
    from hello_agents.tools.search import MultiSourceSearchTool

    tool = MultiSourceSearchTool()
    result = tool.execute(query="华为最新手机")
    result = tool.execute(query="AI trends", max_results=5)
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv() -> None:
        return None

from hello_agents.core import BaseTool, ToolParameter, ToolExecuteError

load_dotenv()

# ── Tavily 搜索 ──────────────────────────────────────────────────────────────


def _tavily_search(query: str, max_results: int = 5) -> str:
    """使用 Tavily API 进行搜索。"""
    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        raise ValueError("TAVILY_API_KEY 未配置")

    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=api_key)
        response = client.search(query=query, max_results=max_results, search_depth="basic")
        return _format_tavily_response(response, query)
    except ImportError:
        raise ImportError("tavily 库未安装，请运行: pip install tavily-python")
    except Exception as e:
        raise RuntimeError(f"Tavily 搜索失败: {e}") from e


def _format_tavily_response(response: Dict[str, Any], query: str) -> str:
    """将 Tavily 原始响应格式化为统一输出。"""
    results: List[Dict[str, Any]] = response.get("results", [])
    if not results:
        return f"Tavily 搜索 '{query}' 无结果。"

    lines = [
        f"搜索查询: {query}",
        f"搜索时间: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"数据来源: Tavily",
        f"结果数量: {len(results)}",
        "",
    ]
    for i, r in enumerate(results, 1):
        title = r.get("title", "无标题")
        url = r.get("url", "")
        content = r.get("content", r.get("snippet", "无内容"))
        lines.append(f"[{i}] {title}")
        if url:
            lines.append(f"    链接: {url}")
        lines.append(f"    摘要: {content}")
        lines.append("")

    return "\n".join(lines).strip()


# ── SerpAPI 搜索 ─────────────────────────────────────────────────────────────


def _serpapi_search(query: str, max_results: int = 5) -> str:
    """使用 SerpAPI 进行 Google 搜索。"""
    api_key = os.getenv("SERPAPI_API_KEY", "")
    if not api_key:
        raise ValueError("SERPAPI_API_KEY 未配置")

    try:
        from serpapi import SerpApiClient

        params: Dict[str, Any] = {
            "engine": "google",
            "q": query,
            "api_key": api_key,
            "hl": "zh-CN",
            "gl": "cn",
        }
        client = SerpApiClient(params)
        search_results = client.get_dict()
        return _format_serpapi_response(search_results, query, max_results)
    except ImportError:
        raise ImportError("serpapi 库未安装，请运行: pip install serpapi")
    except Exception as e:
        raise RuntimeError(f"SerpAPI 搜索失败: {e}") from e


def _format_serpapi_response(data: Dict[str, Any], query: str, max_results: int) -> str:
    """将 SerpAPI 原始响应格式化为统一输出。"""
    lines = [
        f"搜索查询: {query}",
        f"搜索时间: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"数据来源: SerpAPI (Google)",
        "",
    ]

    # 优先：answer box / knowledge graph 直接答案
    if "answer_box_list" in data:
        lines.append("直接答案:")
        lines.append("\n".join(str(item) for item in data["answer_box_list"]))
        return "\n".join(lines)

    if "answer_box" in data and "answer" in data["answer_box"]:
        lines.append("直接答案:")
        lines.append(str(data["answer_box"]["answer"]))
        return "\n".join(lines)

    if "knowledge_graph" in data and "description" in data["knowledge_graph"]:
        lines.append("知识图谱:")
        lines.append(str(data["knowledge_graph"]["description"]))
        lines.append("")

    # 有机搜索结果
    organic = data.get("organic_results", [])
    if not organic:
        return "\n".join(lines) + f"\n未找到与 '{query}' 相关的结果。"

    lines.append(f"结果数量: {min(len(organic), max_results)}")
    lines.append("")
    for i, res in enumerate(organic[:max_results], 1):
        title = res.get("title", "无标题")
        link = res.get("link", "")
        snippet = res.get("snippet", "无摘要")
        lines.append(f"[{i}] {title}")
        if link:
            lines.append(f"    链接: {link}")
        lines.append(f"    摘要: {snippet}")
        lines.append("")

    return "\n".join(lines).strip()


# ── 统一输出模板 ────────────────────────────────────────────────────────────


def _build_empty_result(query: str) -> str:
    """构造无结果的统一输出。"""
    return (
        f"搜索查询: {query}\n"
        f"搜索时间: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
        f"数据来源: 无\n"
        f"结果: 未找到相关结果。"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# MultiSourceSearchTool
# ═══════════════════════════════════════════════════════════════════════════════


class MultiSourceSearchTool(BaseTool):
    """
    多源搜索工具。

    聚合 Tavily 和 SerpAPI 搜索，自动降级：
    1. 优先使用 Tavily 搜索
    2. Tavily 不可用时自动降级到 SerpAPI
    3. 两者均不可用时返回错误提示

    统一输出格式包含：搜索查询、搜索时间、数据来源、结果摘要。

    示例:
        tool = MultiSourceSearchTool()
        tool.execute(query="AI 最新进展")
        tool.execute(query="Python asyncio", max_results=3)
    """

    name = "multi_source_search"
    description = (
        "多源搜索引擎，聚合 Tavily 和 SerpAPI (Google) 搜索结果。"
        "优先使用 Tavily，不可用时自动降级到 SerpAPI。"
        "适用于获取实时信息、时事新闻、知识查询等场景。"
    )
    parameters = [
        ToolParameter(
            name="query",
            type="string",
            description="搜索关键词或问题。所有语言的搜索词均支持。",
            required=True,
        ),
        ToolParameter(
            name="max_results",
            type="integer",
            description="最大返回结果数量，默认 5。范围：1-10。",
            required=False,
            default=5,
        ),
    ]

    # 降级顺序：按优先级排列的搜索后端名称
    _SEARCH_BACKENDS: List[str] = ["tavily", "serpapi"]

    def execute(self, query: str = "", max_results: int = 5) -> str:
        """
        执行多源搜索，按优先级尝试各后端。

        Args:
            query: 搜索关键词。
            max_results: 最大返回结果数（1-10）。

        Returns:
            统一格式的搜索结果字符串。
        """
        if not query or not query.strip():
            return _build_empty_result("(空查询)")

        if max_results < 1:
            max_results = 1
        elif max_results > 10:
            max_results = 10

        errors: List[str] = []

        for backend_name in self._SEARCH_BACKENDS:
            backend_fn = globals()[f"_{backend_name}_search"]
            try:
                result = backend_fn(query.strip(), max_results)
                if result:
                    return result + f"\n\n(使用 {backend_name.upper()} 搜索)"
            except (ValueError, RuntimeError, ImportError) as e:
                errors.append(f"[{backend_name}] {e}")
                continue

        # 所有后端均失败
        error_detail = "; ".join(errors) if errors else "未知错误"
        return (
            f"搜索查询: {query}\n"
            f"搜索时间: {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n"
            f"数据来源: 无\n"
            f"结果: 所有搜索源均不可用。\n"
            f"原因: {error_detail}\n"
            f"请检查以下环境变量是否正确配置:\n"
            f"  - TAVILY_API_KEY (优先)\n"
            f"  - SERPAPI_API_KEY (备用)"
        )
