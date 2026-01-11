# Advanced Usage

While the `pytest` plugin is the easiest way to use AgentCover, you can integrate it manually into any script or different test runner using the SDK.

## Manual Instrumentation

Use the `AgentCoverage` context manager or the `start_coverage` SDK function.

### Using the Context Manager (Recommended)

This ensures that patches are applied at the start and safely removed (un-patched) at the end.

```python
from agent_cover.manager import AgentCoverage

def main():
    # Initialize coverage
    with AgentCoverage() as coverage:
        
        # ... Run your agent logic or custom test suite here ...
        my_agent.invoke("Hello world")

        # Access coverage data programmatically
        print(f"Executions: {len(coverage.registry.executions)}")

    # Patches are removed automatically here

```

### Using the SDK Helper

If you want to run coverage for a script and automatically generate a report on exit:

```python
from agent_cover.sdk import start_coverage

if __name__ == "__main__":
    # 1. Start coverage (registers atexit hooks for reporting)
    start_coverage(
        source_dir="src", 
        report_dir="reports/agent-cover",
        auto_save=True
    )

    # 2. Run your code
    run_my_agent_logic()
    
    # When the script ends, reports are generated automatically.

```

## Customizing Raw String Scanning

If you don't use `PromptTemplate` objects but store prompts in global string variables, you can tell AgentCover how to find them.

By default, we look for variables starting with `PROMPT_` or ending with `_TEMPLATE`. You can add your own:

```python
from agent_cover.instrumentation.raw_strings import set_custom_prefixes

set_custom_prefixes(["MY_BOT_MSG_", "AI_INSTRUCTION_"])
# Now variables like MY_BOT_MSG_WELCOME = "..." will be tracked.

```