"""Unit Tests for Agent Instrumentation Logic.

This module validates that the Agent Instrumentor correctly wraps
execution methods with the Context Manager strategies.
"""

from unittest.mock import MagicMock, patch

from agent_cover.context import AgentContextManager
from agent_cover.instrumentation.prompts.patcher import PromptExecutionStrategy

# ==========================================
# 1. Context Strategy Tests
# ==========================================

def test_prompt_not_recorded_if_context_inactive(clean_registry):
    """Verifies that the strategy logic respects the Context Manager state.
    
    Scenario:
        A method wrapped by `PromptExecutionStrategy` is called.
    
    Expected:
        - If Context is Inactive: No recording.
        - If Context is Active: Recording occurs.
    """
    ctx_manager = AgentContextManager() 
    strategy = PromptExecutionStrategy()
    
    original_format = MagicMock(return_value="Hello")
    wrapped_format = strategy.wrap(original_format, ctx_manager)
    
    instance = MagicMock()
    instance._coverage_id = "PROMPT:123"
    
    with patch("agent_cover.registry.get_registry", return_value=clean_registry):
        # 1. Inactive
        wrapped_format(instance)
        assert len(clean_registry.executions) == 0, "Recorded when inactive"
        
        # 2. Active
        ctx_manager.set_active(True)
        wrapped_format(instance)
        assert "PROMPT:123" in clean_registry.executions, "Failed to record when active"