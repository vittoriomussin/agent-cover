"""Tests for the Cobertura XML report generation functionality."""

import xml.etree.ElementTree as ET

from agent_cover.config import AgentCoverConfig, DecisionConfig
from agent_cover.reporting.xml import generate_cobertura_xml

# ==========================================
# 1. Helpers
# ==========================================


def parse_xml_output(content):
    """Parses the XML string into an ElementTree object."""
    return ET.fromstring(content)


# ==========================================
# 2. Test Cases
# ==========================================


def test_xml_cobertura_structure():
    """Verifies the Cobertura root structure."""
    xml_content = []

    def mock_writer(path, content):
        xml_content.append(content)

    generate_cobertura_xml({}, set(), writer_func=mock_writer, timestamp=1234567890)

    root = parse_xml_output(xml_content[0])

    assert root.tag == "coverage"
    assert root.attrib["timestamp"] == "1234567890"
    assert root.attrib["version"] == "1.0"


def test_xml_metrics_calculation():
    """Verifies line-rate and lines-covered for source code.

    Scenario: 4 total definitions, 1 executed -> 25% coverage.
    """
    defs = {"a.py:1": {}, "a.py:2": {}, "a.py:3": {}, "a.py:4": {}}
    execs = {"a.py:1"}  # Only the first one is covered

    xml_content = []
    generate_cobertura_xml(defs, execs, writer_func=lambda p, c: xml_content.append(c))

    root = parse_xml_output(xml_content[0])

    # 1 out of 4 = 0.25
    assert root.attrib["line-rate"] == "0.2500"
    assert root.attrib["lines-covered"] == "1"
    assert root.attrib["lines-valid"] == "4"


def test_xml_virtual_decision_file():
    """Verifies that YAML decisions are mapped as a virtual file 'agent-cover.yaml'."""
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="d1", target_field="f", expected_values=["A", "B"], description="d"
            )
        ]
    )
    # We hit "A"
    hits = {"d1": {"A"}}

    xml_content = []
    generate_cobertura_xml(
        definitions={},
        executions=set(),
        config=config,
        decision_hits=hits,
        writer_func=lambda p, c: xml_content.append(c),
    )

    root = parse_xml_output(xml_content[0])

    # Navigate the XML: packages -> package -> classes -> class
    classes = root.findall(".//class")

    # Look for the virtual file
    decision_class = next(
        (c for c in classes if c.attrib["name"] == "agent-cover.yaml"), None
    )
    assert decision_class is not None

    lines = decision_class.findall("lines/line")
    assert len(lines) == 2  # "A" and "B" count as 2 lines

    # The first line (A) is covered (hits="1")
    assert lines[0].attrib["hits"] == "1"
    # The second line (B) is not covered (hits="0")
    assert lines[1].attrib["hits"] == "0"


def test_xml_includes_business_decisions():
    """Verifies that decisions (Business Logic) appear as a virtual file in the XML.

    Covers specific logic around lines 139-156 of xml.py.
    """
    # 1. Config with 1 decision and 2 expected values
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="intent_check",
                target_field="intent",
                expected_values=["BUY", "SELL"],
                description="d",
            )
        ]
    )

    # 2. Hits: We only hit "BUY"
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
        writer_func=mock_writer,
    )

    # 5. Parse & Verify
    xml_str = output_buffer[0]
    root = ET.fromstring(xml_str)

    # Search for the "decisions" package
    decision_pkg = root.find(".//package[@name='decisions']")
    assert decision_pkg is not None

    # Search for the virtual file
    cls = decision_pkg.find(".//class[@name='agent-cover.yaml']")
    assert cls is not None

    lines = cls.findall("lines/line")
    assert len(lines) == 2  # BUY and SELL

    # BUY (hit)
    assert lines[0].attrib["hits"] == "1"
    # SELL (miss)
    assert lines[1].attrib["hits"] == "0"
