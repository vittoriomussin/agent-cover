# Configuration

AgentCover is configured primarily via an `agent-cover.yaml` file in your project root, and secondarily via CLI flags.

## The `agent-cover.yaml` File

This file defines the **Business Logic** decisions you want to enforce.

```yaml
decisions:
  - id: "OrderProcessor.status"        # Unique ID for the rule
    description: "Check order flow"    # Description for the report
    target_field: "status"             # JSON key to look for in LLM output
    expected_values:                   # Values required for 100% coverage
      - "PENDING"
      - "SHIPPED"
      - "CANCELLED"

  - id: "SentimentAnalysis"
    target_field: "sentiment"
    expected_values: ["POSITIVE", "NEGATIVE", "NEUTRAL"]
```


### Auto-Discovery (Pydantic)

If you use **Pydantic** models for your agent's structured output, you don't need to write the YAML manually!

AgentCover automatically scans your Pydantic models for:

* `Enum` fields
* `Literal` types
* `bool` fields

It generates "Virtual Decisions" automatically. For example:

```python
class Classification(BaseModel):
    label: Literal["SPAM", "HAM"]

```

AgentCover implicitly creates a rule expecting both `"SPAM"` and `"HAM"` to appear in your test outputs.

## Pytest CLI Options

| Option | Description | Default |
| --- | --- | --- |
| `--agent-cov` | Enable the plugin. | `False` |
| `--agent-cov-html=<dir>` | Generate HTML report to directory. | `None` |
| `--agent-cov-xml=<file>` | Generate Cobertura XML report. | `None` |
| `--agent-cov-json=<file>` | Generate JSON data dump. | `agent_coverage.json` |
| `--agent-source-dir=<dir>` | Root directory to scan for modules. | Current Working Dir |
| `--prompt-prefixes=<list>` | Custom raw string prefixes (comma-separated). | `None` |
