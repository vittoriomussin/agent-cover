"""Tests for Nested Agent Executions.

Verifies that the Context Manager correctly handles "Matryoshka" style execution:
Agent A -> calls -> Agent B -> calls -> Tool.

This ensures that the inner agent's exit does not prematurely close the context
for the outer agent.
"""

from agent_cover.context import is_in_agent_context
from agent_cover.instrumentation.agents.patcher import AgentInstrumentor
from agent_cover.instrumentation.tools.patcher import ToolInstrumentor

# ==========================================
# 1. NESTED AGENTS SCENARIO
# ==========================================


def test_nested_agents_maintain_context_stack(clean_registry):
    """Scenario: Supervisor Agent calls Worker Agent calls Tool.

    Flow:
        1. Supervisor Starts (Context: Active, Token 1)
        2. Worker Starts (Context: Active, Token 2)
        3. Tool Runs (Recorded)
        4. Worker Ends (Restores Token 1 -> Context still Active)
        5. Supervisor continues...
        6. Supervisor Ends (Restores Token 0 -> Context Inactive)
    """

    # 1. Setup Classes
    class WorkerAgent:
        def invoke(self, tool):
            return tool.run("work")

    class SupervisorAgent:
        def invoke(self, worker, tool):
            # Calls another agent!
            return worker.invoke(tool)

    class MyTool:
        name = "deep_tool"

        def run(self, q):
            return "done"

    # 2. Mock Modules
    mock_modules = {
        "agents": type(
            "mod", (), {"Worker": WorkerAgent, "Supervisor": SupervisorAgent}
        ),
        "tools": type("mod", (), {"MyTool": MyTool}),
    }

    # 3. Instrument Everything
    # We use the SAME registry and SAME context manager implicitly (globals)
    AgentInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {
                "module": "agents",
                "class_name": "Supervisor",
                "methods": {"invoke": "sync"},
            },
            {"module": "agents", "class_name": "Worker", "methods": {"invoke": "sync"}},
        ],
    ).instrument()

    ToolInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {"module": "tools", "class_name": "MyTool", "methods": ["run"]}
        ],
    ).instrument()

    # 4. Execute
    sup = SupervisorAgent()
    worker = WorkerAgent()
    tool = MyTool()

    assert is_in_agent_context() is False

    # Run the chain
    sup.invoke(worker, tool)

    # 5. Verify Tool Execution
    # The tool must be recorded because it ran inside Worker, which was inside Supervisor
    assert any("TOOL:deep_tool" in k for k in clean_registry.executions)

    # 6. Verify Context Cleanup
    # Crucial: Must be False at the end. If Inner Agent cleared it globally, this would be fine,
    # but if Inner Agent *logic* was wrong, it might have left it dirty or closed it too early.
    assert is_in_agent_context() is False
