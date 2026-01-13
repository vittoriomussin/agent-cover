# /root/agent-cover/conftest.py
import sys
import os

# 1. Aggiungi la cartella 'src' al Python Path (MANTIENI QUESTO)
# Questo assicura che "import agent_cover" funzioni nei test
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "src")))

# 2. RIMUOVI O COMMENTA QUESTA RIGA (CAUSA IL CONFLITTO)
# pytest_plugins = ["agent_cover.plugin"]

import pytest
from unittest.mock import MagicMock
from agent_cover.registry import AgentRegistry, _global_registry

pytest_plugins = ["pytester"]  # Enables the 'pytester' fixture

@pytest.fixture
def clean_registry():
    """Provides a fresh registry for each test and cleans up the global one."""
    # 1. Create fresh instance
    registry = AgentRegistry()
    
    # 2. Reset the global singleton (crucial for tests that rely on import side-effects)
    _global_registry.clear()
    
    yield registry
    
    # 3. Cleanup
    registry.clear()
    _global_registry.clear()

@pytest.fixture
def mocker(pytestconfig):
    """Backwards compatibility for pytest-mock if not automatically loaded."""
    from unittest.mock import patch
    return patch

@pytest.fixture
def mock_module_iterator():
    """Helper to inject fake modules into instrumentors."""
    def _create(modules_dict):
        return lambda: modules_dict
    return _create


import pytest
from importlib.metadata import version, PackageNotFoundError
from packaging.version import parse as parse_version

def get_installed_version(package_name):
    try:
        return parse_version(version(package_name))
    except PackageNotFoundError:
        return None

# --- Marker Custom per le versioni ---
# Esempio: @pytest.mark.min_version("langchain", "0.1.0")

def pytest_configure(config):
    config.addinivalue_line(
        "markers", "min_version(package, version): skip test if package version is lower"
    )
    config.addinivalue_line(
        "markers", "max_version(package, version): skip test if package version is higher"
    )

@pytest.fixture(autouse=True)
def check_version_constraints(request):
    """Fixture automatica che controlla i marker di versione su ogni test."""
    
    # Controllo min_version
    marker_min = request.node.get_closest_marker("min_version")
    if marker_min:
        pkg, min_v = marker_min.args
        installed = get_installed_version(pkg)
        if not installed or installed < parse_version(min_v):
            pytest.skip(f"Skipped: {pkg} version {installed} < {min_v}")

    # Controllo max_version
    marker_max = request.node.get_closest_marker("max_version")
    if marker_max:
        pkg, max_v = marker_max.args
        installed = get_installed_version(pkg)
        if not installed or installed >= parse_version(max_v):
            pytest.skip(f"Skipped: {pkg} version {installed} >= {max_v}")