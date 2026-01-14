"""Unit Tests for Tool Instrumentation Logic.

This module validates the `ToolInstrumentor` class using mocks.
It ensures that both class-based tools are patched correctly.
"""

import os
from unittest.mock import MagicMock

from agent_cover.instrumentation.tools.patcher import ToolInstrumentor

# ==========================================
# 1. Helpers
# ==========================================

class MockContextManager: #noqa: D101
    def is_active(self): return True# noqa: D102

class RealFakeTool: #noqa: D101
    name = "search_tool"
    def run(self, query): return f"searched: {query}" #noqa: D102

# ==========================================
# 2. Patching Tests
# ==========================================

def test_tool_instrumentation_applies_patch(clean_registry):
    """Verifies the patching mechanism on a class-based tool."""
    # 1. Setup Mock Environment
    fake_module = MagicMock()
    fake_module.FakeTool = RealFakeTool
    
    def mock_targets():
        return [{"module": "fake_module", "class_name": "FakeTool", "methods": ["run"]}]
    
    # 2. Setup Stack Walker (Mock location)
    cwd = os.getcwd()
    valid_mock_path = os.path.join(cwd, "my_agent_code.py")

    def mock_stack_walker(start_frame=None):
        frame = MagicMock()
        frame.f_code.co_filename = valid_mock_path
        frame.f_lineno = 10
        yield frame

    # 3. Instrument
    inst = ToolInstrumentor(
        registry=clean_registry,
        context_manager=MockContextManager(),
        targets_provider=mock_targets,
        module_iterator=lambda: {"fake_module": fake_module},
        stack_walker=mock_stack_walker
    )
    inst.instrument()
    
    # 4. Verify Mechanism
    assert getattr(RealFakeTool.run, "_ac_patched", False) is True
    
    # 5. Execute
    instance = RealFakeTool()
    result = instance.run("query")
    
    # 6. Assert
    assert result == "searched: query"
    expected_id = f"{valid_mock_path}:TOOL:search_tool"
    assert expected_id in clean_registry.executions


"""Robustness tests for Tool Patcher.

Targeting specific logic gaps in `src/agent_cover/instrumentation/tools/patcher.py`:
1. ID Resolution logic (_get_safe_tool_id) for unpatched or nameless tools.
2. Memory scanning (register_existing_tools) for pre-existing tool instances.
"""

import os
from unittest.mock import MagicMock

import pytest

from agent_cover.instrumentation.tools.patcher import ToolInstrumentor
from agent_cover.registry import AgentRegistry

# ==========================================
# 1. ID RESOLUTION LOGIC (Image 1)
# ==========================================

class UnpatchedTool:
    """A tool that has NO _ac_tool_id set."""
    pass

class CustomNameTool:
    """A tool that uses a custom attribute for its name."""
    def __init__(self):
        # FIX: Metadata deve essere un oggetto con attributi, NON un dizionario.
        # AgentCover usa getattr(), che non funziona sulle chiavi dei dizionari.
        class Metadata:
            id = "custom_search"
            
        self.metadata = Metadata()
        
    # Simulate configuration injection usually done by the patcher
    _ac_name_attr = "metadata.id"

def test_safe_id_returns_none_if_no_name():
    """Targets lines ~242-243: 'if not tool_name: return None'.
    
    Verifies that if a tool instance has no name attribute and wasn't patched,
    the method returns None gracefully instead of crashing.
    """
    inst = ToolInstrumentor()
    tool = UnpatchedTool()
    
    # Tool has no 'name' attr, and no '_ac_name_attr' config.
    # Logic falls back to getattr(..., "name") which fails/returns None via _get_nested_attr helper?
    # Actually _get_nested_attr swallows AttributeError.
    
    result = inst._get_safe_tool_id(tool)
    assert result is None

def test_safe_id_uses_configured_attribute():
    """Targets lines ~238-240: Fetching name from custom config.
    
    Verifies that if the class has `_ac_name_attr`, we use that to find the name.
    """
    inst = ToolInstrumentor()
    tool = CustomNameTool()
    
    # Should resolve 'metadata.id' -> 'custom_search'
    result = inst._get_safe_tool_id(tool)
    assert result == "TOOL:custom_search"


# ==========================================
# 2. MEMORY SCANNING LOGIC (Image 2)
# ==========================================

class ExistingTool:
    """A tool that exists in memory before instrumentation."""
    def invoke(self): pass

class ImmutableTool:
    """A tool that prevents setting new attributes (e.g. __slots__ or C-ext)."""
    __slots__ = ["name"] # Prevents setting _ac_tool_id
    def __init__(self): self.name = "cant_touch_this"
    def invoke(self): pass

def test_register_existing_tools_discovery():
    """Targets lines ~279-287: The core registration loop.
    
    We simulate a module in sys.modules that contains a valid Tool.
    The scanner must find it, generate an ID, and register it.
    """
    registry = AgentRegistry()
    
    # 1. Setup Mock Module
    # IMPORTANT: The file path must start with os.getcwd() to pass the filter (Line ~259)
    cwd = os.getcwd()
    mock_file = os.path.join(cwd, "my_legacy_script.py")
    
    mock_mod = MagicMock()
    mock_mod.__file__ = mock_file
    
    # 2. Add a tool instance to the module
    tool_instance = ExistingTool()
    tool_instance.name = "legacy_tool"
    
    # Vars() simulation
    mock_mod.my_global_tool = tool_instance
    
    # Inject into iterator
    module_map = {"my_app.legacy": mock_mod}
    
    # 3. Run Instrumentor logic directly
    inst = ToolInstrumentor(
        registry=registry, 
        module_iterator=lambda: module_map
    )
    
    # Trigger the scan manually
    inst.register_existing_tools()
    
    # 4. Verify Registration
    # Check if _ac_tool_id was injected
    assert hasattr(tool_instance, "_ac_tool_id")
    assert "TOOL:legacy_tool" in tool_instance._ac_tool_id
    
    # Check if it hit the registry
    expected_id = f"{mock_file}:TOOL:legacy_tool"
    assert expected_id in registry.definitions

def test_register_existing_tools_handles_immutable_objects():
    """Targets lines ~281-284: The try/except block when setting _ac_tool_id.
    
    If we find a tool but cannot modify it (e.g. slots), we should catch the exception
    and proceed with registration anyway (or skip depending on logic).
    Looking at code: it attempts setattr, catches Exception, THEN registers definition.
    So registration happens even if attribute set fails.
    """
    registry = AgentRegistry()
    cwd = os.getcwd()
    mock_file = os.path.join(cwd, "slots_script.py")
    
    mock_mod = MagicMock()
    mock_mod.__file__ = mock_file
    
    # Tool with __slots__ -> setattr fails
    tool_instance = ImmutableTool()
    
    # Mock vars() to return this tool
    # Note: We need to mock vars(mock_mod) logic. 
    # Since ToolInstrumentor uses list(vars(mod).items()), 
    # and MagicMock behaves weirdly with vars(), we rely on the iterator returning the mock.
    # But wait, patcher does: `for name, val in list(vars(mod).items()):`
    # MagicMock.__dict__ usually works.
    mock_mod.immutable_tool = tool_instance
    
    inst = ToolInstrumentor(
        registry=registry, 
        module_iterator=lambda: {"app.slots": mock_mod}
    )
    
    # EXECUTE
    inst.register_existing_tools()
    
    # VERIFY
    # 1. setattr failed (no crash)
    assert not hasattr(tool_instance, "_ac_tool_id")
    
    # 2. Registration still happened (Line 286 is outside the except block)
    expected_id = f"{mock_file}:TOOL:cant_touch_this"
    assert expected_id in registry.definitions