# Contributing to Agent Cover

Thank you for investing your time in contributing to Agent Cover! 🚀

Agent Cover is a specialized testing tool for LLM Agents. Because we interact with the internals of complex frameworks (LangChain, LlamaIndex, PromptFlow), our testing and contribution standards are strict to ensure stability.

This guide details how to set up your environment, how to add support for new frameworks, and how to update the CI pipeline.

---

## 🛠️ Development Setup

We use **Poetry** for dependency management and packaging.

### 1. Clone and Install

```bash
git clone https://github.com/vittoriomussin/agent-cover.git
cd agent-cover

# Install dependencies using Poetry
poetry install

```

### 2. Setup Pre-commit Hooks

We use `pre-commit` to enforce code style (Ruff) and type checking (MyPy) before every commit.

```bash
poetry run pre-commit install

```

---

## 🧪 Testing Strategy

We distinguish strictly between **Unit Tests** (fast, mocked) and **Integration Tests** (slow, real dependencies).

### 1. Running Tests Locally

We do **not** use standard `pytest --cov`. To ensure the coverage engine correctly monitors the test process itself, use the following command:

```bash
poetry run coverage run --source=agent_cover -m pytest

```

To view the report:

```bash
poetry run coverage report -m
# OR
poetry run coverage xml

```

### 2. Unit Tests (`tests/core`, `tests/instrumentation`)

* **Must be fast.**
* Mock everything.

### 3. Integration Tests (`tests/integrations`)

If you are adding support for a new library version or framework, you **must** add a reproduction script here.

* These tests run in the CI pipeline with specific dependencies installed.
* They verify that our monkey-patching actually works with the real library installed.

---

## 🏗️ Architecture: Adding New Frameworks

**⚠️ Important:** Do not create new directories inside `src/agent_cover/instrumentation/`.

The architecture is data-driven. To add support for a new framework or library, you simply register the target methods in the existing configuration files.

### Where to add definitions:

| Component Type | File to Modify | Example |
| --- | --- | --- |
| **LLM Provider** | `instrumentation/llm_providers/targets.py` | Adding `anthropic.Client.create` |
| **Prompt Template** | `instrumentation/prompts/targets.py` | Adding a new `Guidance` template class |
| **Agent Tool** | `instrumentation/tools/targets.py` | Adding support for `crewai.tools.BaseTool` |
| **Agent Runner** | `instrumentation/agents/targets.py` | Adding a new Orchestrator entry point |

### Example: Adding Anthropic Support

You do **not** create a `instrumentation/anthropic` folder. instead, open `instrumentation/llm_providers/targets.py` and append to the list:

```python
# src/agent_cover/instrumentation/llm_providers/targets.py

SUPPORTED_PROVIDERS = [
    # ... existing openai targets ...
    {
        "module": "anthropic.resources.completions",
        "class_name": "Completions.create",
        "params": {"type": TYPE_CLASS_METHOD},
        "min_version": "0.3.0"
    }
]

```

---

## 🔄 Updating the CI Pipeline

If you add support for a new framework (e.g., `crewai`), you must ensure it is tested in the CI.

1. Create a test file: `tests/integrations/test_crewai.py`.
2. Open `.github/workflows/test.yml`.
3. Add a new entry to the `integration-tests` matrix strategy.

### Example CI Update

```yaml
# .github/workflows/test.yml

matrix:
  include:
    # ... existing scenarios ...
    - scenario: "CrewAI Support"
      python-version: "3.11"
      # Install the specific library version you are testing against
      deps: "crewai==0.1.0"
      # Point to your new integration test
      test-target: "tests/integrations/test_crewai.py"

```

---

## 📮 Pull Request Checklist

Before submitting your PR, please ensure:

- [ ] You have added the target definition in the correct `targets.py` file.
- [ ] You have added a corresponding integration test in `tests/integrations/`.
- [ ] You have updated the CI workflow (`test.yml`) to run that integration test.
- [ ] You have run `poetry run coverage run --source=agent_cover -m pytest` locally and it passes.
- [ ] Pre-commit hooks (`ruff`, `mypy`) pass.

Thank you for helping us verify the logic of LLM Agents! 🛡️
