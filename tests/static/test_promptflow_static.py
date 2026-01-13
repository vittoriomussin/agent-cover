"""Static Analysis Tests for PromptFlow.

This module tests the discovery phase of PromptFlow integration.
It ensures that YAML DAG definitions are correctly parsed and that
referenced Jinja2 templates are registered in the agent registry
without executing any runtime code.
"""

import os

from agent_cover.instrumentation.promptflow.scanner import scan_promptflow_definitions

# ==========================================
# 1. Scanner Logic Tests
# ==========================================

def test_pf_scanner_happy_path(clean_registry):
    """Verifies that the scanner correctly parses flow.dag.yaml and registers referenced Jinja files.
    
    Scenario:
        1. A file walker finds a 'flow.dag.yaml'.
        2. The YAML defines a 'prompt' node pointing to a .jinja2 file.
        3. The scanner must read both and register the file content.
    """
    # 1. Mock File System Walker
    def mock_walker(path):
        yield ("/app", [], ["flow.dag.yaml", "prompt_template.jinja2"])

    # 2. Mock File Reader
    yaml_content = """
    nodes:
      - name: my_prompt_node
        type: prompt
        source:
          path: prompt_template.jinja2
    """
    jinja_content = "Hello {{ name }}!"

    def mock_reader(filepath):
        if filepath.endswith("flow.dag.yaml"):
            return yaml_content
        if filepath.endswith(".jinja2"):
            return jinja_content
        raise FileNotFoundError(filepath)

    # 3. Execute Scan
    scan_promptflow_definitions(
        root_path="/app",
        registry=clean_registry,
        walker_func=mock_walker,
        file_reader=mock_reader
    )

    # 4. Verify Registration
    expected_id = f"FILE:{os.path.abspath('/app/prompt_template.jinja2')}"
    
    assert expected_id in clean_registry.definitions
    meta = clean_registry.definitions[expected_id]
    assert meta["tool_name"] == "my_prompt_node"
    assert meta["preview"] == "Hello {{ name }}!"
    
    # Verify Content Map (Crucial for runtime linking)
    assert clean_registry.get_canonical_id(jinja_content, "unknown") == expected_id

def test_pf_scanner_resilience_to_missing_files(clean_registry):
    """Verifies that the scanner does not crash if referenced files are missing."""
    def mock_walker(path):
        yield ("/app", [], ["flow.dag.yaml"])

    yaml_content = """
    nodes:
      - name: broken_node
        type: prompt
        source: missing.jinja2
    """

    def mock_reader(filepath):
        if filepath.endswith("yaml"): 
            return yaml_content
        raise IOError("File not found")

    # Should run without raising exception
    scan_promptflow_definitions(
        root_path="/app",
        registry=clean_registry,
        walker_func=mock_walker,
        file_reader=mock_reader
    )
    
    assert len(clean_registry.definitions) == 0

def test_pf_scanner_ignores_non_prompt_nodes(clean_registry):
    """Verifies that non-prompt nodes (e.g., python scripts) are ignored by the scanner."""
    def mock_walker(path):
        yield ("/app", [], ["flow.dag.yaml"])

    yaml_content = """
    nodes:
      - name: python_node
        type: python
        source: script.py
    """
    
    scan_promptflow_definitions(
        root_path="/app",
        registry=clean_registry,
        walker_func=mock_walker,
        file_reader=lambda x: yaml_content
    )
    
    assert len(clean_registry.definitions) == 0