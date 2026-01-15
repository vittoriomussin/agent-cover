# Tutorials & Examples

Explore common usage patterns for AgentCover. These examples demonstrate how to move from simple discovery to complex logic verification using **real LLM interactions**.

!!! note "Prerequisites"
    Examples 2 and 3 require a valid `OPENAI_API_KEY` environment variable because they perform real network calls to verify that AgentCover correctly intercepts live traffic.

---

## Tutorial 1: The Inventory Scan (Zero-Config)

**Scenario:** You have inherited a codebase ("Legacy App") with no tests and no documentation. You want to know what Prompts and Tools exist in the code.

**Strategy:** Run `agent-cover` without writing any specific test logic. The [Static Discovery](../../reference/agent_cover/discovery/) engine will scan your files and build an inventory report.

### 1. The Codebase
The application defines prompts as global variables and tools using decorators.

```python title="examples/01_inventory_discovery/legacy_code.py"
--8<-- "01_inventory_discovery/legacy_code.py"

```

### 2. The "Dummy" Test

We create a placeholder test just to trigger the pytest runner.

```python title="examples/01_inventory_discovery/test_map.py"
--8<-- "01_inventory_discovery/test_map.py"

```

### 3. The Result

Run the following command:

```bash
pytest examples/01_inventory_discovery --prompt-cov --prompt-cov-html=report

```

**Outcome:** You receive an HTML report listing definitions identified by the [Raw String Scanner](../../reference/agent_cover/instrumentation/raw_strings/) and [Tool Instrumentor](../../reference/agent_cover/instrumentation/tools/), pinpointing exactly where they are defined in the file system.

---

## Tutorial 2: Full Logic Coverage (LangChain)

**Scenario:** You are building a Banking Agent. It is critical that the agent handles both `BALANCE_SHOWN` and `TRANSFER_DONE` outcomes. You want to ensure your test suite actually triggers the LLM to call the correct tools.

**Strategy:**

1. Define the business rules in `agent-cover.yaml`.
2. Use a real `AgentExecutor` with `ChatOpenAI`.
3. Write tests that prompt the agent to perform different actions.

### 1. Configuration (`agent-cover.yaml`)

We explicitly define the intents we expect to see using [DecisionConfig](../../reference/agent_cover/config/).

```yaml title="examples/02_langchain_complete/agent-cover.yaml"
--8<-- "02_langchain_complete/agent-cover.yaml"

```

### 2. The Agent Logic

This agent uses real Tools. AgentCover tracks their execution only when the LLM effectively calls them.

```python title="examples/02_langchain_complete/bank_agent.py"
--8<-- "02_langchain_complete/bank_agent.py"

```

### 3. The Test Suite

We invoke the agent with different inputs. We skip the test if no API Key is found.

```python title="examples/02_langchain_complete/test_bank.py"
--8<-- "02_langchain_complete/test_bank.py"

```

**Outcome:**

* **Prompt Coverage:** 100% (The ChatPromptTemplate is formatted and sent to OpenAI).
* **[Tool Coverage](../../reference/agent_cover/instrumentation/tools/):** 100% (The LLM decided to call both `get_balance` and `transfer_funds` in separate tests).
* **[Decision Coverage](../../reference/agent_cover/config/):** 100% (Both `BALANCE_SHOWN` and `TRANSFER_DONE` were observed in the output).

---

## Tutorial 3: Framework Agnostic (Raw OpenAI)

**Scenario:** You don't use LangChain or LlamaIndex. You write raw Python strings and call `openai` directly.

**Strategy:** AgentCover's [Raw String Scanner](../../reference/agent_cover/instrumentation/raw_strings/) detects variables based on naming conventions (e.g., `PROMPT_...`), and the [LLM Instrumentor](../../reference/agent_cover/instrumentation/llm_providers/) intercepts the real API payload.

### 1. The Raw Implementation

We use a standard `OpenAI` client. Note how prompts are defined as global constants.

```python title="examples/03_raw_openai_strings/simple_bot.py"
--8<-- "03_raw_openai_strings/simple_bot.py"

```

### 2. The Test

We perform a real classification request. [LLMProviderInstrumentor](../../reference/agent_cover/instrumentation/llm_providers/) intercepts the network call transparently.

```python title="examples/03_raw_openai_strings/test_raw.py"
--8<-- "03_raw_openai_strings/test_raw.py"

```

**Outcome:**
The report will show that `PROMPT_USER_TEMPLATE` was **covered** because the text sent to the OpenAI API matched the regex pattern generatedby the [Regex Generator](../../reference/agent_cover/instrumentation/raw_strings/scanner/) from the static string variable.
