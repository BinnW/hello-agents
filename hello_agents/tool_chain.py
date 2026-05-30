"""
tool_chain.py — 工具调用链
===========================

提供工具调用链的创建、执行和管理功能。
支持将多个工具按顺序串联，前一步的输出自动传递给下一步。

用法:
    from hello_agents.tool_chain import ToolChain, ToolChainStep, ToolChainManager

    chain = ToolChain("search_and_calc", [
        ToolChainStep("multi_source_search"),
        ToolChainStep("calculator"),
    ], registry)
    result = chain.execute(query="2+2 等于多少")
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Dict, List, TYPE_CHECKING

if TYPE_CHECKING:
    from hello_agents.core import ToolRegistry


@dataclass
class ToolChainStep:
    """
    工具调用链中的一个步骤。

    Attributes:
        tool_name: 要调用的工具名称。
        param_mapping: 参数名称到值来源的映射。
            值来源使用以下引用语法：
            - "$input": 调用链的初始输入 kwargs（格式化为字符串）。
            - "$prev": 前一步的输出文本。
            - "$N":   第 N 步（0-indexed）的输出文本。
            - 其他普通字符串作为字面值直接传入。
            当 param_mapping 为空时，前一步的输出会自动作为工具的第一个参数传入。
    """

    tool_name: str
    param_mapping: Dict[str, str] = field(default_factory=dict)


class ToolChainExecuteError(Exception):
    """工具调用链执行失败时抛出的异常。"""


class ToolChain:
    """
    工具调用链 — 按顺序执行一组工具，前后数据自动传递。

    用法示例:
        chain = ToolChain("analyze", [
            ToolChainStep("multi_source_search"),
            ToolChainStep("calculator", param_mapping={"expression": "$prev"}),
        ], registry)
        result = chain.execute(query="sqrt(16) 加 3 等于多少")
    """

    def __init__(
        self,
        name: str,
        steps: List[ToolChainStep],
        tool_registry: ToolRegistry,
    ) -> None:
        if not name:
            raise ValueError("调用链名称不能为空")
        if not steps:
            raise ValueError("调用链步骤列表不能为空")
        self.name = name
        self.steps = steps
        self._registry = tool_registry

    def execute(self, **initial_kwargs: Any) -> str:
        """
        同步执行调用链。按顺序执行每个步骤，前一步的输出可供后续步骤引用。

        Returns:
            最后一步的输出文本。
        """
        context: Dict[str, str] = {}

        for i, step in enumerate(self.steps):
            params = self._resolve_params(i, context, initial_kwargs)
            try:
                output = self._registry.execute(step.tool_name, **params)
            except (KeyError, Exception) as e:
                raise ToolChainExecuteError(
                    f"调用链 '{self.name}' 第 {i} 步 '{step.tool_name}' 执行失败: {e}"
                ) from e
            context[str(i)] = output

        return context[str(len(self.steps) - 1)]

    async def async_execute(self, **initial_kwargs: Any) -> str:
        """
        异步执行调用链。各步骤仍按顺序执行，但每步使用异步工具执行。

        Returns:
            最后一步的输出文本。
        """
        context: Dict[str, str] = {}

        for i, step in enumerate(self.steps):
            params = self._resolve_params(i, context, initial_kwargs)
            try:
                output = await self._registry.async_execute(step.tool_name, **params)
            except (KeyError, Exception) as e:
                raise ToolChainExecuteError(
                    f"调用链 '{self.name}' 第 {i} 步 '{step.tool_name}' 异步执行失败: {e}"
                ) from e
            context[str(i)] = output

        return context[str(len(self.steps) - 1)]

    def _resolve_params(
        self,
        step_index: int,
        context: Dict[str, str],
        initial_kwargs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        将 param_mapping 中的引用解析为实际参数值。

        引用规则:
            "$input"  → initial_kwargs 的字符串表示
            "$prev"   → 前一步输出 (context[str(step_index - 1)])
            "$N"      → 第 N 步输出 (context["N"])
            其他字符串 → 字面值直接传入
        """
        step = self.steps[step_index]

        if not step.param_mapping:
            if step_index == 0:
                # 第一步：如果 initial_kwargs 匹配工具的已知参数，直接传递
                return dict(initial_kwargs)
            else:
                # 默认行为：将前一步输出传入工具的第一个参数
                prev = context[str(step_index - 1)]
                try:
                    tool = self._registry.get(step.tool_name)
                    if tool.parameters:
                        first_param = tool.parameters[0].name
                        return {first_param: prev}
                except KeyError:
                    pass
                return {"input": prev}

        resolved: Dict[str, Any] = {}
        for param_name, source_ref in step.param_mapping.items():
            if source_ref == "$input":
                # 如果 initial_kwargs 中有与参数同名的 key，直接取值
                # 否则使用 initial_kwargs 的字符串表示
                resolved[param_name] = initial_kwargs.get(
                    param_name,
                    str(initial_kwargs) if initial_kwargs else "",
                )
            elif source_ref == "$prev":
                if step_index == 0:
                    resolved[param_name] = str(initial_kwargs)
                else:
                    resolved[param_name] = context[str(step_index - 1)]
            elif source_ref.startswith("$"):
                # "$N" — 引用第 N 步的输出
                try:
                    idx = source_ref[1:]  # 去掉 $
                    resolved[param_name] = context[idx]
                except KeyError:
                    raise ToolChainExecuteError(
                        f"调用链 '{self.name}' 第 {step_index} 步引用了不存在的步骤 '{source_ref}'"
                    )
            else:
                # 普通字面值
                resolved[param_name] = source_ref
        return resolved


class ToolChainManager:
    """
    工具调用链管理器。

    使用字典 {chain_name: ToolChain} 管理多个调用链，
    支持按名称注册、查找、执行。

    用法示例:
        manager = ToolChainManager(registry)
        manager.register(chain)
        result = manager.execute("analyze", query="test")
    """

    def __init__(self, tool_registry: ToolRegistry) -> None:
        self._chains: Dict[str, ToolChain] = {}
        self._registry = tool_registry

    def register(self, chain: ToolChain) -> None:
        """注册一个调用链。如名称已存在则抛出 ValueError。"""
        if chain.name in self._chains:
            raise ValueError(f"调用链 '{chain.name}' 已存在")
        self._chains[chain.name] = chain

    def get(self, name: str) -> ToolChain:
        """按名称获取调用链。如未找到则抛出 KeyError。"""
        chain = self._chains.get(name)
        if chain is None:
            raise KeyError(f"未找到调用链 '{name}'")
        return chain

    def execute(self, name: str, **initial_kwargs: Any) -> str:
        """按名称执行调用链。"""
        return self.get(name).execute(**initial_kwargs)

    async def async_execute(self, name: str, **initial_kwargs: Any) -> str:
        """按名称异步执行调用链。"""
        return await self.get(name).async_execute(**initial_kwargs)

    def remove(self, name: str) -> None:
        """移除一个调用链。如未找到则抛出 KeyError。"""
        if name not in self._chains:
            raise KeyError(f"未找到调用链 '{name}'")
        del self._chains[name]

    def list_names(self) -> List[str]:
        """返回所有已注册的调用链名称列表。"""
        return list(self._chains.keys())

    @property
    def all(self) -> Dict[str, ToolChain]:
        """返回所有调用链的字典副本。"""
        return dict(self._chains)
