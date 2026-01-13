"""Tests for Async Generator Context Preservation.

Ensures that the Context Manager remains active during asynchronous streaming (yield).
"""

import asyncio

import pytest

from agent_cover.context import AgentContextManager
from agent_cover.instrumentation.strategies import AsyncGenContextWrapper

# ==========================================
# 1. ASYNC GENERATOR LIFECYCLE
# ==========================================

@pytest.mark.asyncio
async def test_async_generator_maintains_context():
    """Verifies that the context remains active during streaming steps."""
    ctx = AgentContextManager()
    strategy = AsyncGenContextWrapper()
    
    # Simulate an 'astream' method of an agent
    async def fake_agent_stream(instance, inputs):
        # 1. Initial Yield
        assert ctx.is_active() is True 
        yield "token1"
        
        # 2. Pause (Simulate LLM latency)
        await asyncio.sleep(0.01)
        
        # 3. Post-await verification (Context must not be lost)
        assert ctx.is_active() is True
        yield "token2"

    # Wrap
    wrapped_stream = strategy.wrap(fake_agent_stream, ctx)
    
    # Execution
    assert ctx.is_active() is False # Must be inactive outside
    
    async for token in wrapped_stream(None, "input"):
        pass # Consume the stream
        
    assert ctx.is_active() is False # Must turn off at the end