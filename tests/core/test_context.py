"""Tests for the Context Management module.

This module verifies the behavior of `agent_cover.context`, specifically focusing on:
1.  **Lifecycle**: Activation and Reset mechanisms.
2.  **Asyncio Isolation**: Ensuring tasks do not leak context state to each other.
3.  **Threading Isolation**: Ensuring OS threads do not pollute each other.
4.  **Generators**: Verifying context persists across `yield` (critical for LLM streaming).
5.  **Global Singleton**: Verifying the backward compatibility helpers.

Usage:
    pytest tests/test_context.py
"""

import asyncio
import contextvars
import threading

import pytest

from agent_cover.context import (
    AgentContextManager,
    _global_context_manager,
    get_global_context_manager,
    is_in_agent_context,
    reset_agent_context,
    set_agent_context,
)

# ==========================================
# 1. SYNCHRONOUS LIFECYCLE TESTS
# ==========================================

def test_context_lifecycle_sync():
    """Verifies the basic synchronous lifecycle: Default -> Active -> Reset -> Default.

    This ensures that the manager correctly toggles the internal ContextVar state
    and returns a valid token for restoration.
    """
    mgr = AgentContextManager()

    # 1. Initial State (Default is False)
    assert mgr.is_active() is False

    # 2. Activation
    token = mgr.set_active(True)
    assert mgr.is_active() is True
    assert isinstance(token, contextvars.Token)

    # 3. Reset (Restoration)
    mgr.reset(token)
    assert mgr.is_active() is False


def test_context_nested_calls():
    """Verifies that reset restores the *previous* state, managing nested calls correctly.

    Scenario simulated:
    1. Agent starts (Active=True)
    2. Tool starts (Sets Active=False explicitly, e.g., to pause tracking)
    3. Tool finishes (Restores Active=True)
    4. Agent finishes (Restores Active=False)
    """
    mgr = AgentContextManager()

    # Level 0: Global scope
    assert mgr.is_active() is False

    # Level 1: Enter Agent Context
    token1 = mgr.set_active(True)
    assert mgr.is_active() is True

    # Level 2: Enter Nested Scope (e.g., explicitly disabling coverage)
    token2 = mgr.set_active(False)
    assert mgr.is_active() is False

    # Level 2: Exit Nested Scope
    mgr.reset(token2)
    # Should restore the state of Level 1
    assert mgr.is_active() is True

    # Level 1: Exit Agent Context
    mgr.reset(token1)
    # Should restore the state of Level 0
    assert mgr.is_active() is False


def test_double_reset_error_handling():
    """Verifies validation logic when reusing tokens.

    contextvars.ContextVar.reset raises a RuntimeError (not ValueError)
    if the token has already been used. This ensures robust error handling.
    """
    mgr = AgentContextManager()
    token = mgr.set_active(True)

    # First reset is fine
    mgr.reset(token)
    assert mgr.is_active() is False

    # Second reset with SAME token should fail with RuntimeError
    # The message usually contains "... has already been used once"
    with pytest.raises(RuntimeError, match="has already been used"):
        mgr.reset(token)


# ==========================================
# 2. ASYNCHRONOUS ISOLATION TESTS
# ==========================================

@pytest.mark.asyncio
async def test_context_async_isolation():
    """CRITICAL: Verifies that two parallel asyncio tasks do not share state.

    If `contextvars` are not working correctly, Task 2 might see 'True'
    because Task 1 set it. This test ensures strict isolation between
    concurrent execution flows (e.g., multiple agents running in parallel).
    """
    mgr = AgentContextManager()

    # Events to synchronize the specific sequence of execution
    task1_active = asyncio.Event()
    task2_check_complete = asyncio.Event()

    async def task_activator():
        """Sets context to TRUE and waits."""
        token = mgr.set_active(True)
        assert mgr.is_active() is True

        # Signal Task 2 that we are active
        task1_active.set()

        # Wait for Task 2 to perform its check while we are still active
        await task2_check_complete.wait()

        # Verify state is still preserved before exiting
        assert mgr.is_active() is True
        mgr.reset(token)

    async def task_observer():
        """Should see FALSE even if task_activator is currently Active."""
        # Wait for Task 1 to activate the context in its own scope
        await task1_active.wait()

        # CRITICAL CHECK: In this separate task/context, it must be False
        assert mgr.is_active() is False

        # Allow Task 1 to finish
        task2_check_complete.set()

    # Run tasks concurrently
    await asyncio.gather(task_activator(), task_observer())


@pytest.mark.asyncio
async def test_context_inheritance_and_divergence():
    """Verifies `contextvars` inheritance rules.

    1. A child task inherits the context of the parent at creation time.
    2. Changes in the child task do NOT affect the parent (Copy-on-Write behavior).
    """
    mgr = AgentContextManager()

    # Parent sets Active
    token = mgr.set_active(True)

    async def child_task():
        # Check Inheritance: Should be True because parent was True when created
        assert mgr.is_active() is True

        # Change state in Child
        child_token = mgr.set_active(False)
        assert mgr.is_active() is False
        return child_token

    # Spawn child
    await asyncio.create_task(child_task())

    # Check Parent Isolation: Parent should STILL be True, unaffected by child setting False
    assert mgr.is_active() is True

    mgr.reset(token)


# ==========================================
# 3. GLOBAL SINGLETON & HELPERS TESTS
# ==========================================

def test_get_global_singleton():
    """Verifies that the accessor returns the specific singleton instance."""
    mgr = get_global_context_manager()
    assert isinstance(mgr, AgentContextManager)
    assert mgr is _global_context_manager


def test_global_helper_functions():
    """Verifies that the module-level helper functions correctly delegate to the global singleton instance.

    Covers: set_agent_context, is_in_agent_context, reset_agent_context.
    """
    # 0. Ensure global state is clean before test
    # (Since it's global, previous tests might have affected it if they leaked)
    if _global_context_manager.is_active():
        # Force reset if dirty (though logical tests should handle cleanup)
        pass 
        
    current_token = _global_context_manager.set_active(False)
    _global_context_manager.reset(current_token)

    assert is_in_agent_context() is False

    # 1. Set Active via helper
    token = set_agent_context(True)

    # 2. Verify via helper and direct singleton access
    assert is_in_agent_context() is True
    assert _global_context_manager.is_active() is True

    # 3. Reset via helper
    reset_agent_context(token)

    # 4. Verify inactive
    assert is_in_agent_context() is False


# ==========================================
# 4. THREADING & GENERATOR EDGE CASES
# ==========================================

def test_context_threading_isolation():
    """Verifies isolation between OS Threads.

    ContextVars should be thread-local (mostly). Setting the context in a sub-thread
    should not affect the main thread, and vice-versa.
    """
    mgr = AgentContextManager()

    # 1. Main thread starts clean
    assert mgr.is_active() is False

    # Variable to capture result from thread
    thread_result = {"is_active": None, "was_active_after_set": None}

    def thread_target():
        # Sub-thread should see default (False)
        thread_result["is_active"] = mgr.is_active()

        # Sub-thread activates context
        mgr.set_active(True)
        thread_result["was_active_after_set"] = mgr.is_active()

        # We purposely do NOT reset here to see if it leaks to main thread
        # (Garbage collection of thread cleans up, but we check instantaneous state)

    t = threading.Thread(target=thread_target)
    t.start()
    t.join()

    # 2. Check Sub-thread results
    assert thread_result["is_active"] is False  # Isolation check
    assert thread_result["was_active_after_set"] is True

    # 3. Check Main thread (should remain unaffected/False)
    assert mgr.is_active() is False


def test_context_persistence_in_generators():
    """Verifies that context persists across generator yields.

    This is crucial for **Streaming Responses** (LLM streaming).
    The context must remain Active every time the generator resumes execution.
    """
    mgr = AgentContextManager()

    def streaming_generator():
        # Should be active here
        yield mgr.is_active()
        # And should still be active here (after re-entry)
        yield mgr.is_active()

    # Activate context outside
    token = mgr.set_active(True)

    try:
        gen = streaming_generator()

        # First yield
        assert next(gen) is True

        # Second yield (re-entry)
        assert next(gen) is True

    finally:
        mgr.reset(token)


# ==========================================
# 5. EXECUTOR & ADVANCED ISOLATION
# ==========================================

@pytest.mark.asyncio
async def test_asyncio_run_in_executor_propagation():
    """Verifies context propagation to ThreadPoolExecutor via asyncio using explicit context copy.

    Explanation:
        ContextVars are technically thread-local in implementation but managed per-task in AsyncIO.
        When offloading to a thread pool via `run_in_executor`, Python does NOT automatically
        copy the context variables into the new thread (unlike asyncio Tasks).

        To make it work, the developer (or the library wrapper) must explicitly copy the context.
        This test verifies that IF the context is copied correctly, the AgentContextManager
        state is preserved in the thread.
    """
    mgr = AgentContextManager()

    def check_in_thread():
        # This runs in a separate thread.
        # It will only see True if called via ctx.run()
        return mgr.is_active()

    # 1. Activate in main async task
    token = mgr.set_active(True)

    # 2. Capture the current context
    ctx = contextvars.copy_context()

    # 3. Offload to thread pool, running the check INSIDE the captured context
    loop = asyncio.get_running_loop()

    # We pass ctx.run as the callable, and check_in_thread as the argument to ctx.run
    result = await loop.run_in_executor(None, ctx.run, check_in_thread)

    assert result is True, "Context failed to propagate (did you forget ctx.run?)"

    mgr.reset(token)


def test_multiple_managers_independence():
    """Verifies that two separate AgentContextManager instances do not interfere.

    Even though they might use the same string name for the ContextVar
    ("agent_context"), ContextVars are identified by object identity, not name.
    This ensures that if you have two different tracking sessions, they don't collision.
    """
    mgr1 = AgentContextManager()
    mgr2 = AgentContextManager()

    # Activate Manager 1
    token1 = mgr1.set_active(True)

    # Manager 1 should be active
    assert mgr1.is_active() is True

    # Manager 2 should remain inactive (Isolation Check)
    assert mgr2.is_active() is False

    # Activate Manager 2
    token2 = mgr2.set_active(True)
    assert mgr2.is_active() is True

    # Reset Manager 1
    mgr1.reset(token1)
    assert mgr1.is_active() is False
    assert mgr2.is_active() is True  # Manager 2 still active

    mgr2.reset(token2)


def test_manual_context_copy_execution():
    """Verifies behavior when manually copying context (contextvars.copy_context).

    Some frameworks (like LangChain or Starlette) might manually copy the context
    to run functions in isolation. We verify that our state survives the copy.
    """
    mgr = AgentContextManager()
    token = mgr.set_active(True)

    def target_function():
        return mgr.is_active()

    # Create a snapshot of the current context
    ctx = contextvars.copy_context()

    # Run the function inside that snapshot
    result = ctx.run(target_function)

    assert result is True
    mgr.reset(token)