"""Instrumentation Tests for PromptFlow Runtime.

This module tests the patching mechanisms for PromptFlow's runtime components:
1. `render_jinja_template`: Ensures runtime rendering maps back to static files.
2. `@tool` decorator: Ensures python tools are tracked during execution.
"""

from agent_cover.instrumentation.promptflow.patcher import PromptFlowInstrumentor

# ==========================================
# 1. Mocks & Helpers
# ==========================================


class MockPFModule:
    """Simulates promptflow.tools.common and promptflow.core."""

    def render_jinja_template(self, template, **kwargs):  # noqa: D102
        return template.replace("{{ name }}", kwargs.get("name", ""))

    def tool(self, func=None, **kwargs):
        """Simulates the @tool decorator factory."""
        if func and callable(func):
            return func

        def wrapper(f):
            return f

        return wrapper


# ==========================================
# 2. Render Patching Tests
# ==========================================


def test_pf_patcher_render_lifecycle(clean_registry):
    """Verifies render_jinja_template patching mechanics.

    Scenario:
        1. We register a static ID for a specific template content.
        2. We call the patched render function with that content.
        3. The patcher should detect the content match and register execution.
    """
    # 1. Setup Registry (Simulate Static Scan)
    template_content = "Hello {{ name }}!"
    static_id = "FILE:/app/greeting.jinja2"

    clean_registry.register_content_map(template_content, static_id)
    clean_registry.register_definition(static_id, "PROMPT", {})

    # 2. Setup Mock Module
    mock_mod = MockPFModule()
    modules_map = {"promptflow.tools.common": mock_mod}

    # 3. Instrument
    inst = PromptFlowInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: modules_map,
        importer_func=lambda x: None,
        targets_provider=lambda: [
            {
                "module": "promptflow.tools.common",
                "class_name": "render_jinja_template",
                "params": {"type": "render"},
            }
        ],
    )
    inst.instrument()

    # 4. Execute
    result = mock_mod.render_jinja_template(template_content, name="World")

    # 5. Verify
    assert result == "Hello World!"
    assert static_id in clean_registry.executions


# ==========================================
# 3. Tool Decorator Tests
# ==========================================


def test_pf_patcher_tool_decorator(clean_registry):
    """Verifies @tool decorator patching.

    Should track definition (when decorated) and execution (when called).
    """
    mock_mod = MockPFModule()
    modules_map = {"promptflow.core": mock_mod}

    inst = PromptFlowInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: modules_map,
        importer_func=lambda x: None,
        targets_provider=lambda: [
            {
                "module": "promptflow.core",
                "class_name": "tool",
                "params": {"type": "decorator"},
            }
        ],
    )
    inst.instrument()

    # Define User Tool using patched decorator
    @mock_mod.tool
    def my_custom_tool(x):
        return x * 2

    # Verify Definition Registration
    defs = clean_registry.definitions
    tool_id = next((k for k in defs if "my_custom_tool" in k), None)
    assert tool_id is not None
    # FIXED: Registry stores 'kind' parameter under the key 'type'
    assert defs[tool_id]["type"] == "TOOL"

    # Verify Execution Registration
    result = my_custom_tool(10)
    assert result == 20
    assert tool_id in clean_registry.executions


def test_pf_patcher_tool_decorator_partial(clean_registry):
    """Verifies @tool(name="...") factory pattern.

    Ensures the patcher handles partial application correctly.
    """
    mock_mod = MockPFModule()
    modules_map = {"promptflow.core": mock_mod}

    inst = PromptFlowInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: modules_map,
        targets_provider=lambda: [
            {
                "module": "promptflow.core",
                "class_name": "tool",
                "params": {"type": "decorator"},
            }
        ],
    )
    inst.instrument()

    # Simulate @tool(name="custom") behavior
    def raw_func():
        pass

    # Factory call -> wrapper -> decorated function
    wrapper_factory = mock_mod.tool(name="custom_name")
    wrapper_factory(raw_func)

    # Verify definition was captured
    defs = clean_registry.definitions
    assert any("raw_func" in k for k in defs)
