"""Integration tests for Microsoft PromptFlow.

Verifies the dual-phase instrumentation:
1. Static Scanning (File system -> Registry).
2. Runtime Interception (Jinja rendering -> Registry execution).
"""

import pytest
import os

# --- ROBUST IMPORT ---
pf = pytest.importorskip("promptflow")

# Try importing tool/render from known locations (PromptFlow structure changes often)
try:
    from promptflow.tools.common import render_jinja_template
except ImportError:
    try:
        from promptflow.core.tools.common import render_jinja_template
    except ImportError:
        render_jinja_template = None

try:
    from promptflow.core import tool
except ImportError:
    try:
        from promptflow.tools import tool
    except ImportError:
        tool = None

from agent_cover.instrumentation import instrument_promptflow
from agent_cover.instrumentation.promptflow import scan_promptflow_definitions
from agent_cover.registry import get_registry

@pytest.fixture
def setup_pf_env(tmp_path):
    """Sets up a fake PromptFlow project structure in a temp directory."""
    # Create flow.dag.yaml
    dag_path = tmp_path / "flow.dag.yaml"
    dag_path.write_text("""
    nodes:
      - name: hello_prompt
        type: prompt
        source:
          path: hello.jinja2
    """, encoding="utf-8")
    
    # Create jinja file
    jinja_path = tmp_path / "hello.jinja2"
    jinja_content = "Hello {{ name }}!"
    jinja_path.write_text(jinja_content, encoding="utf-8")
    
    return tmp_path, str(jinja_path), jinja_content

def test_promptflow_end_to_end_lifecycle(setup_pf_env):
    """Verifies that static definition and runtime rendering are linked via content hash."""
    if render_jinja_template is None:
        pytest.skip("Could not import render_jinja_template from promptflow")

    root_dir, jinja_file_path, jinja_content = setup_pf_env
    registry = get_registry()
    registry.clear()
    
    # 1. STATIC SCAN
    # Scan the temp directory to populate definitions
    scan_promptflow_definitions(root_path=str(root_dir), registry=registry)
    
    # Verify definition is registered
    expected_id = f"FILE:{os.path.abspath(jinja_file_path)}"
    assert expected_id in registry.definitions
    assert registry.definitions[expected_id]["preview"] == "Hello {{ name }}!"
    
    # 2. RUNTIME INSTRUMENTATION
    instrument_promptflow(registry=registry)
    
    # 3. EXECUTION (Render Template)
    # Simulate PromptFlow running the node
    # The patched render function should detect 'jinja_content' matches the hash of 'expected_id'
    output = render_jinja_template(jinja_content, name="IntegrationTest")
    
    assert output == "Hello IntegrationTest!"
    
    # 4. VERIFY LINKAGE
    # The registry should show that the file ID was executed
    assert expected_id in registry.executions

def test_promptflow_tool_decorator_tracking():
    """Verifies that the @tool decorator works and records execution."""
    if tool is None:
        pytest.skip("Could not import @tool decorator")

    registry = get_registry()
    registry.clear()
    
    # Re-apply instrumentation to ensure decorator is patched
    instrument_promptflow(registry=registry)
    
    # Define a tool using the decorator
    @tool
    def my_pf_integration_tool(input_val: str):
        return f"Processed {input_val}"
        
    # Execute
    result = my_pf_integration_tool("Data")
    
    # Verify
    assert result == "Processed Data"
    
    # Find the tool ID in registry
    tool_id = next((k for k in registry.executions if "my_pf_integration_tool" in k), None)
    assert tool_id is not None, "Tool execution was not recorded"