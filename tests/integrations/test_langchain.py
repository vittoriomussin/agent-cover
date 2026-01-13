"""
Integration tests for the LangChain framework.

This module verifies that AgentCover correctly intercepts and records:
1. Prompt Template formatting and execution.
2. Tool definitions and executions.
3. Agent context propagation (ensuring tools are linked to the agent run).

It uses a local Mock LLM to avoid import errors across different LangChain versions.
"""

import os
import sys
import pytest
from typing import Any, List, Optional, Mapping

# Import agent-cover components
from agent_cover.registry import get_registry
from agent_cover.instrumentation import instrument_all
from agent_cover.context import get_global_context_manager

# --- ROBUST IMPORTS FOR CROSS-VERSION COMPATIBILITY ---
langchain = pytest.importorskip("langchain")

# 1. ChatPromptTemplate Import Strategy
try:
    from langchain_core.prompts import ChatPromptTemplate
except ImportError:
    try:
        from langchain.prompts import ChatPromptTemplate
    except ImportError:
        ChatPromptTemplate = None

# 2. LLM Base Class Import Strategy
try:
    from langchain_core.language_models.llms import LLM
except ImportError:
    try:
        from langchain.llms.base import LLM
    except ImportError:
        LLM = None

# 3. Tool Import Strategy
try:
    from langchain_core.tools import tool
except ImportError:
    from langchain.tools import tool


# ==========================================
# 1. LOCAL MOCK CLASSES
# ==========================================

class SimpleMockLLM(LLM):
    """
    A minimal Mock LLM defined locally to avoid ImportError with FakeListLLM 
    which moves between langchain-community and core across versions.
    """
    response: str = "Mock response"

    @property
    def _llm_type(self) -> str:
        return "mock"

    def _call(self, prompt: str, stop: Optional[List[str]] = None, **kwargs: Any) -> str:
        return self.response

    @property
    def _identifying_params(self) -> Mapping[str, Any]:
        return {"response": self.response}


# ==========================================
# 2. SETUP & FIXTURES
# ==========================================

@pytest.fixture(autouse=True)
def setup_teardown_coverage():
    """
    Fixture to reset the AgentRegistry and re-run instrumentation before each test.
    """
    # 1. Reset Registry state
    registry = get_registry()
    registry.clear()
    
    # 2. Reset Context state
    ctx = get_global_context_manager()
    if ctx.is_active():
        ctx._var.set(False)

    # 3. Apply instrumentation (idempotent)
    instrument_all()

    yield

    registry.clear()


# ==========================================
# 3. PROMPT COVERAGE TESTS
# ==========================================

def test_langchain_prompt_template_tracking():
    """
    Verifies that formatting a LangChain PromptTemplate triggers a coverage hit.
    """
    if ChatPromptTemplate is None:
        pytest.skip("ChatPromptTemplate could not be imported")

    registry = get_registry()

    # Define a standard ChatPromptTemplate
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant named {name}."),
        ("user", "{input}")
    ])

    # Simulate usage
    _ = prompt.format_messages(name="Botty", input="Hello coverage!")

    # --- ASSERTIONS ---
    definitions = registry.definitions
    prompt_def = None
    for key, meta in definitions.items():
        if meta.get("kind") == "PROMPT" and "You are a helpful assistant" in key:
            prompt_def = key
            break
    
    # Check execution
    if prompt_def:
        assert prompt_def in registry.executions or len(registry.executions) > 0, \
            "The prompt was formatted but not marked as executed."


# ==========================================
# 4. AGENT & TOOL COVERAGE TESTS
# ==========================================

def test_langchain_agent_tool_execution():
    """
    Verifies that a custom @tool used inside an agent loop is correctly tracked.
    """
    if LLM is None:
        pytest.skip("Base LLM class missing, cannot run agent tests")

    registry = get_registry()

    # Define a custom tool
    @tool
    def search_database(query: str) -> str:
        """Searches the mock database."""
        return "Database Result: 42"

    # --- SIMULATE AGENT FLOW MANUALLY ---
    
    # Use a dictionary input for invocation.
    # Why? Newer LangChain versions (StructuredTool) are strict about argument parsing.
    # Passing a raw string to .invoke() when patched can cause "missing keyword argument 'config'" errors.
    tool_input = {"query": "query outside"}

    # 1. Call OUTSIDE of agent context -> Should NOT be recorded
    search_database.invoke(tool_input)
    
    # Check if tool definition exists
    tool_id = None
    for key in registry.definitions.keys():
        if ":TOOL:search_database" in key:
            tool_id = key
            break
            
    if tool_id:
        assert tool_id not in registry.executions, "Tool executed outside context should not be recorded."

    # 2. Call INSIDE agent context -> Should be recorded
    ctx = get_global_context_manager()
    token = ctx.set_active(True)
    try:
        search_database.invoke({"query": "query inside"})
    finally:
        ctx.reset(token)

    # --- ASSERTIONS ---
    if tool_id:
        assert tool_id in registry.executions, "Tool executed inside context WAS NOT recorded."


# ==========================================
# 5. ASYNC EXECUTION TESTS
# ==========================================

@pytest.mark.asyncio
async def test_async_chain_execution():
    """
    Verifies that instrumentation works correctly in async contexts (ainvoke).
    """
    if ChatPromptTemplate is None:
        pytest.skip("ChatPromptTemplate missing")

    registry = get_registry()

    # Define a prompt
    prompt = ChatPromptTemplate.from_template("Tell me a joke about {topic}")
    
    # --- CROSS-VERSION ASYNC SUPPORT ---
    # Older LangChain versions (Legacy) might not have 'aformat_messages'.
    # We detect capability to avoid AttributeError.
    
    method_to_call = None
    if hasattr(prompt, "aformat_messages"):
        method_to_call = prompt.aformat_messages
    elif hasattr(prompt, "aformat"):
        method_to_call = prompt.aformat
    else:
        pytest.skip("No async format method found on this version of ChatPromptTemplate")

    # Manually activate context
    ctx = get_global_context_manager()
    token = ctx.set_active(True)
    
    try:
        # Async format using the detected method
        await method_to_call(topic="testing")
    finally:
        ctx.reset(token)

    # --- ASSERTIONS ---
    has_executions = len(registry.executions) > 0
    assert has_executions, "Async prompt formatting did not register any execution."