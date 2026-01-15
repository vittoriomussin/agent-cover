# Agent Cover

[![PyPI version](https://badge.fury.io/py/agent-cover.svg)](https://badge.fury.io/py/agent-cover)
[![Tests](https://github.com/vittoriomussin/agent-cover/actions/workflows/test.yml/badge.svg)](https://github.com/vittoriomussin/agent-cover/actions/workflows/test.yml)
[![codecov](https://codecov.io/github/vittoriomussin/agent-cover/graph/badge.svg?token=H071SUY80A)](https://codecov.io/github/vittoriomussin/agent-cover)
[![Docs](https://github.com/vittoriomussin/agent-cover/actions/workflows/deploy_docs.yml/badge.svg)](https://github.com/vittoriomussin/agent-cover/actions/workflows/deploy_docs.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

**Agent Cover** is a framework-agnostic testing utility designed for LLMOps. It provides **Logical Coverage** metrics for LLM Agents, verifying that test suites adequately exercise the agent's capabilities, such as tool usage, prompt templates, and decision branches.

[**Read the Documentation**](https://vittoriomussin.github.io/agent-cover/)

---

## The Problem

Traditional code coverage tools (like `coverage.py`) measure executed Python lines. However, in LLM-based applications, "line coverage" is an insufficient metric for reliability. An agent might execute 100% of the codebase while failing to utilize specific tools or ignoring critical prompt instructions.

**Agent Cover** bridges this gap by introducing **Decision Coverage**:
1.  **Static Inventory:** Analyzes the codebase to identify all available capabilities (Tools, Prompts, Structured Outputs).
2.  **Runtime Instrumentation:** Monitors execution during tests to verify which capabilities are actually invoked by the LLM.

## Key Features

* **Automated Capability Discovery:** Uses static analysis to map the application's surface area (tools, prompts) without manual configuration.
* **Framework Agnostic:** Native support for major ecosystems including LangChain, LlamaIndex, PromptFlow, and the official OpenAI SDK.
* **Detailed Reporting:** Generates HTML reports visualization of coverage gaps.
* **Pytest Integration:** Seamless integration via the `--agent-cov` flag.
* **CI/CD Enforceable:** Can be configured to fail pipelines if logical coverage falls below defined thresholds.

---

## Installation

Install the package from PyPI:

```bash
pip install agent-cover

```

For development and testing support:

```bash
pip install "agent-cover[dev]"

```

---

## Quick Start

Agent Cover supports a **Test-Driven Discovery** workflow. It can be used to generate an inventory of an existing application to guide the creation of integration tests.

### 1. Create a Mapping Test

Create a minimal test file that imports your agent's core logic. This allows the static analyzer to inspect the registered components.

```python
# tests/test_inventory.py
def test_map_application():
    # Importing the module triggers the static analysis registry
    from my_llm_app import agent_graph
    assert True

```

### 2. Execute with Coverage

Run pytest using the agent-cover plugin:

```bash
pytest tests/test_inventory.py --agent-cov

```

### 3. Analyze the Report

The tool will output an inventory of detected components:

* **Prompts:** 12 detected
* **Tools:** 4 detected (e.g., `search_db`, `calculator`)
* **Coverage:** 0%

This inventory serves as a baseline requirement list for the integration test suite.

---

## Supported Frameworks

Agent Cover uses monkey-patching and AST parsing to support the following libraries:

| Framework | Status | Features Tracked |
| --- | --- | --- |
| **LangChain** | Supported | Tools, Chains, Callbacks, Pydantic Parsers |
| **LlamaIndex** | Supported | Tools |
| **OpenAI SDK** | Supported | ChatCompletions, Function Calling |
| **PromptFlow** | Supported | Nodes, Flows, Tools |
| **Raw Python** | Supported | Regex-based Prompt Discovery |

---

## Architecture

The system operates in three phases during a test run:

```mermaid
graph LR
    A[Static Analysis] -->|Scans Code| B(Inventory Registry)
    C[Pytest Suite] -->|Runs Tests| D(Runtime Instrumentation)
    D -->|Intercepts Context| B
    B -->|Reconciles| E[Coverage Report]

```

1. **Static Analysis:** Upon import, registries are patched to capture definitions of Tools and Prompts.
2. **Runtime Instrumentation:** Uses `ContextVars` to trace LLM interactions and Tool executions across async boundaries.
3. **Reconciliation:** Compare the static inventory against runtime events to calculate the coverage ratio.

---

## Contributing

Contributions are welcome. Please ensure all pull requests pass the CI quality gates.

1. Clone the repository.
2. Install development dependencies: `pip install -e ".[dev]"`
3. Install pre-commit hooks: `pre-commit install`
4. Run the test suite: `pytest`

## License

This project is licensed under the MIT License.
