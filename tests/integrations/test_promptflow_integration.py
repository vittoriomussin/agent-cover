"""Integration tests for Microsoft PromptFlow.

Verifies the dual-phase instrumentation:
1. Static Scanning (File system -> Registry).
2. Runtime Interception (Jinja rendering -> Registry execution).
"""

import os

import pytest

# --- CHECK AVAILABILITY ONLY ---
# Usiamo questi import solo per decidere se saltare i test.
# NON li useremo per l'esecuzione, perché sarebbero riferimenti "stale" (non patchati).
try:
    import promptflow #noqa
    PF_INSTALLED = True
except ImportError:
    PF_INSTALLED = False

from agent_cover.instrumentation import instrument_promptflow
from agent_cover.instrumentation.promptflow import scan_promptflow_definitions
from agent_cover.registry import get_registry


# Helper per importare dinamicamente la funzione corretta DOPO la strumentazione
def get_patched_render_function(): #noqa: D103
    # Tenta i vari percorsi di PromptFlow (cambiano spesso tra le versioni)
    try:
        from promptflow.tools.common import render_jinja_template
        return render_jinja_template
    except ImportError:
        try:
            from promptflow.core.tools.common import render_jinja_template
            return render_jinja_template
        except ImportError:
            return None

def get_patched_tool_decorator(): #noqa: D103
    try:
        from promptflow.core import tool
        return tool
    except ImportError:
        try:
            from promptflow.tools import tool
            return tool
        except ImportError:
            return None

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
    if not PF_INSTALLED:
        pytest.skip("Promptflow not installed")

    root_dir, jinja_file_path, jinja_content = setup_pf_env
    registry = get_registry()
    registry.clear()
    
    # 1. STATIC SCAN
    scan_promptflow_definitions(root_path=str(root_dir), registry=registry)
    
    # Verify definition is registered
    expected_id = f"FILE:{os.path.abspath(jinja_file_path)}"
    assert expected_id in registry.definitions
    
    # 2. RUNTIME INSTRUMENTATION
    # Questo patcha sys.modules['promptflow.tools.common'].render_jinja_template
    instrument_promptflow(registry=registry)
    
    # 3. EXECUTION (Render Template)
    # IMPORTANTE: Otteniamo il riferimento alla funzione ORA, dopo la strumentazione.
    render_func = get_patched_render_function()
    if render_func is None:
        pytest.skip("Could not find render_jinja_template to test")

    output = render_func(jinja_content, name="IntegrationTest")
    
    assert output == "Hello IntegrationTest!"
    
    # 4. VERIFY LINKAGE
    assert expected_id in registry.executions

def test_promptflow_tool_decorator_tracking():
    """Verifies that the @tool decorator works and records execution."""
    if not PF_INSTALLED:
        pytest.skip("Promptflow not installed")

    registry = get_registry()
    registry.clear()
    
    # 1. INSTRUMENTATION
    instrument_promptflow(registry=registry)
    
    # 2. IMPORT DECORATOR
    # Otteniamo il decoratore ORA, così otteniamo la versione patchata
    tool_decorator = get_patched_tool_decorator()
    if tool_decorator is None:
        pytest.skip("Could not find @tool decorator")

    # 3. DEFINE TOOL
    # Usiamo il decoratore recuperato dinamicamente
    @tool_decorator
    def my_pf_integration_tool(input_val: str):
        return f"Processed {input_val}"
        
    # 4. EXECUTE
    result = my_pf_integration_tool("Data")
    
    # Verify
    assert result == "Processed Data"
    
    # Find the tool ID in registry
    tool_id = next((k for k in registry.executions if "my_pf_integration_tool" in k), None)
    assert tool_id is not None, "Tool execution was not recorded"