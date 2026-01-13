"""# Strategy Tests.

**Scope:** Execution Context Wrappers.
**Target Module:** `agent_cover.instrumentation.strategies`

## 🎯 Goal
Verify that the `AgentContextManager` state (active/inactive) is correctly 
maintained across different Python execution models: Sync, Async, and Generators.

## 🧪 What we test
1.  **Sync Wrapper:** Basic enter/exit context.
2.  **Async Wrapper:** Context maintenance across `await` points.
3.  **Generator Wrappers:** Context active *only* during yield (Sync & Async).
4.  **Error Handling:** Context reset even if the user code raises Exceptions.
"""

import asyncio

import pytest

from agent_cover.context import AgentContextManager
from agent_cover.instrumentation.strategies import (
    AsyncContextWrapper,
    AsyncGenContextWrapper,
    SyncContextWrapper,
    SyncGenContextWrapper,
)

# ==========================================
# 1. SYNC & ASYNC FUNCTIONS
# ==========================================

def test_sync_strategy_lifecycle():
    """Verifies context is active only during synchronous execution."""
    ctx = AgentContextManager()
    strategy = SyncContextWrapper()

    def worker(instance):
        return ctx.is_active() # Should be True here

    wrapped = strategy.wrap(worker, ctx)
    
    assert ctx.is_active() is False
    assert wrapped(None) is True
    assert ctx.is_active() is False

@pytest.mark.asyncio
async def test_async_strategy_lifecycle():
    """Verifies context is maintained across await points."""
    ctx = AgentContextManager()
    strategy = AsyncContextWrapper()

    async def worker(instance):
        await asyncio.sleep(0.001) # Switch context
        return ctx.is_active()

    wrapped = strategy.wrap(worker, ctx)
    
    assert ctx.is_active() is False
    assert await wrapped(None) is True
    assert ctx.is_active() is False

@pytest.mark.asyncio
async def test_async_strategy_exception_safety():
    """CRITICAL: If agent code crashes, context must reset."""
    ctx = AgentContextManager()
    strategy = AsyncContextWrapper()

    async def crashing_worker(instance):
        raise ValueError("Boom")

    wrapped = strategy.wrap(crashing_worker, ctx)

    with pytest.raises(ValueError):
        await wrapped(None)
    
    assert ctx.is_active() is False

# ==========================================
# 2. SYNC GENERATORS (Streaming)
# ==========================================

def test_sync_generator_lifecycle():
    """Verifies context is active during each yield execution."""
    ctx = AgentContextManager()
    strategy = SyncGenContextWrapper()

    def generator_func(instance):
        assert ctx.is_active() is True
        yield 1
        assert ctx.is_active() is True
        yield 2

    wrapped = strategy.wrap(generator_func, ctx)
    gen = wrapped(None)

    # Outside generator: Inactive
    assert ctx.is_active() is False
    
    # Step inside:
    next(gen) # Assertions inside generator run now
    
    # Back outside: Inactive
    assert ctx.is_active() is False
    
    next(gen)

def test_sync_generator_break_safety():
    """Verifies cleanup if iteration stops early (garbage collection)."""
    ctx = AgentContextManager()
    strategy = SyncGenContextWrapper()

    def generator_func(instance):
        yield 1
        yield 2

    wrapped = strategy.wrap(generator_func, ctx)
    gen = wrapped(None)
    
    next(gen) # Consume 1
    gen.close() # Simulate explicit close or GC
    
    assert ctx.is_active() is False

# ==========================================
# 3. ASYNC GENERATORS (Async Streaming)
# ==========================================

@pytest.mark.asyncio
async def test_async_generator_lifecycle():
    """Verifies context in `async for` loops."""
    ctx = AgentContextManager()
    strategy = AsyncGenContextWrapper()

    async def async_gen(instance):
        assert ctx.is_active() is True
        yield "chunk"
        await asyncio.sleep(0.001)
        assert ctx.is_active() is True

    wrapped = strategy.wrap(async_gen, ctx)
    
    async for _ in wrapped(None):
        # Inside the caller loop, technically the generator is suspended, 
        # so context behavior depends on impl. Usually we care about INSIDE the generator.
        pass
        
    assert ctx.is_active() is False

@pytest.mark.asyncio
async def test_async_generator_exception_safety():
    """Verifies context reset if async generator raises Error."""
    ctx = AgentContextManager()
    strategy = AsyncGenContextWrapper()

    async def broken_gen(instance):
        yield "ok"
        raise RuntimeError("Stream broken")

    wrapped = strategy.wrap(broken_gen, ctx)
    gen = wrapped(None)

    await gen.__anext__() # First ok

    with pytest.raises(RuntimeError):
        await gen.__anext__()
        
    assert ctx.is_active() is False