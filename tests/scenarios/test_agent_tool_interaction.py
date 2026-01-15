"""Tests for Agent-Tool Context Interaction.

Verifies that tools are only recorded when executed within the scope of an Agent.
"""

from agent_cover.context import get_global_context_manager
from agent_cover.instrumentation.agents.patcher import AgentInstrumentor
from agent_cover.instrumentation.tools.patcher import ToolInstrumentor

# ==========================================
# 1. SCOPE VALIDATION
# ==========================================


def test_tool_recorded_only_inside_agent(clean_registry):
    """Verifies the complete flow: Agent -> activates context -> Tool -> records execution.

    Also verifies that calling a tool directly (outside agent) does NOT record execution.
    """

    # 1. Define Fake Classes (Simulating LangChain)
    class FakeTool:
        name = "search"

        def run(self, q):
            return "result"

    class FakeAgent:
        def invoke(self, q):
            t = FakeTool()
            # Simulate internal call (which will be patched)
            return t.run(q)

    # 2. Configuration Injection
    mock_modules = {
        "fake_lib": type("mod", (), {"FakeAgent": FakeAgent, "FakeTool": FakeTool})
    }

    # 3. Agent Instrumentation
    agent_inst = AgentInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {
                "module": "fake_lib",
                "class_name": "FakeAgent",
                "methods": {"invoke": "sync"},
            }
        ],
    )

    # 4. Tool Instrumentation
    tool_inst = ToolInstrumentor(
        registry=clean_registry,
        context_manager=get_global_context_manager(),  # Important: share singleton
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {"module": "fake_lib", "class_name": "FakeTool", "methods": ["run"]}
        ],
    )

    agent_inst.instrument()
    tool_inst.instrument()

    # --- SCENARIO A: Direct Tool Call (Out of Context) ---
    t = FakeTool()
    t.run("test")
    # MUST NOT be recorded
    assert not any("TOOL:search" in k for k in clean_registry.executions)

    # --- SCENARIO B: Agent Call (In Context) ---
    a = FakeAgent()
    a.invoke("test")
    # NOW it must be recorded
    assert any("TOOL:search" in k for k in clean_registry.executions)
