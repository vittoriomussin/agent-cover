"""# Instrumentation Factory Tests.

**Scope:** The `instrument_all` composition root.
**Target Module:** `agent_cover.instrumentation`

## 🎯 Goal
Verify that the global instrumentation function correctly aggregates various
sub-instrumentors (Tools, Agents, Prompts) and handles partial failures gracefully.

## 🧪 What we test
1.  **Resilience:** If one instrumentor crashes (e.g., library not installed), others should still run.
2.  **Configuration:** DI parameters are passed correctly to sub-components.
"""

from unittest.mock import MagicMock, patch

from agent_cover.instrumentation import instrument_all


def test_instrument_all_resilience_to_failures():
    """Scenario: 'scan_raw_strings' fails and 'PromptFlow' is missing.

    Expected: AgentInstrumentor (which works) is still returned in the active list.
    """
    mock_registry = MagicMock()

    # We patch other instrumentors to fail, isolating AgentInstrumentor.
    # This proves that failures in X, Y, Z do not stop AgentInstrumentor from being returned.
    with (
        patch(
            "agent_cover.instrumentation.scan_raw_string_prompts",
            side_effect=ValueError("Scan Error"),
        ),
        patch(
            "agent_cover.instrumentation.PromptFlowInstrumentor",
            side_effect=ImportError("No module"),
        ),
        patch(
            "agent_cover.instrumentation.PromptInstrumentor",
            side_effect=Exception("Prompt fail"),
        ),
        patch(
            "agent_cover.instrumentation.ToolInstrumentor",
            side_effect=Exception("Tool fail"),
        ),
        patch(
            "agent_cover.instrumentation.LLMProviderInstrumentor",
            side_effect=Exception("LLM fail"),
        ),
        patch(
            "agent_cover.instrumentation.GlobalCallbackInstrumentor",
            side_effect=Exception("Callback fail"),
        ),
        patch("agent_cover.instrumentation.AgentInstrumentor") as MockAgentInst,
    ):
        # Setup working instrumentor
        mock_agent_instance = MockAgentInst.return_value

        # Execute
        active_list = instrument_all(registry=mock_registry)

        # Verify
        assert len(active_list) == 1
        assert active_list[0] == mock_agent_instance


def test_instrument_all_parameter_passing():
    """Verifies that dependency injection parameters reach the constructors."""
    fake_importer = MagicMock()

    with patch("agent_cover.instrumentation.AgentInstrumentor") as MockAgentInst:
        instrument_all(importer_func=fake_importer)

        # Verify call args
        _, kwargs = MockAgentInst.call_args
        assert kwargs["importer_func"] == fake_importer
