"""Matrix Tests for Context States.

Validates the behavior of the system under different context conditions:
Inactive, Active, Exceptions, and Parallel Execution.
"""

import asyncio

import pytest

from agent_cover.context import is_in_agent_context

# ==========================================
# 1. INACTIVE STATE (False Positive Protection)
# ==========================================

def test_ctx_inactive_tool_call_ignored(instrumentation_env):
    """If a tool is called DIRECTLY (outside an agent), it must NOT be recorded."""
    Tool = instrumentation_env["SyncTool"]
    reg = instrumentation_env["registry"]
    
    # Direct call (simulating a unit test on the tool itself)
    t = Tool()
    t.run("test")
    
    # Registry must be empty
    assert len(reg.executions) == 0

# ==========================================
# 2. ACTIVE STATE (True Positive)
# ==========================================

def test_ctx_active_agent_call_recorded(instrumentation_env):
    """If called via Agent, the context activates and records the tool usage."""
    Agent = instrumentation_env["SyncAgent"]
    Tool = instrumentation_env["SyncTool"]
    reg = instrumentation_env["registry"]
    
    a = Agent()
    t = Tool()
    a.invoke("test", t)
    
    # Now it must be present
    assert len(reg.executions) > 0

# ==========================================
# 3. EXCEPTION SAFETY (Leakage Protection)
# ==========================================

def test_ctx_resets_after_crash(instrumentation_env):
    """If the agent crashes, the context must reset to False.
    
    Otherwise, subsequent tests will be polluted (staying active).
    """
    Agent = instrumentation_env["SyncAgent"]
    
    # Simulate a broken tool that raises an exception
    class BrokenTool:
        def run(self, q): raise ValueError("Boom")
        
    a = Agent()
    
    # The exception must bubble up
    with pytest.raises(ValueError):
        a.invoke("test", BrokenTool())
        
    # BUT the global context must be clean
    assert is_in_agent_context() is False

# ==========================================
# 4. ASYNC CONCURRENCY (Isolation)
# ==========================================

@pytest.mark.asyncio
async def test_ctx_parallel_agents_isolation(instrumentation_env):
    """Two agents running in parallel must not interfere with each other.
    
    Agent A (Slow) vs Agent B (Fast).
    """
    AsyncAgent = instrumentation_env["AsyncAgent"]
    AsyncTool = instrumentation_env["AsyncTool"]
    
    agent_a = AsyncAgent()
    agent_b = AsyncAgent()
    tool = AsyncTool()
    
    # If context wasn't isolated (ContextVars), 
    # B finishing might close A's context while A is still running.
    
    await asyncio.gather(
        agent_a.ainvoke("slow", tool),
        agent_b.ainvoke("fast", tool)
    )
    
    # If we reached here without ContextVar errors (e.g. token mismatch),
    # and final context is False, isolation worked.
    assert is_in_agent_context() is False