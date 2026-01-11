# AgentCover

**AgentCover** is a Python library and `pytest` plugin designed to bring observability and quality assurance to LLM-based applications.

While standard coverage tools (like `coverage.py`) tell you if your code *ran*, **AgentCover** tells you if your Agent's **logic** and **prompts** were actually exercised. It verifies that your test suite covers all defined inputs, outputs, tools, and business decisions tracked by the [AgentRegistry](reference/agent_cover/registry.md).

## 🚀 Key Features

* **🧠 Decision Coverage**: Define business rules (e.g., "The agent must handle both `REFUND` and `SALES` intents") via [DecisionConfig](reference/agent_cover/config.md) and verify your tests hit all cases.
* **📝 Prompt Coverage**: Automatically discover all [Prompt Templates](reference/agent_cover/instrumentation/prompts/index.md) (LangChain, LlamaIndex, Jinja2) and ensure they are formatted/used during testing.
* **🛠️ Tool Coverage**: Ensure every registered [Tool](reference/agent_cover/instrumentation/tools/index.md) in your agent is actually invoked by the LLM during your test suite.
* **🔌 Framework Agnostic**: Works out-of-the-box with **LangChain**, **LlamaIndex**, **OpenAI**, and Microsoft [PromptFlow](reference/agent_cover/instrumentation/promptflow/index.md).
* **📊 Rich Reporting**: Generates beautiful HTML reports and standard Cobertura XML files (compatible with CI/CD tools) via the [Reporting](reference/agent_cover/reporting/index.md) module.

---

## ⚡ Quick Start

### 1. Installation

```bash
pip install agent-cover

```

### 2. Configuration

Create an `agent-cover.yaml` file in your project root to define your **Business Logic** requirements. This file is parsed into the [AgentCoverConfig](reference/agent_cover/config.md) object.

```yaml
# agent-cover.yaml
decisions:
  - id: intent_classification
    description: Ensure the agent classifies all supported intents.
    target_field: intent  # The field to look for in the JSON output
    expected_values:
      - SALES
      - SUPPORT
      - BILLING

```

### 3. Usage with Pytest

AgentCover works as a [Pytest Plugin](reference/agent_cover/plugin.md). You simply need to enable it via the CLI.

```bash
pytest --prompt-cov --prompt-cov-html=coverage_report

```

If your tests run your agent, AgentCover will automatically:

1. **Scan** your code for prompts and tools via [Discovery](reference/agent_cover/discovery.md).
2. **Instrument** the [LLM Providers](reference/agent_cover/instrumentation/llm_providers/index.md) to capture outputs.
3. **Analyze** the outputs against your `agent-cover.yaml` using the [OutputAnalyzer](reference/agent_cover/instrumentation/analyzer.md).
4. **Generate** a report in `coverage_report/index.html`.

---

## 🔍 How It Works

AgentCover operates on two layers managed by the [AgentCoverage Manager](reference/agent_cover/manager.md):

1. **Static Analysis (Discovery)**:
Before tests run, it scans your codebase to find:
* Prompt Templates (LangChain/LlamaIndex objects) via [PromptScanner](reference/agent_cover/instrumentation/prompts/index.md).
* Raw String Prompts (Variables named `PROMPT_...`) via [RawStringScanner](reference/agent_cover/instrumentation/raw_strings/index.md).
* Pydantic Models (to auto-generate decision rules) via [StructureScanner](reference/agent_cover/instrumentation/structures/index.md).
* Tool definitions.


2. **Runtime Instrumentation (Verification)**:
During test execution, it wraps your agent's core methods using [BaseInstrumentor](reference/agent_cover/instrumentation/base.md). When your agent runs, AgentCover tracks:
* Which prompt ID was rendered.
* Which tool was called (checked against the [AgentContext](reference/agent_cover/context.md)).
* What the LLM produced (intercepting the response to check against `expected_values`).



---

## 📖 Example Scenarios

### Verifying Business Logic

Imagine you have an agent that returns a JSON object. You want to ensure your tests cover all possible status codes.

**Code:**

```python
class Response(BaseModel):
    status: Literal["SUCCESS", "FAILURE", "RETRY"]

```

**AgentCover Config:**
AgentCover detects the `Literal` (via the [Structure Scanner](reference/agent_cover/instrumentation/structures/index.md)) or you can define it manually:

```yaml
decisions:
  - id: Response.status
    target_field: status
    expected_values: ["SUCCESS", "FAILURE", "RETRY"]

```

**Report:**
If your tests only ever produce "SUCCESS", AgentCover will report **33% Decision Coverage** and highlight that "FAILURE" and "RETRY" were missed.

---

## 📚 Documentation

Explore the detailed API reference to learn how to extend AgentCover or use it without pytest.

* **[Manager](reference/agent_cover/manager.md)**: The lifecycle controller of the library.
* **[Instrumentation](reference/agent_cover/instrumentation/index.md)**: How hooks work for Agents, Tools, and Prompts.
* **[Configuration](reference/agent_cover/config.md)**: Schema definition for `agent-cover.yaml`.
* **[Registry](reference/agent_cover/registry.md)**: Internal storage of coverage data.
* **[SDK](reference/agent_cover/sdk.md)**: Manual usage for scripts and notebooks.
