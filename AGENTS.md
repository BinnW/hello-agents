# Repository Guidelines

## Project Structure & Module Organization

```
hello-agents/
├── hello_agents/               # Core framework package
│   ├── __init__.py             # Re-exports core symbols
│   ├── llm.py                  # HelloAgentsLLM — OpenAI-compatible client
│   ├── message.py              # Message dataclass
│   ├── core.py                 # Provider Layer + Core Layer + Events + BaseAgent
│   ├── tool_chain.py           # ToolChain + ToolChainManager
│   └── tools/                  # Built-in tools
│       ├── __init__.py
│       ├── calculator.py       # CalculatorTool
│       └── search.py           # MultiSourceSearchTool
├── hello_agents_impl/          # Agent implementations
│   ├── __init__.py
│   ├── factory.py              # create_agent()
│   ├── simple_agent.py
│   ├── react_agent.py
│   ├── reflection_agent.py
│   ├── plan_solve_agent.py
│   ├── orchestrator_agent.py
│   └── function_call_agent.py
├── tests/                      # Test suite
│   ├── test_core.py            # 65 tests
│   ├── test_tool_chain.py      # 22 tests
│   ├── test_calculator.py      # 17 tests
│   └── test_search.py          # 10 tests
├── examples/                   # Practice/demo scripts (not part of framework)
├── README.md
├── pyproject.toml
├── REQUIREMENTS.md
├── ARCHITECTURE.md
├── TEST.md
└── AGENTS.md                   # This file
```

## Build, Test, and Development Commands

Use Python 3 in a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[all]"
```

Run test suites:

```sh
cd hello-agents && PYTHONPATH=. python3 tests/test_core.py
cd hello-agents && PYTHONPATH=. python3 tests/test_tool_chain.py
cd hello-agents && PYTHONPATH=. python3 tests/test_calculator.py
cd hello-agents && PYTHONPATH=. python3 tests/test_search.py
```

## Coding Style & Naming Conventions

Follow standard Python style: 4-space indentation, snake_case for functions and variables. Use type hints where practical. Keep module-level imports clean and organized.

- Package names: `hello_agents`, `hello_agents_impl` (snake_case)
- Class names: PascalCase
- Functions/variables: snake_case
- Environment variables: UPPER_SNAKE_CASE

## Testing Guidelines

Tests live in `tests/` with file names `test_*.py`. Each test function is named `test_<descriptive_name>()`. Mock external API calls so tests do not require network access or real credentials. The current tests use `unittest.mock.patch` for mocking.

## Commit & Pull Request Guidelines

Use concise imperative commits: `Add feature X`, `Fix bug in Y`. Pull requests should include a short description, verification commands, and notes about API-facing behavior changes.

## Security & Configuration Tips

Never commit `.env` files, API keys, or logs containing secrets. Configure credentials through environment variables or a local ignored `.env` file.

## Development process specifications

- 首先阅读REQUIREMENTS.md文件，并从 "实现中需求" 开始进行需求实现
- 需求实现需要按照如下步骤进行
- 第一步，深入理解需求，并对需求进行拆解，拆解成一个或多个模块，将拆解内容更新到REQUIREMENTS.md文件中
- 第二步，开始对多个模块进行设计，设计时遵从的第一个原则是，每个模块优先使用单独的文件保存，避免多个模块聚集在一个文件当中造成代码设计过于臃肿，过程中与用户反复确认设计细节，直到用户输入 "模块设计结束" 为止。**每次都要询问，不允许跳过**
- 第三步，模块设计确认后，将设计内容更新在ARCHITECTURE.md文件中
- 第四步，设计完成后，开始进行代码实现，并针对代码实现设计测试用例，将测试用例保存在TEST.md文件中
- 第五步，与用户确认测试用例合理性。**每次都要询问，不允许跳过**
- 第六步，确认好测试用例后开始自动执行三轮代码迭代优化
- 第七步，将需求设计及实现情况更新在REQUIREMENTS.md文件当中，必须保留原始的需求内容，并把已经实现的需求存入 "已实现需求" 内
- 第八步，每次新增一个需求，将版本号的最后一位+1，满15后向前进位
