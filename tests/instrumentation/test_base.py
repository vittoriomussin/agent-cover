"""# Base Mechanism Tests.

**Scope:** Patching Safety, Idempotency, and Abstract Base Instrumentor.
**Target Module:** `agent_cover.instrumentation.base`

## 🎯 Goal
Verify that the core patching engine modifies Python objects safely, prevents
double-patching (idempotency), and respects version constraints.

## 🧪 What we test
1.  **Patch Manager:** Apply, Restore, and Idempotency logic.
2.  **Safety:** Handling missing attributes without crashing.
3.  **BaseInstrumentor:** Logic for version checking (`min_version`/`max_version`).
"""

from importlib.metadata import PackageNotFoundError
from unittest.mock import patch

import pytest

from agent_cover.instrumentation.base import (
    BaseInstrumentor,
    DefaultPatchManager,
    DefaultVersionChecker,
    MockVersionChecker,
    TargetConfig,
)

# ==========================================
# 1. TEST FIXTURES & DUMMIES
# ==========================================

class DummyTarget:
    """A dummy class to simulate a third-party library object."""
    def method(self): #noqa: D102
        return "original"

def wrapper_factory(original):
    """Creates a simple wrapper closure."""
    def wrapper(*args, **kwargs):
        return "wrapped_" + original(*args, **kwargs)
    return wrapper

# ==========================================
# 2. PATCH MANAGER (SAFETY & IDEMPOTENCY)
# ==========================================

def test_patch_manager_lifecycle():
    """Verifies the full lifecycle: Apply Patch -> Verify -> Restore Patch -> Verify."""
    manager = DefaultPatchManager()
    target = DummyTarget()
    
    # 1. Initial State
    assert target.method() == "original"
    assert not hasattr(target.method, "_ac_patched")

    # 2. Apply Patch
    wrapper = wrapper_factory(target.method)
    original_ref = manager.apply_patch(target, "method", wrapper)
    
    # Assertions
    assert target.method() == "wrapped_original"
    assert getattr(target.method, "_ac_patched") is True
    assert original_ref() == "original"  # Ensure returned ref is clean

    # 3. Restore Patch
    manager.restore_patch(target, "method", original_ref)
    
    # Assertions
    assert target.method() == "original"
    assert not hasattr(target.method, "_ac_patched")

def test_patch_manager_idempotency():
    """CRITICAL: Prevents 'Wrapper Hell'.
    
    Calling apply_patch twice on the same method should NOT apply the wrapper a second time.
    """
    manager = DefaultPatchManager()
    target = DummyTarget()
    
    wrapper1 = wrapper_factory(target.method)
    
    # First application
    manager.apply_patch(target, "method", wrapper1)
    current_method = target.method
    
    # Second application attempt
    wrapper2 = wrapper_factory(target.method) 
    manager.apply_patch(target, "method", wrapper2)
    
    # Verification: The active method must still be the FIRST wrapper
    assert target.method == current_method
    assert target.method() == "wrapped_original" # Not "wrapped_wrapped_original"

def test_patch_manager_missing_attribute_safety():
    """Ensure the manager raises AttributeError if the target method doesn't exist.

    (The safety check is usually done in BaseInstrumentor, not PatchManager directly).
    """
    manager = DefaultPatchManager()
    target = DummyTarget()
    
    with pytest.raises(AttributeError):
        manager.apply_patch(target, "non_existent_method", lambda: None)

# ==========================================
# 3. VERSION CHECKER STRATEGIES
# ==========================================

def test_version_checker_installed():
    """Verifies retrieval of installed package versions."""
    checker = DefaultVersionChecker()
    
    with patch("importlib.metadata.version", return_value="1.2.3"):
        ver = checker.get_version("fake-pkg")
        assert ver == "1.2.3"

def test_version_checker_missing():
    """Verifies handling of uninstalled packages."""
    checker = DefaultVersionChecker()
    
    with patch("importlib.metadata.version", side_effect=PackageNotFoundError):
        ver = checker.get_version("ghost-pkg")
        assert ver is None

# ==========================================
# 4. BASE INSTRUMENTOR LOGIC
# ==========================================

class ConcreteInstrumentor(BaseInstrumentor):
    """Concrete implementation for testing abstract BaseInstrumentor."""
    def instrument(self): pass #noqa: D102

def test_instrumentor_version_constraints():
    """Verifies the logic deciding whether to instrument based on min/max versions."""
    # Setup: Map specific packages to versions
    version_map = {
        "pkg_ok": "1.5.0",
        "pkg_old": "0.5.0",
        "pkg_future": "2.0.0"
    }
    # Use the MockVersionChecker provided by the library instead of MagicMock
    # to ensure it satisfies isinstance(x, VersionChecker)
    mock_checker = MockVersionChecker(version_map)
    
    inst = ConcreteInstrumentor(version_checker=mock_checker)

    # Case 1: No constraints -> True
    t1 = TargetConfig(module="pkg_ok.mod", class_name="C")
    assert inst._should_instrument(t1) is True

    # Case 2: Min version Satisfied (1.0 <= 1.5) -> True
    t2 = TargetConfig(module="pkg_ok.mod", class_name="C", min_version="1.0.0")
    assert inst._should_instrument(t2) is True

    # Case 3: Min version Failed (1.0 > 0.5) -> False
    t3 = TargetConfig(module="pkg_old.mod", class_name="C", min_version="1.0.0")
    assert inst._should_instrument(t3) is False

    # Case 4: Max version Satisfied (1.5 < 2.0) -> True
    t4 = TargetConfig(module="pkg_ok.mod", class_name="C", max_version="2.0.0")
    assert inst._should_instrument(t4) is True

    # Case 5: Max version Failed (2.0 >= 2.0) -> False (Exclusive upper bound behavior)
    t5 = TargetConfig(module="pkg_future.mod", class_name="C", max_version="2.0.0")
    assert inst._should_instrument(t5) is False

def test_instrumentor_safe_patch_method():
    """Verifies that _safe_patch handles the PatchManager interaction and silently ignores missing methods (Feature, not bug)."""
    inst = ConcreteInstrumentor()
    target = DummyTarget()
    
    # 1. Successful Patch
    wrapper = wrapper_factory(target.method)
    inst._safe_patch(target, "method", wrapper)
    assert target.method() == "wrapped_original"
    
    # 2. Missing Method (Should not crash)
    try:
        inst._safe_patch(target, "ghost_method", wrapper)
    except Exception as e:
        pytest.fail(f"Safe patch raised exception on missing method: {e}")

def test_instrumentor_uninstrument_flow():
    """Verifies that uninstrument() restores all patched methods."""
    inst = ConcreteInstrumentor()
    target = DummyTarget()
    
    inst._safe_patch(target, "method", wrapper_factory(target.method))
    inst.is_instrumented = True 
    
    # Action
    inst.uninstrument()
    
    # Assertions
    assert target.method() == "original"
    assert inst.is_instrumented is False
    assert len(inst.original_methods) == 0