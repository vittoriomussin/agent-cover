"""Integration tests for the LangChain framework.

This module verifies that AgentCover correctly intercepts and records:
1. Prompt Template formatting and execution.
2. Tool definitions and executions.
3. Agent context propagation (ensuring tools are linked to the agent run).

It uses mock LLMs where possible to avoid real API calls and ensure deterministic tests.
"""

import pytest

from agent_cover.context import get_global_context_manager
from agent_cover.instrumentation import instrument_all

# Import agent-cover components
from agent_cover.registry import get_registry

# Conditional import for LangChain to avoid crashes if not installed in the env
langchain = pytest.importorskip("langchain")
from langchain.prompts import ChatPromptTemplate #noqa
from langchain.tools import tool #noqa
from langchain_core.language_models import FakeListLLM #noqa

# ==========================================
# 1. SETUP & FIXTURES
# ==========================================

@pytest.fixture(autouse=True)
def setup_teardown_coverage():
    """Fixture to reset the AgentRegistry and re-run instrumentation before each test.

    This ensures a clean state and prevents cross-contamination between tests.
    """
    # 1. Reset Registry state
    registry = get_registry()
    registry.clear()
    
    # 2. Reset Context state
    ctx = get_global_context_manager()
    if ctx.is_active():
        # Force reset if somehow left open
        ctx._var.set(False)

    # 3. Apply instrumentation (idempotent)
    # We explicitly call this to ensure patches are applied
    instrument_all()

    yield

    # Teardown (optional cleanup if needed)
    registry.clear()


# ==========================================
# 2. PROMPT COVERAGE TESTS
# ==========================================

def test_langchain_prompt_template_tracking():
    """Verifies that formatting a LangChain PromptTemplate triggers a coverage hit."""
    registry = get_registry()

    # Define a standard ChatPromptTemplate
    # AgentCover should detect this during initialization or runtime
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are a helpful assistant named {name}."),
        ("user", "{input}")
    ])

    # Simulate the usage of the prompt (formatting)
    # This is what happens inside a chain.invoke()
    _ = prompt.format_messages(name="Botty", input="Hello coverage!")

    # --- ASSERTIONS ---
    
    # 1. Check if the PROMPT definition was registered
    # We search for a key that contains the prompt text content
    definitions = registry.definitions
    prompt_def = None
    for key, meta in definitions.items():
        if meta.get("kind") == "PROMPT" and "You are a helpful assistant" in key:
            prompt_def = key
            break
    
    assert prompt_def is not None, "The prompt definition was not found in the registry."

    # 2. Check if the PROMPT was marked as executed
    # Note: formatting a prompt triggers execution coverage
    assert prompt_def in registry.executions, "The prompt was formatted but not marked as executed."


# ==========================================
# 3. AGENT & TOOL COVERAGE TESTS
# ==========================================

def test_langchain_agent_tool_execution():
    """Verifies that a custom @tool used by an AgentExecutor is correctly tracked.
    
    This test ensures that:
    1. The tool definition is registered.
    2. The tool execution is recorded ONLY when the context is active (inside the agent).
    """
    registry = get_registry()

    # Define a custom tool
    @tool
    def search_database(query: str) -> str:
        """Searches the mock database."""
        return "Database Result: 42"

    # Define a fake LLM that forces a tool call
    # This simulates the LLM deciding to call 'search_database'
    llm = FakeListLLM(responses=[ #noqa: F841
        # 1. LLM returns a Tool Call request (simulated for the agent loop)
        # Note: In a real integration with OpenAI, this would be a message with tool_calls.
        # Here we simplify by testing the tool execution directly or via a mock chain.
        "I will search for that." 
    ])
    
    # Since FakeListLLM doesn't support bind_tools natively in older versions,
    # we manually verify the tool instrumentation logic by simulating an Agent flow.
    
    # --- SIMULATE AGENT FLOW MANUALLY ---
    # We use the instrumented tool directly to verify the wrapper works.
    # In a real scenario, AgentExecutor calls this.
    
    # 1. Call OUTSIDE of agent context -> Should NOT be recorded as coverage execution
    search_database.invoke("query outside")
    
    # Verify it is NOT in executions yet
    tool_id = None
    for key in registry.definitions.keys():
        if ":TOOL:search_database" in key:
            tool_id = key
            break
            
    assert tool_id is not None, "Tool definition not found in registry."
    assert tool_id not in registry.executions, "Tool executed outside context should not be recorded."

    # 2. Call INSIDE agent context -> Should be recorded
    # We manually simulate the agent context activation
    ctx = get_global_context_manager()
    token = ctx.set_active(True)
    try:
        search_database.invoke("query inside")
    finally:
        ctx.reset(token)

    # --- ASSERTIONS ---
    assert tool_id in registry.executions, "Tool executed inside context WAS NOT recorded."


# ==========================================
# 4. ASYNC EXECUTION TESTS
# ==========================================

@pytest.mark.asyncio
async def test_async_chain_execution():
    """Verifies that instrumentation works correctly in async contexts (ainvoke)."""
    registry = get_registry()

    # Define a prompt
    prompt = ChatPromptTemplate.from_template("Tell me a joke about {topic}")
    
    # Manually activate context to simulate an async agent runner
    ctx = get_global_context_manager()
    token = ctx.set_active(True)
    
    try:
        # Async format
        await prompt.aformat_messages(topic="testing")
    finally:
        ctx.reset(token)

    # --- ASSERTIONS ---
    # Find the prompt in registry
    prompt_hit = False
    for key in registry.executions:
        # We look for the content hash or ID associated with the prompt
        if "PROMPT" in key and "Tell me a joke" in key:
            prompt_hit = True
            break
            
    assert prompt_hit, "Async prompt formatting did not register an execution."