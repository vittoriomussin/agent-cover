"""Integration tests for the LlamaIndex framework.

This module is designed to be robust across LlamaIndex versions (v0.9.x legacy and v0.10+ core).
It validates:
1. Context propagation in AgentRunners.
2. Prompt Template formatting interception.
3. Tool definition and execution tracking.
"""

import pytest
from typing import Any, List, Optional

# --- ROBUST IMPORTS FOR CROSS-VERSION COMPATIBILITY ---
# 1. Core Import Strategy (LlamaIndex v0.10+ split vs v0.9 monolith)
try:
    import llama_index.core
    from llama_index.core.tools import FunctionTool
    from llama_index.core.agent import AgentRunner
    from llama_index.core.prompts import PromptTemplate
    from llama_index.core.llms import MockLLM
    LI_AVAILABLE = True
except ImportError:
    try:
        # Legacy LlamaIndex (< 0.10.0)
        import llama_index
        from llama_index.tools import FunctionTool
        from llama_index.agent import AgentRunner
        from llama_index.prompts import PromptTemplate
        from llama_index.llms import MockLLM
        LI_AVAILABLE = True
    except ImportError:
        LI_AVAILABLE = False

from agent_cover.context import get_global_context_manager
from agent_cover.instrumentation import instrument_all
from agent_cover.registry import get_registry

@pytest.fixture(autouse=True)
def setup_teardown_coverage():
    """Reset registry and instrumentation before each test."""
    registry = get_registry()
    registry.clear()
    
    ctx = get_global_context_manager()
    if ctx.is_active():
        ctx._var.set(False)

    instrument_all()
    yield
    registry.clear()

@pytest.mark.skipif(not LI_AVAILABLE, reason="LlamaIndex not installed")
def test_llama_index_prompt_template_tracking():
    """Verifies that PromptTemplate formatting is recorded (Version Agnostic)."""
    registry = get_registry()
    
    # Define a prompt (API is stable across versions)
    template_str = "Hello {name}, welcome to {place}."
    prompt = PromptTemplate(template_str)
    
    # Manually activate context (Prompts record only if context is active)
    ctx = get_global_context_manager()
    token = ctx.set_active(True)
    
    try:
        # Simulate formatting
        output = prompt.format(name="User", place="World")
    finally:
        ctx.reset(token)
    
    # Assertions
    assert "Hello User" in output
    
    # Check if we captured the definition (via static scan or dynamic init)
    # and the execution.
    has_execution = any("PROMPT" in k and key in registry.executions for key, k in registry.definitions.items())
    
    # Fallback check: strict check on executions list if metadata matching is fuzzy
    if not has_execution:
        # Check raw execution keys
        assert len(registry.executions) > 0, "No execution recorded for LlamaIndex prompt"

@pytest.mark.skipif(not LI_AVAILABLE, reason="LlamaIndex not installed")
def test_llama_index_tool_execution():
    """Verifies that FunctionTool is tracked when run inside an agent context."""
    registry = get_registry()

    # Define simple tool function
    def calculate_double(x: int) -> int:
        return x * 2

    # Create Tool (API stable)
    tool = FunctionTool.from_defaults(fn=calculate_double, name="double_tool")

    # 1. Run outside context -> Should NOT record
    tool.call(x=2)
    tool_defs = [k for k in registry.definitions.keys() if ":TOOL:double_tool" in k]
    if tool_defs:
        assert tool_defs[0] not in registry.executions

    # 2. Run inside context -> Should Record
    ctx = get_global_context_manager()
    token = ctx.set_active(True)
    try:
        res = tool.call(x=4)
        assert str(res) == "8"
    finally:
        ctx.reset(token)
        
    # Verify execution
    assert any(":TOOL:double_tool" in k for k in registry.executions)

@pytest.mark.skipif(not LI_AVAILABLE, reason="LlamaIndex not installed")
def test_llama_index_agent_runner_patching():
    """Verifies that AgentRunner is patched and activates context automatically."""
    # Setup Mock LLM to avoid API calls
    llm = MockLLM()
    
    # Define a dummy tool
    def magic_func(text: str) -> str: return "Magic"
    tool = FunctionTool.from_defaults(fn=magic_func, name="magic_tool")
    
    # Initialize Agent
    # This triggers the instrumentation patch on AgentRunner.__init__ or creation methods
    agent = AgentRunner.from_llm(llm=llm, tools=[tool])
    
    # We verify that the method we targeted in targets.py is actually patched
    # Note: AgentRunner.chat is the usual target
    
    is_patched = False
    if hasattr(agent, "chat") and getattr(agent.chat, "_ac_patched", False):
        is_patched = True
    elif hasattr(AgentRunner, "chat") and getattr(AgentRunner.chat, "_ac_patched", False):
        is_patched = True
        
    assert is_patched, "AgentRunner.chat was not patched by instrumentation"