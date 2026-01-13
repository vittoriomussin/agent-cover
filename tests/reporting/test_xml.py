import pytest
import xml.etree.ElementTree as ET
from agent_cover.reporting.xml import generate_cobertura_xml
from agent_cover.config import AgentCoverConfig, DecisionConfig

# --- HELPER ---
def parse_xml_output(content):
    """Parsa la stringa XML in un oggetto ElementTree."""
    return ET.fromstring(content)

def test_xml_cobertura_structure():
    """Verifica la struttura radice Cobertura."""
    xml_content = []
    def mock_writer(path, content):
        xml_content.append(content)

    generate_cobertura_xml({}, set(), writer_func=mock_writer, timestamp=1234567890)
    
    root = parse_xml_output(xml_content[0])
    
    assert root.tag == "coverage"
    assert root.attrib["timestamp"] == "1234567890"
    assert root.attrib["version"] == "1.0"

def test_xml_metrics_calculation():
    """
    Verifica line-rate e lines-covered per il codice sorgente.
    Scenario: 4 definizioni totali, 1 eseguita -> 25% coverage.
    """
    defs = {
        "a.py:1": {}, "a.py:2": {}, "a.py:3": {}, "a.py:4": {}
    }
    execs = {"a.py:1"} # Solo la prima è coperta
    
    xml_content = []
    generate_cobertura_xml(defs, execs, writer_func=lambda p, c: xml_content.append(c))
    
    root = parse_xml_output(xml_content[0])
    
    # 1 su 4 = 0.25
    assert root.attrib["line-rate"] == "0.2500"
    assert root.attrib["lines-covered"] == "1"
    assert root.attrib["lines-valid"] == "4"

def test_xml_virtual_decision_file():
    """
    Verifica che le decisioni YAML vengano mappate come file virtuale 'agent-cover.yaml'.
    """
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="d1", target_field="f", expected_values=["A", "B"], description="d")
    ])
    # Abbiamo colpito "A"
    hits = {"d1": {"A"}}
    
    xml_content = []
    generate_cobertura_xml(
        definitions={}, 
        executions=set(), 
        config=config, 
        decision_hits=hits, 
        writer_func=lambda p, c: xml_content.append(c)
    )
    
    root = parse_xml_output(xml_content[0])
    
    # Navighiamo l'XML: packages -> package -> classes -> class
    classes = root.findall(".//class")
    
    # Cerchiamo il file virtuale
    decision_class = next((c for c in classes if c.attrib["name"] == "agent-cover.yaml"), None)
    assert decision_class is not None
    
    lines = decision_class.findall("lines/line")
    assert len(lines) == 2 # "A" e "B" contano come 2 righe
    
    # La prima riga (A) è coperta (hits="1")
    assert lines[0].attrib["hits"] == "1"
    # La seconda riga (B) non è coperta (hits="0")
    assert lines[1].attrib["hits"] == "0"

def test_xml_includes_business_decisions():
    """
    Verifica che le decisioni (Business Logic) appaiano come file virtuale nell'XML.
    Copre le righe 139-156 di xml.py.
    """
    # 1. Config con 1 decisione e 2 valori attesi
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="intent_check", target_field="intent", expected_values=["BUY", "SELL"], description="d")
    ])
    
    # 2. Hits: Abbiamo colpito solo "BUY"
    decision_hits = {"intent_check": {"BUY"}}
    
    # 3. Capture Output
    output_buffer = []
    def mock_writer(path, content):
        output_buffer.append(content)
        
    # 4. Generate
    generate_cobertura_xml(
        definitions={}, 
        executions=set(),
        config=config,
        decision_hits=decision_hits,
        writer_func=mock_writer
    )
    
    # 5. Parse & Verify
    xml_str = output_buffer[0]
    root = ET.fromstring(xml_str)
    
    # Cerca il pacchetto "decisions"
    decision_pkg = root.find(".//package[@name='decisions']")
    assert decision_pkg is not None
    
    # Cerca il file virtuale
    cls = decision_pkg.find(".//class[@name='agent-cover.yaml']")
    assert cls is not None
    
    lines = cls.findall("lines/line")
    assert len(lines) == 2 # BUY e SELL
    
    # BUY (hit)
    assert lines[0].attrib["hits"] == "1"
    # SELL (miss)
    assert lines[1].attrib["hits"] == "0"