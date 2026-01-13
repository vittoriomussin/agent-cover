"""# Manager Lifecycle Tests.

**Scope:** Orchestration of the instrumentation session.
**Target Module:** `agent_cover.manager.AgentCoverage`

## 🎯 Goal
Verify that the Manager correctly initializes components, starts the instrumentation
process (calling factory methods), and handles the teardown (stop) safely.

## 🧪 What we test
1.  **Initialization:** Default vs Injected components.
2.  **Start Lifecycle:** Invocation of `instrument_all` and state flags.
3.  **Stop Lifecycle:** Clean uninstrumentation.
4.  **Dependency Injection:** Ensure test mocks are propagated to low-level components.
"""

from unittest.mock import MagicMock, patch

from agent_cover.manager import AgentCoverage
from agent_cover.registry import AgentRegistry

# ==========================================
# 1. INITIALIZATION & DI
# ==========================================

def test_manager_init_defaults(): #noqa: D103
    mgr = AgentCoverage()
    assert isinstance(mgr.registry, AgentRegistry)
    assert mgr._is_active is False

def test_manager_init_injection(): #noqa: D103
    mock_reg = MagicMock()
    mgr = AgentCoverage(registry=mock_reg)
    assert mgr.registry is mock_reg

# ==========================================
# 2. START / STOP LIFECYCLE
# ==========================================

@patch("agent_cover.manager.instrument_all")
def test_manager_start_stop_flow(mock_instrument_all):
    """Verifies the standard start -> active -> stop -> inactive flow."""
    # Setup mocks
    mock_inst = MagicMock()
    mock_instrument_all.return_value = [mock_inst]
    
    mgr = AgentCoverage()
    
    # 1. Start
    mgr.start()
    assert mgr._is_active is True
    assert mgr.instrumentors == [mock_inst]
    mock_instrument_all.assert_called_once()
    
    # 2. Stop
    mgr.stop()
    assert mgr._is_active is False
    assert mgr.instrumentors == []
    mock_inst.uninstrument.assert_called_once()

@patch("agent_cover.manager.instrument_all")
def test_manager_idempotency(mock_instrument_all):
    """Verifies that calling start() twice doesn't re-instrument."""
    mgr = AgentCoverage()
    mgr.start()
    mgr.start() # Second call
    
    assert mock_instrument_all.call_count == 1

def test_manager_context_manager_protocol():
    """Verifies 'with AgentCoverage() as cov:' usage."""
    with patch("agent_cover.manager.instrument_all"):
        with AgentCoverage() as cov:
            assert cov._is_active is True
        # Should be closed automatically
        assert cov._is_active is False

# ==========================================
# 3. ADVANCED DEPENDENCY INJECTION
# ==========================================

@patch("agent_cover.manager.instrument_all")
def test_manager_propagates_di_params(mock_instrument_all):
    """CRITICAL: Ensures test hooks (stack_walker, module_iterator) passed to manager.start() make it all the way to instrument_all()."""
    mgr = AgentCoverage()
    fake_importer = MagicMock()
    fake_walker = MagicMock()
    
    mgr.start(importer_func=fake_importer, stack_walker=fake_walker)
    
    _, kwargs = mock_instrument_all.call_args
    assert kwargs['importer_func'] == fake_importer
    assert kwargs['stack_walker'] == fake_walker