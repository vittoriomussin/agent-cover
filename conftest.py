"""Global Pytest Configuration and Fixtures.

This module sets up the testing environment for the AgentCover suite.
It handles:
1.  Python path injection for source discovery.
2.  Global fixtures for registry isolation and dependency injection.
3.  Custom markers for conditional skipping based on package versions.

Attributes:
    pytest_plugins (list): Enables the `pytester` plugin for end-to-end testing.
"""

import os
import sys
from importlib.metadata import PackageNotFoundError, version
from typing import Callable, Generator, Optional
from unittest.mock import patch

import pytest
from packaging.version import Version
from packaging.version import parse as parse_version

# Ensure 'src' is in the path so 'import agent_cover' works during tests
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "src")))

from agent_cover.registry import AgentRegistry, _global_registry

# Enable the 'pytester' fixture for plugin testing
pytest_plugins = ["pytester"]


@pytest.fixture
def clean_registry() -> Generator[AgentRegistry, None, None]:
    """Provides a fresh, isolated AgentRegistry for each test.

    This fixture creates a new registry instance and clears the global singleton
    to prevent state leakage between tests (e.g., counters, execution sets).

    Yields:
        AgentRegistry: A clean instance of the registry.
    """
    # 1. Create fresh instance
    registry = AgentRegistry()

    # 2. Reset the global singleton (crucial for side-effect heavy tests)
    _global_registry.clear()

    yield registry

    # 3. Teardown / Cleanup
    registry.clear()
    _global_registry.clear()


@pytest.fixture
def mocker(pytestconfig: pytest.Config) -> Callable:
    """Provides a compatibility shim for `unittest.mock.patch`.

    This is a fallback for environments where `pytest-mock` might not be installed
    configured standardly.

    Args:
        pytestconfig: The pytest configuration object.

    Returns:
        Callable: The `unittest.mock.patch` function.
    """
    return patch


@pytest.fixture
def mock_module_iterator() -> Callable[[dict], Callable[[], dict]]:
    """Factory fixture to inject fake modules into instrumentors.

    Used to simulate `sys.modules` without actually modifying the runtime.

    Returns:
        Callable: A factory function that takes a dict of modules and returns
        a lambda suitable for `instrument_all(module_iterator=...)`.
    """

    def _create(modules_dict: dict) -> Callable[[], dict]:
        return lambda: modules_dict

    return _create


def _get_installed_version(package_name: str) -> Optional[Version]:
    """Retrieves the installed version of a package safely.

    Args:
        package_name (str): The name of the package (e.g., 'langchain').

    Returns:
        Optional[Version]: The parsed version object, or None if not installed.
    """
    try:
        return parse_version(version(package_name))
    except PackageNotFoundError:
        return None


def pytest_configure(config: pytest.Config) -> None:
    """Registers custom markers with Pytest.

    Args:
        config (pytest.Config): The pytest configuration object.
    """
    config.addinivalue_line(
        "markers",
        "min_version(package, version): Skip test if installed package version is lower than specified.",
    )
    config.addinivalue_line(
        "markers",
        "max_version(package, version): Skip test if installed package version is higher than or equal to specified.",
    )


@pytest.fixture(autouse=True)
def check_version_constraints(request: pytest.FixtureRequest) -> None:
    """Automatically checks version markers to skip tests dynamically.

    This fixture runs automatically (`autouse=True`) before every test.
    It inspects if the test is decorated with `@pytest.mark.min_version` or
    `@pytest.mark.max_version` and skips execution if the environment does not match.

    Args:
        request (pytest.FixtureRequest): The request object containing test metadata.
    """
    # Check min_version
    marker_min = request.node.get_closest_marker("min_version")
    if marker_min:
        pkg, min_v = marker_min.args
        installed = _get_installed_version(pkg)
        if not installed or installed < parse_version(min_v):
            pytest.skip(f"Skipped: {pkg} version {installed} < {min_v}")

    # Check max_version
    marker_max = request.node.get_closest_marker("max_version")
    if marker_max:
        pkg, max_v = marker_max.args
        installed = _get_installed_version(pkg)
        if not installed or installed >= parse_version(max_v):
            pytest.skip(f"Skipped: {pkg} version {installed} >= {max_v}")
