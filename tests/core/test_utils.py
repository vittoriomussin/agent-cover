"""Unit tests for the `agent_cover.utils` module.

This module validates the low-level utility functions that form the backbone of the
instrumentation logic. It focuses on ensuring robustness and testability for:

1.  **Time Providers**: Verifying that time-dependent functions allow dependency injection
    for deterministic testing.
2.  **Safe Decorators**: Ensuring `safe_wraps` provides resilience against incomplete
    Mock objects (common in user tests) while preserving function metadata.
3.  **Internal Filtering**: Testing the logic that distinguishes between library code
    (internal frames) and user code (external frames).
4.  **Stack Inspection**: Verifying the complex logic of walking the call stack to
    resolve the exact definition location (file and line) of prompts and tools,
    including interaction with the Registry for instruction caching.
"""

from unittest.mock import MagicMock

from agent_cover.registry import AgentRegistry
from agent_cover.utils import (
    _default_internal_filter,
    _default_time_provider,
    format_iso_time,
    get_definition_location,
    get_timestamp,
    safe_wraps,
)

# ==========================================
# 1. TIME UTILITIES TESTS
# ==========================================

def test_default_time_provider():
    """Verifies that the default time provider returns a float (current timestamp)."""
    ts = _default_time_provider()
    assert isinstance(ts, float)
    assert ts > 0

def test_get_timestamp_mocked():
    """Verifies that the timestamp provider is injectable for deterministic testing."""
    fake_time = 1600000000.0
    ts = get_timestamp(provider=lambda: fake_time)
    assert ts == fake_time

def test_get_timestamp_default():
    """Verifies that get_timestamp uses the system time if no provider is injected."""
    ts = get_timestamp()
    assert isinstance(ts, float)

def test_format_iso_time_explicit():
    """Verifies ISO 8601 formatting with a specific timestamp."""
    # Fixed time: approx 2020-09-13
    ts = 1600000000.0
    iso = format_iso_time(ts)
    assert "2020-" in iso
    assert "T" in iso
    # Basic ISO format check (YYYY-MM-DD)
    assert iso.startswith("2020-09-13")

def test_format_iso_time_default():
    """Verifies ISO 8601 formatting when using the current system time (default)."""
    iso = format_iso_time()
    assert "T" in iso
    assert isinstance(iso, str)


# ==========================================
# 2. SAFE WRAPS TESTS (Decorator Resilience)
# ==========================================

def test_safe_wraps_standard_function():
    """Verifies that safe_wraps behaves like functools.wraps for standard functions, preserving metadata (__name__, __doc__)."""
    def original_func():
        """Original Docstring."""
        return "foo"
    
    @safe_wraps(original_func)
    def wrapper():
        return original_func()
    
    assert wrapper.__name__ == "original_func"
    assert wrapper.__doc__ == "Original Docstring."
    assert wrapper() == "foo"

def test_safe_wraps_incomplete_mock():
    """CRITICAL: Verifies that safe_wraps does NOT crash if the wrapped object is an incomplete Mock or object missing standard attributes (e.g. __name__)."""
    class BrokenObject:
        """An object that might raise errors on attribute access."""
        def __getattribute__(self, item):
            if item in ["__name__", "__module__"]:
                raise AttributeError("Missing attribute")
            return object.__getattribute__(self, item)
        
        def __call__(self):
            return "called"
    
    broken = BrokenObject()
    
    # This would crash with standard functools.wraps
    @safe_wraps(broken)
    def wrapper():
        return broken()
    
    # Verify fallback behavior
    assert wrapper.__name__ == "mock_wrapper" 
    assert wrapper() == "called"


# ==========================================
# 3. INTERNAL FILTER TESTS
# ==========================================

def test_internal_filter_logic():
    """Verifies the logic that distinguishes 'library code' from 'user code'."""
    lib_path = "/usr/lib/python/agent_cover"
    
    # Case 1: File matches the library path -> True
    assert _default_internal_filter("/usr/lib/python/agent_cover/manager.py", lib_path) is True
    
    # Case 2: File is in site-packages -> True
    assert _default_internal_filter("/env/lib/site-packages/requests/api.py", lib_path) is True
    
    # Case 3: File is in _pytest cache/internal -> True
    assert _default_internal_filter("/tmp/_pytest/runner.py", lib_path) is True

    # Case 4: File is a pseudo-file (<string>, <stdin>) -> True
    assert _default_internal_filter("<string>", lib_path) is True
    
    # Case 5: User code -> False
    assert _default_internal_filter("/app/my_agent.py", lib_path) is False


# ==========================================
# 4. DEFINITION LOCATION (Stack Walking)
# ==========================================

class MockCode:
    """Helper to mock the code object of a frame."""
    def __init__(self, filename): #noqa: D107
        self.co_filename = filename

class MockFrame:
    """Helper to simulate a Python stack frame."""
    def __init__(self, filename, lineno, lasti=0, globals_dict=None): #noqa: D107
        self.f_code = MockCode(filename)
        self.f_lineno = lineno
        self.f_lasti = lasti
        self.f_globals = globals_dict or {}

def test_get_definition_location_finds_user_frame():
    """Verifies that the function traverses the stack, skips internal frames, and returns the first valid user frame."""
    root = "/app"
    lib = "/app/agent_cover"
    
    # Simulated Stack (ordered: [Wrapper, Patcher, UserCode, Main])
    # Note: stack_walker usually yields from current back to oldest.
    frames = [
        MockFrame(f"{lib}/wrapper.py", 10),     # Internal
        MockFrame(f"{lib}/patcher.py", 20),     # Internal
        MockFrame(f"{root}/my_agent.py", 99),   # USER TARGET
        MockFrame(f"{root}/main.py", 1)         # Outside scope
    ]
    
    # Mock the internal filter to detect the 'lib' path
    def mock_filter(fname, lib_p):
        return fname.startswith(lib)

    location = get_definition_location(
        root_path=root,
        internal_filter=mock_filter,
        stack_walker=lambda start: frames
    )
    
    # Should return the first user frame found
    assert "my_agent.py:99" in location

def test_get_definition_location_all_internal():
    """Verifies behavior when the entire stack is considered internal.

    Should return a fallback 'unknown'.
    """
    lib = "/lib"
    frames = [MockFrame(f"{lib}/internal.py", 1)]
    
    location = get_definition_location(
        root_path="/app",
        internal_filter=lambda f, l: True, # Filter EVERYTHING #noqa: E741
        stack_walker=lambda s: frames
    )
    
    assert location == "unknown:0"

def test_get_definition_location_broken_frames():
    """Verifies resilience against frames missing standard attributes (e.g. f_code)."""
    # Frame missing f_code entirely
    broken_frame = MagicMock()
    del broken_frame.f_code 
    # Also missing direct filename attribute
    if hasattr(broken_frame, "filename"):
        del broken_frame.filename
    
    valid_frame = MockFrame("/app/valid.py", 10)
    
    location = get_definition_location(
        root_path="/app",
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [broken_frame, valid_frame]
    )
    
    assert "valid.py:10" in location

def test_get_definition_location_registry_logic():
    """Verifies the interaction with the AgentRegistry.
    
    Logic tested:
    1. First encounter of a line: returns "file:line"
    2. Different instruction (lasti) on SAME line: returns "file:line#2" (loop handling)
    3. Same instruction (lasti) on SAME line: returns "file:line" (caching)
    """
    registry = AgentRegistry()
    filename = "/app/loop.py"
    lineno = 50
    
    # Frame 1: Instruction 0
    frame_a = MockFrame(filename, lineno, lasti=0)
    # Frame 2: Same line, different instruction (e.g. inside a loop)
    frame_b = MockFrame(filename, lineno, lasti=2)
    
    # 1. First Call (Frame A)
    loc_a = get_definition_location(
        registry=registry,
        root_path="/app",
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [frame_a]
    )
    assert loc_a == f"{filename}:{lineno}"
    assert registry.counters[f"{filename}:{lineno}"] == 1
    
    # 2. Second Call (Frame B - New Instruction)
    loc_b = get_definition_location(
        registry=registry,
        root_path="/app",
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [frame_b]
    )
    # Should append counter because it's a new instruction on the same line
    assert loc_b == f"{filename}:{lineno}#2"
    assert registry.counters[f"{filename}:{lineno}"] == 2
    
    # 3. Third Call (Frame A again - Cached Instruction)
    loc_a_again = get_definition_location(
        registry=registry,
        root_path="/app",
        internal_filter=lambda f, l: False, #noqa: E741
        stack_walker=lambda s: [frame_a]
    )
    # Should return the cached ID for instruction 0
    assert loc_a_again == loc_a 
    # Counter should NOT increment
    assert registry.counters[f"{filename}:{lineno}"] == 2