"""Tests for Composite Tool Executions (Chain of Tools).

Verifies that the instrumentation correctly tracks nested tool calls:
Agent -> calls -> OuterTool -> calls -> InnerTool.

Both tools must be recorded because the execution scope remains active
down the call stack.
"""

from agent_cover.instrumentation.agents.patcher import AgentInstrumentor
from agent_cover.instrumentation.tools.patcher import ToolInstrumentor

# ==========================================
# 1. TOOL CHAIN SCENARIO
# ==========================================


def test_composite_tool_propagates_context(clean_registry):
    """Scenario: An Agent calls a 'MetaTool', which internally calls a 'SubTool'.

    Expected:
        - Context active in Agent.
        - Context active in MetaTool.
        - Context active in SubTool.
        - Both tools recorded in registry.
    """

    # 1. Setup Classes
    class SubTool:
        name = "sub_tool"

        def run(self, q):
            return "sub_result"

    class MetaTool:
        name = "meta_tool"

        def run(self, q):
            # Internal call to another tool
            sub = SubTool()
            return f"meta({sub.run(q)})"

    class Agent:
        def invoke(self, tool):
            return tool.run("start")

    # 2. Mock Modules
    mock_modules = {
        "lib": type(
            "mod", (), {"Agent": Agent, "MetaTool": MetaTool, "SubTool": SubTool}
        )
    }

    # 3. Instrument
    AgentInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {"module": "lib", "class_name": "Agent", "methods": {"invoke": "sync"}}
        ],
    ).instrument()

    ToolInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {"module": "lib", "class_name": "MetaTool", "methods": ["run"]},
            {"module": "lib", "class_name": "SubTool", "methods": ["run"]},
        ],
    ).instrument()

    # 4. Execute
    agent = Agent()
    meta = MetaTool()

    # Run the chain
    result = agent.invoke(meta)

    # 5. Verify Logic
    assert result == "meta(sub_result)"

    # 6. Verify Registry
    # Both tools must be present because the context flow is:
    # Agent (Active=True) -> MetaTool (Check True -> Record) -> SubTool (Check True -> Record)
    assert any("TOOL:meta_tool" in k for k in clean_registry.executions)
    assert any("TOOL:sub_tool" in k for k in clean_registry.executions)
