"""Tests for Error Handling and Retry Logic.

Ensures that exceptions raised by Tools do not break the instrumentation lifecycle,
allowing Agents to catch errors and retry without losing context.
"""

from agent_cover.context import is_in_agent_context
from agent_cover.instrumentation.agents.patcher import AgentInstrumentor
from agent_cover.instrumentation.tools.patcher import ToolInstrumentor

# ==========================================
# 1. RETRY LOOP SCENARIO
# ==========================================


def test_agent_can_retry_after_tool_crash(clean_registry):
    """Scenario: Agent tries Tool -> Tool Fails -> Agent Catches -> Agent Retries Tool -> Success.

    Verifies that the Context Manager resets correctly even after an exception bubbles up
    from the instrumented wrapper.
    """

    # 1. Setup Flaky Tool
    class FlakyTool:
        name = "flaky"

        def __init__(self):
            self.attempts = 0

        def run(self, q):
            self.attempts += 1
            if self.attempts == 1:
                raise ValueError("Random API Error")
            return "Success"

    # 2. Setup Resilient Agent
    class ResilientAgent:
        def invoke(self, tool):
            try:
                return tool.run("try 1")
            except ValueError:
                # Catching the exception implies the Context for "try 1" must have closed
                return tool.run("try 2")

    # 3. Instrument
    mock_modules = {
        "lib": type(
            "mod", (), {"FlakyTool": FlakyTool, "ResilientAgent": ResilientAgent}
        )
    }

    AgentInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {
                "module": "lib",
                "class_name": "ResilientAgent",
                "methods": {"invoke": "sync"},
            }
        ],
    ).instrument()

    ToolInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {"module": "lib", "class_name": "FlakyTool", "methods": ["run"]}
        ],
    ).instrument()

    # 4. Execute
    agent = ResilientAgent()
    tool = FlakyTool()

    result = agent.invoke(tool)

    # 5. Verify
    assert result == "Success"
    # Registry should show execution (at least once)
    assert any("TOOL:flaky" in k for k in clean_registry.executions)
    # Context must be clean
    assert is_in_agent_context() is False
