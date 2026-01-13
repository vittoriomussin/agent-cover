"""Execution Matrix Tests.

Validates different combinations of Synchronous and Asynchronous execution models.
"""


import pytest

from agent_cover.context import AgentContextManager
from agent_cover.instrumentation.strategies import SyncGenContextWrapper

# ==========================================
# 1. SYNC -> SYNC
# ==========================================

def test_exec_sync_agent_sync_tool(instrumentation_env):
    """Classic Scenario: Sync Agent calls Sync Tool."""
    Agent = instrumentation_env["SyncAgent"]
    Tool = instrumentation_env["SyncTool"]
    reg = instrumentation_env["registry"]

    agent = Agent()
    tool = Tool()
    
    # Execution
    res = agent.invoke("test", tool)
    
    assert res == "sync_result:test"
    # Verification: Both must be in registry
    # Note: Agent isn't explicitly recorded in executions in this fixture setup, 
    # but the Tool MUST be there because Agent activated the context.
    assert any("TOOL:sync_tool" in k for k in reg.executions)

# ==========================================
# 2. ASYNC -> ASYNC
# ==========================================

@pytest.mark.asyncio
async def test_exec_async_agent_async_tool(instrumentation_env):
    """Modern Scenario: Async Agent calls Async Tool (await chain)."""
    Agent = instrumentation_env["AsyncAgent"]
    Tool = instrumentation_env["AsyncTool"]
    reg = instrumentation_env["registry"]

    agent = Agent()
    tool = Tool()

    # Async Execution
    res = await agent.ainvoke("test", tool)

    assert res == "async_result:test"
    # Context must have survived the await
    assert any("TOOL:async_tool" in k for k in reg.executions)

# ==========================================
# 3. SYNC GENERATOR (Streaming)
# ==========================================

def test_exec_sync_generator_lifecycle():
    """Scenario: Sync Generator (Streaming). Context must stay active between yields."""
    ctx = AgentContextManager()
    strategy = SyncGenContextWrapper()

    # Simulate a streaming function
    def stream_logic(self, x):
        yield "start"
        # Check context inside generator
        assert ctx.is_active() is True
        yield "end"

    # Wrap it
    wrapped = strategy.wrap(stream_logic, ctx)

    # Execute
    gen = wrapped(None, 1)
    
    # Verify
    assert ctx.is_active() is False
    next(gen) # start
    assert ctx.is_active() is False # Outside it's false
    next(gen) # end (inner assertion runs here)