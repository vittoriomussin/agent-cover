"""Tests for the HTML report generation functionality."""

from agent_cover.config import AgentCoverConfig, DecisionConfig
from agent_cover.reporting.html import generate_html_report

# ==========================================
# 1. Helper Classes
# ==========================================

class MemoryWriter:
    """Captures output in memory instead of writing to a file."""
    def __init__(self): #noqa: D107
        self.path = None
        self.content = None

    def __call__(self, path, content): #noqa: D102
        self.path = path
        self.content = content

# ==========================================
# 2. Test Cases
# ==========================================

def test_html_generation_basic_structure():
    """Verifies that a valid index.html file is generated."""
    writer = MemoryWriter()
    
    # Minimal data
    definitions = {}
    executions = set()
    
    generate_html_report(
        definitions, executions, 
        output_dir="/out", 
        writer_func=writer
    )
    
    assert writer.path == "/out/index.html"
    assert "<!DOCTYPE html>" in writer.content
    assert "Agent Coverage Report" in writer.content
    assert "No decisions or tools detected" in writer.content

def test_html_calculates_coverage_percentages():
    """Verifies that percentages and CSS classes (green/red) are correct.

    Scenario: 1 Tool covered, 1 Tool missed -> 50%.
    """
    writer = MemoryWriter()
    
    definitions = {
        "file.py:TOOL:tool_ok": {"kind": "TOOL", "preview": "ok"},
        "file.py:TOOL:tool_ko": {"kind": "TOOL", "preview": "missed"}
    }
    executions = {"file.py:TOOL:tool_ok"}
    
    generate_html_report(definitions, executions, writer_func=writer)
    
    # Verify calculation (search for "50%" in HTML)
    assert "50%" in writer.content
    
    # Verify CSS classes
    # tool_ok -> hit -> icon ✅
    assert "✅" in writer.content 
    # tool_ko -> miss -> icon ❌
    assert "❌" in writer.content

def test_html_renders_business_decisions():
    """Verifies that the Business Logic section (YAML) is rendered."""
    writer = MemoryWriter()
    
    # Decision Configuration
    config = AgentCoverConfig(decisions=[
        DecisionConfig(
            id="intent_check", 
            target_field="intent", 
            expected_values=["BUY", "SELL"],
            description="Check intents"
        )
    ])
    
    # Hits: We only saw "BUY"
    decision_hits = {"intent_check": {"BUY"}}
    
    generate_html_report(
        definitions={}, 
        executions=set(), 
        decision_config=config, 
        decision_hits=decision_hits, 
        writer_func=writer
    )
    
    html = writer.content
    
    # Must contain the Business Logic table
    assert "Business Logic (Configured)" in html
    assert "intent_check" in html
    
    # Verify value visualization
    # "BUY" should have the 'hit' class
    assert 'tag hit">BUY</span>' in html
    # "SELL" should have the 'miss' class
    assert 'tag miss">SELL</span>' in html
    
    # Partial coverage (1 out of 2 -> 50%)
    assert "50%" in html