"""Tests for Generator Interruption (Clean Cleanup).

Verifies that if a generator (Streaming Agent) is closed prematurely 
(e.g., client disconnects), the context is still reset correctly.
"""

from agent_cover.context import AgentContextManager
from agent_cover.instrumentation.strategies import SyncGenContextWrapper

# ==========================================
# 1. GENERATOR CLOSE SCENARIO
# ==========================================

def test_sync_generator_cleanup_on_close():
    """Scenario: User consumes 1 token from stream, then closes connection.
    
    The `GeneratorExit` exception is raised inside the generator. 
    The wrapper must catch this (or use finally) to reset the context.
    """
    ctx = AgentContextManager()
    strategy = SyncGenContextWrapper()

    # Simulate Agent Stream
    def stream_tokens(instance, input_str):
        yield "token_1"
        # Context should be active here
        assert ctx.is_active() is True
        yield "token_2"
        yield "token_3"

    # Wrap
    wrapped_stream = strategy.wrap(stream_tokens, ctx)
    
    # Start Generator
    gen = wrapped_stream(None, "hi")
    
    # 1. Consume first token -> Activates Context -> Yields -> Deactivates Context
    val = next(gen)
    assert val == "token_1"
    assert ctx.is_active() is False # Outside it is false
    
    # 2. Simulate Client Disconnect (Close generator)
    # This throws GeneratorExit inside the generator function
    gen.close()
    
    # 3. Verify Context is NOT stuck in Active state
    # If the wrapper didn't handle exceptions/finally blocks correctly during the close,
    # the internal state might leak.
    assert ctx.is_active() is False