"""
my_calculator_tool.py — 数学计算工具
=====================================

基于 BaseTool + ToolParameter 的自定义工具，支持安全评估数学表达式。

用法:
    from hello_agents.tools.calculator import CalculatorTool

    tool = CalculatorTool()
    result = tool.execute(expression="2 + 3 * 4")  # → "14"
    result = tool.execute(expression="sqrt(256)")   # → "16.0"
"""

from __future__ import annotations

import math
from typing import Any

from hello_agents.core import BaseTool, ToolParameter, ToolExecuteError

# 安全的命名空间：仅暴露 math 模块函数和基本运算符
_SAFE_NAMESPACE: dict[str, Any] = {
    # math 常用函数
    "sqrt": math.sqrt,
    "pow": pow,
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    # 三角函数
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    # 对数和指数
    "log": math.log,
    "log2": math.log2,
    "log10": math.log10,
    "exp": math.exp,
    # 常数
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
    # 取整
    "ceil": math.ceil,
    "floor": math.floor,
    # 弧度/角度转换
    "radians": math.radians,
    "degrees": math.degrees,
    # 其他
    "factorial": math.factorial,
    "gcd": math.gcd,
    "lcm": math.lcm,
}


class CalculatorTool(BaseTool):
    """
    数学计算工具。

    安全地评估数学表达式，支持：
    - 基本运算：+ - * / ** // %
    - 数学函数：sqrt, pow, sin, cos, log, exp 等
    - 常数：pi, e, tau

    示例:
        tool = CalculatorTool()
        tool.execute(expression="sqrt(16) + 3 * 2")  # → "10.0"
        tool.execute(expression="pow(2, 10)")         # → "1024"
    """

    name = "calculator"
    description = (
        "执行数学计算。支持基本运算（+ - * / ** // %）和常见数学函数"
        "（sqrt, pow, sin, cos, tan, log, log2, log10, exp, abs, round,"
        " min, max, ceil, floor, factorial, gcd, lcm）。"
        "可用常数：pi, e, tau。"
        "示例表达式: '2 + 3 * 4', 'sqrt(256)', 'pow(2, 10)', 'sin(pi/2)'"
    )
    parameters = [
        ToolParameter(
            name="expression",
            type="string",
            description="要计算的数学表达式。例: '2 + 3 * 4', 'sqrt(256)', 'pow(2, 10)', 'sin(pi/2)'，"
                        "支持括号、函数调用和数学常数。",
            required=True,
        ),
    ]

    def execute(self, expression: str = "") -> str:
        """
        安全评估数学表达式。

        使用受限的命名空间，仅允许数学运算，阻止任意代码执行。
        """
        if not expression:
            return "错误: 表达式不能为空"

        try:
            # 使用受限命名空间编译和评估表达式
            code = compile(expression, "<calculator>", "eval")
            result = eval(code, {"__builtins__": {}}, _SAFE_NAMESPACE)

            # 格式化结果：整数显示为 int，浮点数保留合理精度
            if isinstance(result, float):
                if result == float("inf"):
                    return "错误: 计算结果为无穷大"
                if result == float("-inf"):
                    return "错误: 计算结果为负无穷大"
                if math.isnan(result):
                    return "错误: 计算结果非数字 (NaN)"
                if result == int(result):
                    return str(int(result))
                return f"{result:.10g}"
            return str(result)
        except SyntaxError:
            return f"错误: 表达式语法无效: '{expression}'"
        except ZeroDivisionError:
            return "错误: 除以零"
        except (ValueError, OverflowError, NameError, TypeError) as e:
            return f"错误: 计算失败 — {e}"
        except Exception as e:
            raise ToolExecuteError(f"计算工具执行失败: {e}") from e
