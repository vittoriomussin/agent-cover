"""Unit Tests for Prompt Instrumentation Logic.

This module validates the `PromptInstrumentor` class. It ensures that
init-time patching (definition) and execution-time patching work together.
"""

import os
from unittest.mock import patch

from agent_cover.instrumentation.prompts.patcher import PromptInstrumentor

# ==========================================
# 1. Helpers
# ==========================================


class MockContextManager:  # noqa: D101
    def is_active(self):  # noqa: D102
        return True


class MockFrame:  # noqa: D101
    def __init__(self, filename, lineno, function):  # noqa: D107
        self.filename = filename
        self.f_lineno = lineno
        self.f_lasti = 0
        self.f_globals = {"__name__": "my_app_module"}
        self.f_code = type("Code", (), {"co_filename": filename, "co_name": function})()
        self.f_back = None


class FakePromptTemplate:  # noqa: D101
    def __init__(self, template):  # noqa: D107
        self.template = template

    def format(self, **kwargs):  # noqa: D102
        return self.template.format(**kwargs)


# ==========================================
# 2. Patching Tests
# ==========================================


def test_prompt_instrumentation_full_flow(clean_registry):
    """Verifies the full instrumentation flow for Prompts."""
    # 1. Setup Mock Module
    fake_mod_name = "fake_lib.prompts"
    fake_module = type("module", (), {})()
    fake_module.FakePromptTemplate = FakePromptTemplate
    modules_map = {fake_mod_name: fake_module}

    # 2. Setup Targets
    targets = [
        {
            "module": fake_mod_name,
            "class_name": "FakePromptTemplate",
            "methods": ["format"],
        }
    ]

    # 3. Setup Stack Walker
    cwd = os.getcwd()
    mock_file_path = os.path.join(cwd, "my_app", "logic.py")

    def mock_stack_walker(start_frame=None):
        yield MockFrame(mock_file_path, lineno=42, function="create_prompt")

    # 4. Instrument
    instrumentor = PromptInstrumentor(
        registry=clean_registry,
        context_manager=MockContextManager(),
        module_iterator=lambda: modules_map,
        importer_func=lambda x: None,
        targets_provider=lambda: targets,
        stack_walker=mock_stack_walker,
    )
    instrumentor.instrument()

    # 5. Verify Patching
    assert getattr(FakePromptTemplate.__init__, "_ac_patched", False) is True

    # 6. Verify Definition Tracking
    prompt_instance = FakePromptTemplate(template="Hello {name}")
    assert len(clean_registry.definitions) == 1
    definition_id = list(clean_registry.definitions.keys())[0]
    assert "logic.py" in definition_id

    # 7. Verify Execution Tracking
    with patch("agent_cover.registry.get_registry", return_value=clean_registry):
        prompt_instance.format(name="World")

    assert definition_id in clean_registry.executions
