# HelloAgents

A lightweight, composable multi-agent framework built from scratch in Python. No heavy dependencies — just the OpenAI SDK and your creativity.

Current Version: v0.8.3

## Features

- **6 Agent Patterns**: ReAct, Plan-and-Solve, Reflection, Orchestrator, Simple, FunctionCall
- **Table-Driven Factory**: New agent patterns registered in one line via `_AGENT_PATTERNS` dict — no if/elif chains
- **7 LLM Providers**: OpenAI, DeepSeek, ZhipuAI, MindScope (DashScope), Anthropic, Ollama, vLLM
- **Streaming**: Real-time token streaming with 9 event types
- **Native Function Calling**: OpenAI tool-calling via FunctionCallAgent
- **Tool Chain**: Ordered tool pipelines with `$prev`/`$N` data flow references
- **Parallel Execution**: Async tool execution with `asyncio.gather`
- **Built-in Tools**: Calculator, Multi-source Search (Tavily + SerpAPI with degradation)
- **Editable Install**: `pip install -e "."` for development with instant code reload

## Quick Start

```python
from hello_agents_impl import create_agent, HelloAgentsLLM, ToolRegistry
from hello_agents.tools import CalculatorTool

# Set up LLM
llm = HelloAgentsLLM()

# Register tools
registry = ToolRegistry()
registry.register(CalculatorTool())

# Create agent
agent = create_agent("function_call", llm=llm, tool_registry=registry)

# Run
result = agent.run("What is sqrt(256) + 3 * 4?")
print(result)
```

## Project Structure

```
hello-agents/
├── hello_agents/               # Core framework
│   ├── core.py                 # Provider Layer + Core Layer + Events + BaseAgent
│   ├── message.py              # Unified message format
│   ├── tool_chain.py           # ToolChain + ToolChainManager
│   ├── llm.py                  # HelloAgentsLLM client
│   └── tools/                  # Built-in tools
│       ├── calculator.py       # CalculatorTool
│       └── search.py           # MultiSourceSearchTool
├── hello_agents_impl/          # Agent implementations
│   ├── factory.py              # create_agent()
│   ├── simple_agent.py
│   ├── react_agent.py
│   ├── reflection_agent.py
│   ├── plan_solve_agent.py
│   ├── orchestrator_agent.py
│   └── function_call_agent.py
├── tests/                      # 114 tests across 4 suites
├── examples/                   # Demo scripts
├── ARCHITECTURE.md             # Architecture documentation
├── REQUIREMENTS.md             # RFC specifications
└── TEST.md                     # Test documentation
```

## Installation

```sh
pip install -e .            # Core (openai + python-dotenv)
pip install -e ".[all]"     # Full (includes anthropic, tavily, serpapi)
```

## Running Tests

```sh
cd hello-agents && PYTHONPATH=. python3 tests/test_core.py
cd hello-agents && PYTHONPATH=. python3 tests/test_tool_chain.py
cd hello-agents && PYTHONPATH=. python3 tests/test_calculator.py
cd hello-agents && PYTHONPATH=. python3 tests/test_search.py
```

## Requirements

- Python 3.9+
- `openai>=1.0`
- `python-dotenv>=1.0`
- Optional: `anthropic`, `tavily-python`, `serpapi`

## License

MIT
