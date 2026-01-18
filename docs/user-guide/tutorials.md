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
pytest examples/01_inventory_discovery --agent-cov --agent-cov-html=report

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

---

## Tutorial 4: PromptFlow & Parallel Workers

**Scenario:** You are using **Microsoft PromptFlow** to orchestrate a complex DAG. You execute batch runs using `pf run`, which spawns multiple isolated worker processes. You need to ensure all parallel branches and guardrail states are tested.

**Strategy:** Since PromptFlow workers run in separate processes, standard instrumentation won't work. Use the `agent-cover` CLI wrapper to inject tracking into every worker and consolidate the results automatically.

### 1. The Flow Definition
The DAG references Jinja2 templates for prompts and Python files for custom tools.

```yaml title="examples/04_promptflow_complete/flow.dag.yaml"
--8<-- "04_promptflow_complete/flow.dag.yaml"

```

### 2. The Configuration (`agent-cover.yaml`)

We want to verify that our guardrail handles both allowed and forbidden inputs.

```yaml title="examples/04_promptflow_complete/agent-cover.yaml"
--8<-- "04_promptflow_complete/agent-cover.yaml"

```

### 3. Running with the CLI Wrapper

Instead of calling `pf run` directly, wrap it with the `agent-cover run` command.

```bash
agent-cover run -- pf run create --flow examples/04_promptflow_complete --data examples/04_promptflow_complete/data.jsonl --stream

```

### 4. The Consolidated Result

After the batch run completes, the CLI automatically merges the JSON fragments from all workers.

**Outcome:**

* **[Multi-process Aggregation](../../reference/agent_cover/cli/):** Even though workers are killed abruptly by PromptFlow, their coverage data is preserved in a single `coverage.xml`.
* **Jinja2 Coverage:** The scanner correctly maps runtime template hashes to files like `guardrail.jinja2`.
* **Full Decision Coverage:** Both `IN_SCOPE` and `OOS` values are captured, ensuring your guardrail logic is fully verified across the entire dataset.
