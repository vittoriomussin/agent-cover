"""Pytest Fixtures for Scenario Tests.

This module sets up a simulated environment with "fake" agents and tools,
injecting them into the instrumentation machinery without affecting the
real `sys.modules` or requiring external libraries like LangChain.
"""

import asyncio

import pytest

from agent_cover.context import get_global_context_manager
from agent_cover.instrumentation.agents.patcher import AgentInstrumentor
from agent_cover.instrumentation.tools.patcher import ToolInstrumentor


@pytest.fixture
def instrumentation_env(clean_registry):
    """Creates an isolated environment with instrumented Fake Agents and Tools.

    It performs the following:
    1. Defines Sync/Async Agent and Tool classes.
    2. Mocks `sys.modules` to simulate a library (`fake_lib`).
    3. Initializes and runs `AgentInstrumentor` and `ToolInstrumentor`.
    4. Returns the patched classes ready for scenario testing.
    """

    # 1. Define base classes: Green (Sync) and Blue (Async)
    class SyncTool:
        name = "sync_tool"

        def run(self, q):
            return f"sync_result:{q}"

    class AsyncTool:
        name = "async_tool"

        async def arun(self, q):
            await asyncio.sleep(0.01)  # Simulate I/O
            return f"async_result:{q}"

    class SyncAgent:
        def invoke(self, q, tool):
            return tool.run(q)

    class AsyncAgent:
        async def ainvoke(self, q, tool):
            return await tool.arun(q)

    # 2. Mock sys.modules for dependency injection
    mock_modules = {
        "fake_lib": type(
            "mod",
            (),
            {
                "SyncAgent": SyncAgent,
                "AsyncAgent": AsyncAgent,
                "SyncTool": SyncTool,
                "AsyncTool": AsyncTool,
            },
        )
    }

    # 3. Configure Instrumentors
    agent_inst = AgentInstrumentor(
        registry=clean_registry,
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {
                "module": "fake_lib",
                "class_name": "SyncAgent",
                "methods": {"invoke": "sync"},
            },
            {
                "module": "fake_lib",
                "class_name": "AsyncAgent",
                "methods": {"ainvoke": "async"},
            },
        ],
    )

    tool_inst = ToolInstrumentor(
        registry=clean_registry,
        context_manager=get_global_context_manager(),  # CRITICAL: Share the same context manager!
        module_iterator=lambda: mock_modules,
        targets_provider=lambda: [
            {"module": "fake_lib", "class_name": "SyncTool", "methods": ["run"]},
            {"module": "fake_lib", "class_name": "AsyncTool", "methods": ["arun"]},
        ],
    )

    # 4. Apply Patches
    agent_inst.instrument()
    tool_inst.instrument()

    # Return patched classes ready to use
    return {
        "SyncAgent": SyncAgent,
        "AsyncAgent": AsyncAgent,
        "SyncTool": SyncTool,
        "AsyncTool": AsyncTool,
        "registry": clean_registry,
    }
