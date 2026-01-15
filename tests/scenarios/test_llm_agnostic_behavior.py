"""Tests for LLM Provider Context Independence.

Verifies the architectural rule: "LLM Calls are always relevant".
Unlike Tools (which require an active Agent context), LLM calls should be
recorded even if executed in a standalone script or test setup, as they
represent expensive I/O and decision points.
"""

from unittest.mock import MagicMock

from agent_cover.context import is_in_agent_context
from agent_cover.instrumentation.llm_providers.patcher import LLMProviderInstrumentor

# ==========================================
# 1. STANDALONE LLM CALL
# ==========================================


def test_llm_recorded_without_agent_context(clean_registry):
    """Scenario: Direct call to an LLM provider (e.g., OpenAI) in a script.

    Expected:
        - Context is Inactive.
        - Execution is RECORDED (Difference from Tools).
    """

    # 1. Setup Mock Provider
    class MockOpenAI:
        @classmethod
        def create(cls, prompt):
            return "completion"

    mock_mod = MagicMock()
    mock_mod.MockOpenAI = MockOpenAI

    # 2. Instrument
    inst = LLMProviderInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: {"openai_lib": mock_mod},
        targets_provider=lambda: [
            {
                "module": "openai_lib",
                "class_name": "MockOpenAI.create",
                "params": {"type": "class_method"},
            }
        ],
        # Dummy extractor that returns something to trigger analysis
        extractors=[MagicMock()],
    )
    inst.instrument()

    # 3. Verify Context is Inactive
    assert is_in_agent_context() is False

    # 4. Execute Direct Call
    MockOpenAI.create("hello")

    # 5. Verify Registry
    # We check if the Analyzer was triggered. Since LLMProviderInstrumentor
    # delegates to the analyzer immediately (it doesn't use the registry.executions
    # set for the call itself, but triggers analysis which *might* hit decision rules).
    #
    # However, to be strict, we verify that the instrumentor logic *ran*.
    # Since we can't easily spy on internal registry hits without config,
    # we verify that the wrapper didn't early-return due to context check.

    # If the wrapper logic in `patcher.py` for LLMs had a context check,
    # it would look like ToolInstrumentor.
    # This test fails if you accidentally copy-pasted the context check to LLMs.

    # To make this test robust, let's inject an analyzer that records hits.
    inst.analyzer.analyze = MagicMock()

    MockOpenAI.create("hello again")

    # If analyze is called, it means we bypassed any context checks.
    inst.analyzer.analyze.assert_called()
