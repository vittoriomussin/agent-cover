# 🛡️ AgentCover

**AgentCover** is a specialized test coverage tool designed for **LLM Agents**. Unlike traditional code coverage (which tracks lines of Python code), AgentCover tracks the **Semantic Assets** of an AI application: **Prompts**, **Tools**, and **Business Logic Decisions**.

It integrates seamlessly with `pytest` and supports major frameworks like **LangChain** and **LlamaIndex**.

---

## 🧠 Internal Logic & Architecture

The library operates on a **hybrid approach** combining Static Analysis and Runtime Instrumentation.

### 1. The Three Layers of Coverage

| Layer | Component | Detection Logic |
| --- | --- | --- |
| **L1** | **Prompts** | Tracks if prompt templates or raw prompt strings are actually sent to the LLM. |
| **L2** | **Tools** | Tracks if the Agent successfully invokes the defined Tools (functions/APIs). |
| **L3** | **Decisions** | Tracks if the Agent generates specific business outcomes (e.g., specific JSON fields, Enums, or Classification values). |

### 2. Instrumentation Strategy

AgentCover uses **Monkey Patching** and **Callback Injection** to intercept execution without changing your source code.

1. **Static Discovery (Pre-test):**
* Scans the repository for `.py` files.
* Identifies **Raw Strings** (constants starting with `PROMPT_`, `TEMPLATE_`, etc.) via Regex.
* Identifies **Pydantic Models** to auto-discover expected output structures (Enums/Literals).
* Registers "Definitions" with a unique ID (File Path + Line Number).


2. **Runtime Patching (During Test):**
* **Agents:** Wraps `invoke`, `run`, `chat` methods to set an `Active Context`.
* **Prompt Objects:** Wraps `PromptTemplate` and `ChatPromptTemplate` to register usage when formatted.
* **Tools:** Wraps `BaseTool.run` / `_run` to track tool execution.
* **Callbacks:** Injects a global `CoverageCallbackHandler` into LangChain to analyze the raw text sent to LLMs (essential for matching Raw Strings).


3. **Resolution:**
* When a test runs, the library matches the **Executed Item** against the **Defined Item** in the registry.
* Generates a hit/miss report at the end of the session.



---

## 📂 Supported Formats

AgentCover supports two distinct ways of defining prompts.

### 1. Object-Based Prompts (Framework Native)

Supported when using specific classes from libraries. The library patches the `__init__` and `format` methods.

* **LangChain:**
* `langchain.prompts.PromptTemplate`
* `langchain.prompts.ChatPromptTemplate`


* **LlamaIndex:**
* `llama_index.core.prompts.PromptTemplate`
* `llama_index.core.prompts.SelectorPromptTemplate`



### 2. Raw String Prompts (Variables)

Supported for developers who store prompts as simple Python string constants.

* **Detection:** Based on variable naming conventions.
* **Matching:** Converts the string into a robust **Regex** (replacing `{variables}` with wildcards) and matches it against the final prompt sent to the LLM.

**Default Prefixes:** `PROMPT_`, `TEMPLATE_`, `SYS_MSG_`, `SYSTEM_MESSAGE`
**Default Suffixes:** `_PROMPT`, `_TEMPLATE`

```python
# ✅ This is detected automatically
PROMPT_SALES_AGENT = """
You are a sales assistant.
Answer the user question: {question}
"""

```

---

## 🛠️ Supported Libraries

The `targets.py` modules define the specific classes and methods that are instrumented.

| Library | Module | Targets Instrumented |
| --- | --- | --- |
| **LangChain** | `langchain.agents` | `AgentExecutor` (invoke, stream, astream) |
|  | `langchain.chains` | `LLMChain` (invoke, stream) |
|  | `langchain.prompts` | `PromptTemplate`, `ChatPromptTemplate` |
|  | `langchain.tools` | `BaseTool`, `StructuredTool` |
| **LlamaIndex** | `core.agent` | `AgentRunner` (chat, stream_chat) |
|  | `core.prompts` | `PromptTemplate`, `SelectorPromptTemplate` |
|  | `core.tools` | `FunctionTool`, `BaseTool` |
| **Pydantic** | `pydantic` | `BaseModel` (v1 & v2) for structure analysis |

---

## ⚙️ Configuration (Business Decisions)

To track **Business Logic** (e.g., "Did the agent ever decide to refund a user?"), you can define specific expected values in a `agent-cover.yaml` file in your root directory.

### `agent-cover.yaml` Structure

```yaml
decisions:
  - id: "intent_classification"          # Unique ID for the report
    description: "Main router intent"    # Human readable description
    target_field: "intent"               # The JSON key to look for in LLM output
    expected_values:                     # The values we expect to see covered
      - "SALES"
      - "SUPPORT"
      - "REFUND"
      
  - id: "sentiment_analysis"
    target_field: "sentiment"
    expected_values: ["POSITIVE", "NEGATIVE", "NEUTRAL"]

```

**Auto-Discovery:** AgentCover also scans your code for **Pydantic Models**. If it finds an `Enum` or `Literal` field inside a model, it automatically generates a decision path for coverage without manual YAML config.

---

## 🚀 Usage

### 1. Pytest Plugin (Recommended)

Run your existing tests with the `--prompt-cov` flag.

```bash
# Basic run
pytest --prompt-cov

# Generate reports
pytest --prompt-cov --prompt-cov-html=report_html --prompt-cov-xml=coverage.xml

# Custom source directory (if tests are outside src)
pytest --prompt-cov --prompt-source-dir=src

# Custom naming conventions for Raw Strings
pytest --prompt-cov --prompt-prefixes="MY_PROMPT_,TEXT_"

```

### 2. Manual SDK (For Scripts/Notebooks)

If you are not using pytest, you can trigger coverage manually.

```python
from agent_cover.sdk import start_coverage, generate_report

# 1. Start Instrumentation
start_coverage(source_dir="./src")

# ... Run your agent logic ...

# 2. Generate Report
generate_report(output_dir="coverage_report")

```

---

## 📟 Terminal Report Breakdown

When running `pytest --prompt-cov`, the terminal output is segmented to reflect the three layers of coverage defined in the architecture.

### 1. Prompt Coverage (Reflects L1)

Lists all detected **Prompt Templates** (LangChain/LlamaIndex) and **Raw Strings**.

* **Context:** Shows which file defines the prompt.
* **Status:** Indicates if the prompt string was ever actually sent to an LLM.
* **Preview:** Shows a snippet of the content to distinguish between similar prompts.

### 2. Completion Coverage (Reflects L2 & L3)

This section aggregates the Agent's behavior and capabilities.

#### A. Business Logic (Reflects L3)

Derived from `agent-cover.yaml` or auto-discovered Pydantic Models.

* **Decision ID:** The unique identifier for the logic path.
* **Missed Values:** **Critical Feature.** It lists exactly which semantic values were never produced by the LLM.
* *Example:* If you expect `["SALES", "SUPPORT", "REFUND"]` and only tested Sales and Support, the report will explicitly highlight `REFUND` as missed.



#### B. Internal Tools (Reflects L2)

Lists the tool classes or functions instrumented in the code.

* **Variable/Tool:** The specific tool name.
* **Coverage:** Calculates whether the `_run` or `invoke` method of the tool was triggered during the test session.

### 3. Total Code Objects

A final summary line calculating the overall "Health" of the Agent, aggregating the static definitions (Prompts + Tools) found vs. executed.