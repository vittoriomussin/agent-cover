"""Tests for the OutputAnalyzer component.

This module validates the 'Verification Layer' of AgentCover. It ensures that:
1.  Raw LLM outputs (Strings, Markdown, JSON) are correctly parsed.
2.  Structured objects (Dataclasses, Pydantic, Custom objects) are converted to dicts.
3.  Business Logic Rules (Decisions) are correctly evaluated against the data.
4.  Matches are properly recorded in the AgentRegistry.
"""

from dataclasses import dataclass
from enum import Enum

from agent_cover.config import AgentCoverConfig, DecisionConfig
from agent_cover.instrumentation.analyzer import OutputAnalyzer
from agent_cover.instrumentation.structures.adapters import (
    AdapterRegistry,
    StructureAdapter,
)
from agent_cover.registry import AgentRegistry

# ==========================================
# 1. Fuzzy JSON Parsing & Text Normalization
# ==========================================

def test_analyzer_markdown_json_extraction():
    """Test that the analyzer extracts JSON correctly when wrapped in Markdown code blocks.

    Scenario:
        LLMs often output reasoning text followed by a code block.
        The analyzer must strip the text and parse the JSON inside ```json ... ```.
    """
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="test.status", description="check status", target_field="status", expected_values=["DONE"])
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Payload with markdown wrapper
    llm_output = """
    Based on the user request, I have completed the task.
    ```json
    {
        "status": "DONE",
        "confidence": 1.0
    }
    ```
    """

    analyzer.analyze(llm_output)

    # Assertion: The JSON was parsed and "status": "DONE" triggered a hit.
    assert "test.status" in registry.decision_hits
    assert "DONE" in registry.decision_hits["test.status"]

def test_analyzer_generic_markdown_extraction():
    """Test extraction from generic markdown blocks (without the 'json' language tag).
    
    Scenario:
        Sometimes LLMs output ``` ... ``` without specifying 'json'.
    """
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="action.check", description="check action", target_field="action", expected_values=["SAVE"])
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    llm_output = """
    Here is the result:
    ```
    { "action": "SAVE" }
    ```
    """

    analyzer.analyze(llm_output)

    assert "action.check" in registry.decision_hits
    assert "SAVE" in registry.decision_hits["action.check"]

def test_analyzer_malformed_json_fallback_to_string_match():
    """Test that if JSON parsing fails, the analyzer falls back to simple string matching.

    Scenario:
        The LLM produces invalid JSON (e.g., trailing commas or python syntax).
        The analyzer should treat the payload as a raw string and look for keywords.
    """
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        # Note: target_field is ignored in string matching, it checks if expected_values exist in text
        DecisionConfig(id="error.check", description="check error", target_field="error", expected_values=["CRITICAL_FAILURE"])
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Invalid JSON (single quotes are not valid JSON, though valid Python)
    # The analyzer will fail json.loads and fall back to searching the string.
    malformed_payload = "{ 'error': 'CRITICAL_FAILURE' }" 

    analyzer.analyze(malformed_payload)

    assert "error.check" in registry.decision_hits
    assert "CRITICAL_FAILURE" in registry.decision_hits["error.check"]

# ==========================================
# 2. Structured Data & Adapters
# ==========================================

def test_analyzer_dataclass_adapter():
    """Test native support for Python @dataclasses.
    
    Scenario:
        The agent returns a Python dataclass. The analyzer should automatically
        convert it to a dictionary using the default DataclassAdapter.
    """
    @dataclass
    class ResponseData:
        intent: str
        score: float

    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="intent.check", description="desc", target_field="intent", expected_values=["REFUND"])
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    payload = ResponseData(intent="REFUND", score=0.98)

    analyzer.analyze(payload)

    assert "intent.check" in registry.decision_hits
    assert "REFUND" in registry.decision_hits["intent.check"]

def test_analyzer_custom_adapter_injection():
    """Test the ability to inject a custom adapter for arbitrary objects.

    Scenario:
        The user uses a custom framework or a specific object structure 
        that AgentCover doesn't support natively. They register a custom adapter.
    """
    # 1. Define a proprietary object
    class CustomResult:
        def __init__(self, tag):
            self.tag = tag

    # 2. Define the adapter
    class CustomResultAdapter(StructureAdapter):
        def can_handle_class(self, cls):
            return cls == CustomResult
        def can_handle_instance(self, obj):
            return isinstance(obj, CustomResult)
        def get_fields(self, cls):
            return {}
        def to_dict(self, obj):
            return {"result_tag": obj.tag}

    # 3. Setup Analyzer with the custom adapter registry
    adapter_registry = AdapterRegistry()
    adapter_registry.register(CustomResultAdapter())
    
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="tag.check", description="...", target_field="result_tag", expected_values=["SUCCESS"])
    ])
    
    analyzer = OutputAnalyzer(
        registry=registry, 
        config=config, 
        adapter_registry=adapter_registry
    )

    # 4. Analyze
    payload = CustomResult(tag="SUCCESS")
    analyzer.analyze(payload)

    assert "tag.check" in registry.decision_hits
    assert "SUCCESS" in registry.decision_hits["tag.check"]

# ==========================================
# 3. Decision Matching Logic
# ==========================================

def test_analyzer_enum_value_handling():
    """Test that Enum objects in the payload are converted to their names before matching.

    Scenario:
        The payload contains a Python Enum object, but the decision config 
        (YAML) expects a string value (e.g., "HIGH").
    """
    class Priority(Enum):
        LOW = 1
        HIGH = 2

    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="priority.check", description="...", target_field="priority", expected_values=["HIGH"])
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Payload contains the actual Enum object, not the string "HIGH"
    payload = {"priority": Priority.HIGH}

    analyzer.analyze(payload)

    # The analyzer should call .name on the Enum
    assert "priority.check" in registry.decision_hits
    assert "HIGH" in registry.decision_hits["priority.check"]

def test_analyzer_multiple_decisions_single_payload():
    """Test that a single payload can trigger multiple independent decisions."""
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="check.tool", description="...", target_field="tool", expected_values=["Search"]),
        DecisionConfig(id="check.status", description="...", target_field="status", expected_values=["200"]),
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    payload = {"tool": "Search", "status": "200", "ignore": "me"}

    analyzer.analyze(payload)

    assert "check.tool" in registry.decision_hits
    assert "check.status" in registry.decision_hits
    assert len(registry.decision_hits) == 2

def test_analyzer_unstructured_string_keyword_search():
    """Test simple keyword matching in unstructured text strings.

    Scenario:
        The agent returns a plain sentence. We want to check if specific words appear.
    """
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="sentiment", description="...", target_field="any", expected_values=["happy", "sad"])
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Case 1: Match "happy"
    analyzer.analyze("I am very happy with this service.")
    assert "happy" in registry.decision_hits["sentiment"]

    # Case 2: Match "sad" in a new analysis
    analyzer.analyze("I am sad now.")
    assert "sad" in registry.decision_hits["sentiment"]
    
    # Ensure both hits are recorded for the same decision ID
    assert len(registry.decision_hits["sentiment"]) == 2

# ==========================================
# 4. Edge Cases & Robustness
# ==========================================

def test_analyzer_ignores_none_or_empty_payload():
    """Test that the analyzer gracefully handles None or empty inputs."""
    registry = AgentRegistry()
    analyzer = OutputAnalyzer(registry=registry) # Config defaults to empty

    # Should not raise exception
    analyzer.analyze(None)
    analyzer.analyze("")
    analyzer.analyze({})

    assert len(registry.decision_hits) == 0

def test_analyzer_no_config_matches_nothing():
    """Test that if no decisions are configured, nothing is recorded."""
    registry = AgentRegistry()
    # Empty config
    config = AgentCoverConfig(decisions=[]) 
    analyzer = OutputAnalyzer(registry=registry, config=config)

    payload = {"status": "DONE"}
    analyzer.analyze(payload)

    assert len(registry.decision_hits) == 0

def test_analyzer_missing_field_in_payload():
    """Test that if the target field is missing in the payload, it is ignored safely."""
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="check.missing", description="...", target_field="ghost_field", expected_values=["BOO"])
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    payload = {"existing_field": "val"}
    analyzer.analyze(payload)

    assert "check.missing" not in registry.decision_hits

def test_analyzer_json_with_comments_or_trailing_commas():
    """Verifies that the analyzer handles 'dirty' JSON (e.g., trailing commas, comments).

    LLMs often output JavaScript-style objects (valid in JS/Python but invalid in strict JSON).
    The analyzer should fail the strict JSON parse but successfully fallback to string matching
    to find the expected values.
    """
    registry = AgentRegistry()
    config = AgentCoverConfig(decisions=[
        DecisionConfig(id="status", target_field="status", expected_values=["OK"], description="status")
    ])
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # This payload fails standard json.loads due to the trailing comma and comment.
    # The analyzer must catch the exception and fallback to substring search.
    dirty_json = """
    {
        "status": "OK", // This is a comment
    }
    """
    analyzer.analyze(dirty_json)
    
    # It must still detect the decision hit via the fallback mechanism
    assert "status" in registry.decision_hits 
    assert "OK" in registry.decision_hits["status"]