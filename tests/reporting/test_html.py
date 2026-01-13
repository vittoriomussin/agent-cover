import pytest
from unittest.mock import MagicMock
from agent_cover.reporting.html import generate_html_report
from agent_cover.config import AgentCoverConfig, DecisionConfig

# --- MOCK WRITER ---
# Cattura l'output in memoria invece di scrivere su file
class MemoryWriter:
    def __init__(self):
        self.path = None
        self.content = None

    def __call__(self, path, content):
        self.path = path
        self.content = content

def test_html_generation_basic_structure():
    """Verifica che venga generato un file index.html valido."""
    writer = MemoryWriter()
    
    # Dati minimi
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
    """
    Verifica che le percentuali e le classi CSS (green/red) siano corrette.
    Scenario: 1 Tool coperto, 1 Tool mancato -> 50%.
    """
    writer = MemoryWriter()
    
    definitions = {
        "file.py:TOOL:tool_ok": {"kind": "TOOL", "preview": "ok"},
        "file.py:TOOL:tool_ko": {"kind": "TOOL", "preview": "missed"}
    }
    executions = {"file.py:TOOL:tool_ok"}
    
    generate_html_report(definitions, executions, writer_func=writer)
    
    # Verifica calcolo (cerca "50%" nell'HTML)
    assert "50%" in writer.content
    
    # Verifica classi CSS
    # tool_ok -> hit -> icona ✅
    assert "✅" in writer.content 
    # tool_ko -> miss -> icona ❌
    assert "❌" in writer.content

def test_html_renders_business_decisions():
    """
    Verifica che la sezione Business Logic (YAML) venga renderizzata.
    """
    writer = MemoryWriter()
    
    # Configurazione Decisioni
    config = AgentCoverConfig(decisions=[
        DecisionConfig(
            id="intent_check", 
            target_field="intent", 
            expected_values=["BUY", "SELL"],
            description="Check intents"
        )
    ])
    
    # Hits: Abbiamo visto solo "BUY"
    decision_hits = {"intent_check": {"BUY"}}
    
    generate_html_report(
        definitions={}, 
        executions=set(), 
        decision_config=config, 
        decision_hits=decision_hits, 
        writer_func=writer
    )
    
    html = writer.content
    
    # Deve contenere la tabella Business Logic
    assert "Business Logic (Configured)" in html
    assert "intent_check" in html
    
    # Verifica visualizzazione valori
    # "BUY" dovrebbe avere la classe 'hit'
    assert 'tag hit">BUY</span>' in html
    # "SELL" dovrebbe avere la classe 'miss'
    assert 'tag miss">SELL</span>' in html
    
    # Copertura parziale (1 su 2 -> 50%)
    assert "50%" in html