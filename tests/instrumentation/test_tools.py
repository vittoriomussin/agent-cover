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