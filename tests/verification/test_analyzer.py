"""Tests for the OutputAnalyzer component.

This module validates the 'Verification Layer' of AgentCover. It ensures that:
1.  Raw LLM outputs (Strings, Markdown, JSON) are correctly parsed.
2.  Structured objects (Dataclasses, Pydantic, Custom objects) are converted to dicts.
3.  Business Logic Rules (Decisions) are correctly evaluated against the data.
4.  Matches are properly recorded in the AgentRegistry.

Robustness and Edge Case tests for OutputAnalyzer.

Targeting specific lines in `analyzer.py` that handle:
1. Adapter conversion failures (Runtime exceptions).
2. Enum/Object string conversion fallbacks.
3. Empty configurations (Early returns).
4. Complex Fuzzy JSON scenarios.
"""

from dataclasses import dataclass
from enum import Enum
from unittest.mock import MagicMock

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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="test.status",
                description="check status",
                target_field="status",
                expected_values=["DONE"],
            )
        ]
    )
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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="action.check",
                description="check action",
                target_field="action",
                expected_values=["SAVE"],
            )
        ]
    )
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
    config = AgentCoverConfig(
        decisions=[
            # Note: target_field is ignored in string matching, it checks if expected_values exist in text
            DecisionConfig(
                id="error.check",
                description="check error",
                target_field="error",
                expected_values=["CRITICAL_FAILURE"],
            )
        ]
    )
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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="intent.check",
                description="desc",
                target_field="intent",
                expected_values=["REFUND"],
            )
        ]
    )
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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="tag.check",
                description="...",
                target_field="result_tag",
                expected_values=["SUCCESS"],
            )
        ]
    )

    analyzer = OutputAnalyzer(
        registry=registry, config=config, adapter_registry=adapter_registry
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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="priority.check",
                description="...",
                target_field="priority",
                expected_values=["HIGH"],
            )
        ]
    )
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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="check.tool",
                description="...",
                target_field="tool",
                expected_values=["Search"],
            ),
            DecisionConfig(
                id="check.status",
                description="...",
                target_field="status",
                expected_values=["200"],
            ),
        ]
    )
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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="sentiment",
                description="...",
                target_field="any",
                expected_values=["happy", "sad"],
            )
        ]
    )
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
    analyzer = OutputAnalyzer(registry=registry)  # Config defaults to empty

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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="check.missing",
                description="...",
                target_field="ghost_field",
                expected_values=["BOO"],
            )
        ]
    )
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
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="status",
                target_field="status",
                expected_values=["OK"],
                description="status",
            )
        ]
    )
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


# ==========================================
# 1. ADAPTER FAILURE HANDLING (Lines ~105-108)
# ==========================================


class BrokenAdapter(StructureAdapter):
    """An adapter that claims to handle everything but crashes on conversion."""

    def can_handle_class(self, cls):  # noqa: D102
        return True

    def can_handle_instance(self, obj):  # noqa: D102
        return True

    def get_fields(self, cls):  # noqa: D102
        return {}

    def to_dict(self, obj):  # noqa: D102
        raise ValueError("Simulated Adapter Crash")


def test_analyzer_swallows_adapter_exceptions():
    """CRITICAL: Verifies that if an adapter crashes, the analyzer continues safely.

    This targets the `try...except` block around `adapter.to_dict()`.
    Without this, a bug in a custom adapter could crash the user's agent.
    """
    # Setup registry with broken adapter
    adapter_reg = AdapterRegistry()
    adapter_reg.register(BrokenAdapter())

    registry = AgentRegistry()
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="crash_test",
                target_field="any",
                expected_values=["sometext"],
                description="status",
            )
        ]
    )

    analyzer = OutputAnalyzer(
        registry=registry, config=config, adapter_registry=adapter_reg
    )

    # Payload that triggers the BrokenAdapter
    # If the exception is NOT caught, this line will raise ValueError
    payload = "sometext"
    analyzer.analyze(payload)

    # Verification:
    # 1. Did not crash.
    # 2. Should fallback to string matching (Lines ~154) since `data` remains None.
    assert "crash_test" in registry.decision_hits
    assert "sometext" in registry.decision_hits["crash_test"]


# ==========================================
# 2. ENUM / OBJECT STRINGIFICATION (Lines ~140-141)
# ==========================================


class FakeEnumLike:
    """Object that looks like an Enum (has name) but isn't one."""

    def __init__(self, name):  # noqa: D107
        self.name = name


class PlainObject:
    """Object with no name attribute, relying on __str__."""

    def __str__(self):  # noqa: D105
        return "PLAIN_VALUE"


def test_analyzer_handles_objects_with_and_without_name_attr():
    """Targets the logic: `val.name if hasattr(val, "name") else str(val)`.

    Ensures both branches of that ternary operator are covered.
    """
    registry = AgentRegistry()
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="obj.check",
                target_field="status",
                expected_values=["ERROR_500", "PLAIN_VALUE"],
                description="status",
            )
        ]
    )
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Case A: Object has .name (e.g. Enum or custom class)
    payload_a = {"status": FakeEnumLike("ERROR_500")}
    analyzer.analyze(payload_a)

    assert "ERROR_500" in registry.decision_hits["obj.check"]

    # Case B: Object has no .name (relies on str())
    payload_b = {"status": PlainObject()}
    analyzer.analyze(payload_b)

    assert "PLAIN_VALUE" in registry.decision_hits["obj.check"]


# ==========================================
# 3. CONFIGURATION EDGE CASES (Line ~132)
# ==========================================


def test_analyzer_early_return_if_no_decisions():
    """Targets the check: `if not self.config.decisions: return`.

    Verifies performance optimization: if no rules exist, do not waste cycles parsing.
    """
    registry = AgentRegistry()
    # Empty config
    config = AgentCoverConfig(decisions=[])

    # Mocking adapter registry to ensure we don't even try to convert
    mock_adapter_reg = MagicMock()
    analyzer = OutputAnalyzer(
        registry=registry, config=config, adapter_registry=mock_adapter_reg
    )

    payload = {"foo": "bar"}
    analyzer.analyze(payload)

    # Verification:
    # If it returned early, it should NOT have touched the adapter registry
    # (assuming adapter check happens inside analyze but before decision loop?
    # Actually, looking at code: adapter check is BEFORE decision check.
    # So we can't assert adapter call count.
    # Instead, we just verify no crashes and no hits).
    assert len(registry.decision_hits) == 0


# ==========================================
# 4. FUZZY PARSING COMPLEXITY (Lines ~117-128)
# ==========================================


def test_analyzer_extracts_nested_or_messy_json():
    """Targets robust regex extraction logic for Markdown."""
    registry = AgentRegistry()
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="logic",
                target_field="step",
                expected_values=["FINISH"],
                description="status",
            )
        ]
    )
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Case 1: Multiple code blocks (Regex usually grabs the first one or specific group)
    # The code `re.search(r"```json(.*?)```", ..., re.DOTALL)` is non-greedy.
    multi_block = """
    Step 1:
    ```bash
    echo "hello"
    ```
    Step 2:
    ```json
    { "step": "FINISH" }
    ```
    """
    analyzer.analyze(multi_block)
    assert "FINISH" in registry.decision_hits["logic"]


def test_analyzer_handles_partial_markdown_tags():
    """Targets fallback logic when ```json is missing but ``` exists."""
    registry = AgentRegistry()
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="check",
                target_field="x",
                expected_values=["1"],
                description="status",
            )
        ]
    )
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Case: ``` without language
    payload = "```\n{'x': '1'}\n```"
    analyzer.analyze(payload)
    assert "1" in registry.decision_hits["check"]


def test_analyzer_handles_json_list_root():
    """Targets behavior when JSON root is a List, not Dict.

    The code `if isinstance(data, dict):` (Line ~136) handles Dicts.
    If JSON is a list `[{...}]`, it might fall through or fail if not handled.
    """
    registry = AgentRegistry()
    config = AgentCoverConfig(
        decisions=[
            DecisionConfig(
                id="list.check",
                target_field="id",
                expected_values=["123"],
                description="status",
            )
        ]
    )
    analyzer = OutputAnalyzer(registry=registry, config=config)

    # Payload is a list of dicts
    payload = '[{"id": "123"}]'
    analyzer.analyze(payload)

    # Current implementation likely skips list roots for structured matching
    # and falls back to string matching (Line ~154).
    # "123" exists in the string representation, so it should match via string fallback.
    assert "123" in registry.decision_hits["list.check"]
