"""Tests for the Data Structure Scanner and Analysis module.

This module validates that:
1. Pydantic models (and other structures via adapters) are correctly scanned.
2. Fields with finite sets of values (Enums, Literals, Bools) are converted into DecisionConfig rules.
3. Code outside the specified root path or in site-packages is ignored.
4. The scanner is resilient to inspection errors.
5. The process is idempotent (does not duplicate rules).
"""

import typing
from enum import Enum
from typing import Literal, Optional

import pytest

from agent_cover.config import AgentCoverConfig
from agent_cover.instrumentation.structures.adapters import (
    AdapterRegistry,
    StructureAdapter,
)
from agent_cover.instrumentation.structures.scanner import (
    InspectionProvider,
    scan_pydantic_models,
)

# ==========================================
# 1. MOCKS & FIXTURES
# ==========================================


class MockEnum(Enum):
    """A sample Enum for testing extraction."""

    POS = "positive"
    NEG = "negative"


class MockModel:
    """A dummy class representing a Pydantic Model or Dataclass."""

    pass


class MockTestAdapter(StructureAdapter):
    """A mock adapter that simulates the behavior of PydanticAdapter/DataclassAdapter.

    It allows us to inject arbitrary fields without needing actual Pydantic installed.
    """

    def __init__(self, fields: Optional[dict] = None, handles_type=MockModel):  # noqa: D107
        self.fields = fields or {}
        self.handles_type = handles_type

    def can_handle_class(self, cls: type) -> bool:  # noqa: D102
        return cls == self.handles_type

    def can_handle_instance(self, obj: typing.Any) -> bool:  # noqa: D102
        return isinstance(obj, self.handles_type)

    def get_fields(self, cls: type) -> dict[str, type]:  # noqa: D102
        return self.fields

    def to_dict(self, obj: typing.Any) -> dict:  # noqa: D102
        return {}


class ConfigurableMockInspector(InspectionProvider):
    """A configurable inspector that simulates filesystem paths.

    Allows testing path filtering logic (e.g., ignoring site-packages).
    """

    def __init__(  # noqa: D107
        self, file_path: str = "/root/app/models.py", fail_getfile: bool = False
    ):
        self.file_path = file_path
        self.fail_getfile = fail_getfile

    def get_file(self, obj: typing.Any) -> str:  # noqa: D102
        if self.fail_getfile:
            raise TypeError("Built-in module or undefined file")
        return self.file_path

    def get_source_lines(self, obj: typing.Any) -> typing.Tuple[typing.List[str], int]:  # noqa: D102
        return (["class Foo:", "    pass"], 10)


@pytest.fixture
def clean_config():
    """Returns a fresh AgentCoverConfig."""
    return AgentCoverConfig()


@pytest.fixture
def empty_registry():
    """Returns a fresh AdapterRegistry."""
    reg = AdapterRegistry()
    reg.clear()
    return reg


# ==========================================
# 2. HAPPY PATH SCENARIOS
# ==========================================


def test_scanner_generates_decisions_for_valid_fields(clean_config, empty_registry):
    """Verifies that the scanner correctly identifies Enum, Literal, and Bool fields and creates corresponding DecisionConfig entries in the configuration."""
    # Setup Adapter with specific fields
    fields = {
        "sentiment": MockEnum,
        "category": Literal["A", "B"],
        "is_active": bool,
        "ignored_field": str,  # Should be ignored (infinite values)
    }
    adapter = MockTestAdapter(fields=fields)
    empty_registry.register(adapter)

    # Setup Module simulation
    fake_mod = type(
        "mod", (), {"__file__": "/root/app/models.py", "UserPreferences": MockModel}
    )

    # Execute Scan
    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",
        module_iterator=lambda: {"app.models": fake_mod},
        adapter_registry=empty_registry,
        inspector=ConfigurableMockInspector(file_path="/root/app/models.py"),
    )

    # Assertions
    assert len(clean_config.decisions) == 3, (
        "Should create 3 decisions (Enum, Literal, Bool)"
    )

    # Helper to fetch decision by field name
    def get_decision(field):
        return next(
            (d for d in clean_config.decisions if d.target_field == field), None
        )

    # Check Enum
    d_enum = get_decision("sentiment")
    assert d_enum is not None
    assert set(d_enum.expected_values) == {"POS", "NEG"}
    assert d_enum.id == "MockModel.sentiment"

    # Check Literal
    d_literal = get_decision("category")
    assert d_literal is not None
    assert set(d_literal.expected_values) == {"A", "B"}

    # Check Bool
    d_bool = get_decision("is_active")
    assert d_bool is not None
    assert set(d_bool.expected_values) == {"True", "False"}

    # Check Ignored
    d_str = get_decision("ignored_field")
    assert d_str is None


# ==========================================
# 3. FILTERING & SCOPE LOGIC
# ==========================================


def test_scanner_ignores_site_packages(clean_config, empty_registry):
    """Verifies that the scanner ignores classes defined in 'site-packages', even if they appear in the module iterator."""
    adapter = MockTestAdapter(fields={"status": bool})
    empty_registry.register(adapter)

    fake_mod = type(
        "mod",
        (),
        {"__file__": "/root/app/venv/site-packages/lib.py", "LibModel": MockModel},
    )

    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",
        module_iterator=lambda: {"lib.external": fake_mod},
        adapter_registry=empty_registry,
        # Inspector confirms the file is in site-packages
        inspector=ConfigurableMockInspector(
            file_path="/root/app/venv/site-packages/lib.py"
        ),
    )

    assert len(clean_config.decisions) == 0, "Should ignore models in site-packages"


def test_scanner_ignores_files_outside_root_path(clean_config, empty_registry):
    """Verifies that the scanner ignores classes defined outside the user's configured root path (e.g., system libraries or other projects)."""
    adapter = MockTestAdapter(fields={"status": bool})
    empty_registry.register(adapter)

    fake_mod = type(
        "mod", (), {"__file__": "/opt/other/lib.py", "OtherModel": MockModel}
    )

    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",  # Restricting scan to /root/app
        module_iterator=lambda: {"other.lib": fake_mod},
        adapter_registry=empty_registry,
        inspector=ConfigurableMockInspector(file_path="/opt/other/lib.py"),
    )

    assert len(clean_config.decisions) == 0, (
        "Should ignore models defined outside root_path"
    )


# ==========================================
# 4. ERROR HANDLING & RESILIENCE
# ==========================================


def test_scanner_handles_inspector_failures(clean_config, empty_registry):
    """Verifies that the scanner skips specific classes gracefully if `inspect.getfile` raises an exception (common with built-ins or dynamic types)."""
    adapter = MockTestAdapter(fields={"status": bool})
    empty_registry.register(adapter)
    fake_mod = type(
        "mod", (), {"__file__": "/root/app/models.py", "BrokenModel": MockModel}
    )

    # Use an inspector configured to raise TypeError
    faulty_inspector = ConfigurableMockInspector(fail_getfile=True)

    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",
        module_iterator=lambda: {"app.models": fake_mod},
        adapter_registry=empty_registry,
        inspector=faulty_inspector,
    )

    assert len(clean_config.decisions) == 0, (
        "Should gracefully skip models that cannot be inspected"
    )


def test_scanner_handles_source_lines_failure(clean_config, empty_registry):
    """Verifies that if getting source lines fails (but getting file succeeds), the scanner still proceeds, defaulting line number to 0."""
    adapter = MockTestAdapter(fields={"status": bool})
    empty_registry.register(adapter)
    fake_mod = type(
        "mod", (), {"__file__": "/root/app/models.py", "NoSourceModel": MockModel}
    )

    class NoSourceInspector(ConfigurableMockInspector):
        def get_source_lines(self, obj):
            raise OSError("Source not available")

    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",
        module_iterator=lambda: {"app.models": fake_mod},
        adapter_registry=empty_registry,
        inspector=NoSourceInspector(file_path="/root/app/models.py"),
    )

    assert len(clean_config.decisions) == 1
    assert clean_config.decisions[0].line_number == 0


# ==========================================
# 5. IDEMPOTENCY
# ==========================================


def test_scanner_is_idempotent(clean_config, empty_registry):
    """Verifies that running the scanner multiple times does not duplicate decision rules in the configuration."""
    adapter = MockTestAdapter(fields={"status": bool})
    empty_registry.register(adapter)
    fake_mod = type(
        "mod", (), {"__file__": "/root/app/models.py", "RetryModel": MockModel}
    )

    inspector = ConfigurableMockInspector(file_path="/root/app/models.py")
    iterator = lambda: {"app.models": fake_mod}  # noqa: E731

    # Run 1
    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",
        module_iterator=iterator,
        adapter_registry=empty_registry,
        inspector=inspector,
    )
    assert len(clean_config.decisions) == 1

    # Run 2
    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",
        module_iterator=iterator,
        adapter_registry=empty_registry,
        inspector=inspector,
    )

    # Should still be 1
    assert len(clean_config.decisions) == 1
    assert clean_config.decisions[0].id == "MockModel.status"


# ==========================================
# 6. COMPLEX TYPES
# ==========================================


def test_scanner_handles_mixed_literal_types(clean_config, empty_registry):
    """Verifies that Literal fields containing non-string types (ints, bools) are correctly converted to string representations in expected_values."""
    fields = {"mixed_options": Literal[1, "two", True]}
    adapter = MockTestAdapter(fields=fields)
    empty_registry.register(adapter)
    fake_mod = type(
        "mod", (), {"__file__": "/root/app/models.py", "MixedModel": MockModel}
    )

    scan_pydantic_models(
        config=clean_config,
        root_path="/root/app",
        module_iterator=lambda: {"app.models": fake_mod},
        adapter_registry=empty_registry,
        inspector=ConfigurableMockInspector(file_path="/root/app/models.py"),
    )

    decision = clean_config.decisions[0]
    expected = set(decision.expected_values)

    # Note: string representation
    assert "1" in expected
    assert "two" in expected
    assert "True" in expected
