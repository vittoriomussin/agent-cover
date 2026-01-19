# User Guide & Integrations

AgentCover is designed to fit into your existing workflow with zero to minimal code changes. Depending on your environment, you can choose one of three integration strategies.

## 🛠 Usage Strategies

### 1. [Pytest Plugin](../../reference/agent_cover/plugin/) (Recommended)
The easiest way to use AgentCover during local development or in CI/CD.
Simply add the `--agent-cov` flag to your pytest command.

```bash
pytest --agent-cov --agent-cov-html=reports/

```

* **Best for**: Unit and integration tests using LangChain or LlamaIndex.
* **Auto-discovery**: It automatically scans your repo for `PROMPT_` variables and Pydantic models.

---

### 2. [CLI Wrapper](../../reference/agent_cover/cli/) (For Distributed/Multi-process)

Some frameworks, like **Microsoft PromptFlow**, execute logic in isolated worker processes. Standard instrumentation won't reach them. Use the `run` command:

```bash
agent-cover run --source-dir ./src -- pf run create --flow ./my-flow

```

* **How it works**: It injects a bootstrap script via `PYTHONPATH` that initializes instrumentation inside every child process spawned by the target command.
* **Aggregation**: Once the command finishes, it merges all fragments from different workers into one consolidated report.

---

### 3. [SDK](../../reference/agent_cover/sdk/) (Manual Control)

For notebooks, custom scripts, or non-standard test runners.

```python
from agent_cover.manager import AgentCoverage

with AgentCoverage() as cov:
    # Your agent code here
    pass
# Coverage is automatically calculated and patches removed here

```

## 🔌 Supported Frameworks & API

AgentCover patches these libraries dynamically. We support multiple versions via a "best-effort" strategy.

{{ insert_generated_tables_here }}

## ⚙️ Configuration (`agent-cover.yaml`)

Define your business rules to track **[Decision Coverage](../../reference/agent_cover/config/)**.

```yaml
decisions:
  - id: "refund_policy"
    target_field: "refund_status"
    expected_values: ["APPROVED", "REJECTED", "NEEDS_REVIEW"]

```
