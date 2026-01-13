"""Test Suite for the Discovery Module.

This module tests the `agent_cover.discovery` logic, which is responsible for
recursively scanning the file system, identifying Python files, and dynamically
importing them to trigger the registration of agents, tools, and prompts.

The tests are divided into two sections:
1.  **Core Logic**: Tests `discover_repository_modules` using mocks for file system
    walking and module importing. This ensures the logic (filtering, naming, error handling)
    is correct without touching the disk.
2.  **IO Wrappers**: Integration tests for `_default_walker` and `_default_importer`
    using temporary directories (`tmp_path`) to ensure they interact correctly with
    the real OS/Python runtime.
"""

import os
import sys
from unittest.mock import MagicMock, patch

from agent_cover.discovery import (
    _default_importer,
    _default_walker,
    discover_repository_modules,
)

# ==========================================
# 1. CORE LOGIC (Mocked FS & Imports)
# ==========================================

def test_discovery_happy_path():
    """Verifies that the discovery function finds valid Python files and triggers the importer.
    
    Scenario:
        - Root directory contains a 'src' folder with 'agent.py'.
    
    Expectation:
        - The importer function should be called with the correct dotted module name ('src.agent').
    """
    # 1. Mock File System Walker
    # Structure: /app -> src/ -> agent.py, README.md
    def mock_walker(path):
        yield ("/app/src", [], ["agent.py", "README.md"])

    # 2. Mock Importer
    mock_importer = MagicMock(return_value=True)

    # 3. Execution
    discover_repository_modules(
        root_path="/app",
        walker_func=mock_walker,
        importer_func=mock_importer
    )

    # 4. Verification
    # The logic calculates relpath: /app/src/agent.py relative to /app -> src/agent.py
    # Then converts to module notation: src.agent
    expected_full_path = os.path.join("/app/src", "agent.py")
    mock_importer.assert_called_with("src.agent", expected_full_path)


def test_discovery_module_name_resolution():
    """Verifies that nested file paths are correctly converted to dotted module names.
    
    Scenario:
        - File located deep in the tree: /app/context/utils/math.py
    
    Expectation:
        - Module name should be 'context.utils.math'.
    """
    def mock_walker(path):
        yield ("/app/context/utils", [], ["math.py"])

    mock_importer = MagicMock(return_value=True)

    discover_repository_modules(
        root_path="/app",
        walker_func=mock_walker,
        importer_func=mock_importer
    )

    expected_full_path = os.path.join("/app/context/utils", "math.py")
    mock_importer.assert_called_with("context.utils.math", expected_full_path)


def test_discovery_ignores_non_python_and_init():
    """Verifies that __init__.py files and non-Python files are ignored.
    
    Scenario:
        - Directory contains: __init__.py, script.sh, logic.py
    
    Expectation:
        - Only 'logic.py' should trigger an import.
    """
    def mock_walker(path):
        yield ("/app", [], ["__init__.py", "script.sh", "logic.py"])

    mock_importer = MagicMock(return_value=True)

    discover_repository_modules(
        root_path="/app",
        walker_func=mock_walker,
        importer_func=mock_importer
    )

    assert mock_importer.call_count == 1
    # Check the first argument of the first call
    args, _ = mock_importer.call_args
    assert args[0] == "logic"


def test_discovery_prunes_ignored_directories():
    """Verifies that forbidden directories (e.g., .git, venv) are modified in-place to prevent traversal.
    
    Scenario:
        - `os.walk` yields a list of directories including ignored ones.
    
    Expectation:
        - The `dirs` list passed to the walker should be filtered in-place, removing
          entries like '.git', 'venv', 'node_modules'.
    """
    # Simulate os.walk yielding (root, dirs, files)
    # We use a real list because discover_repository_modules modifies it in-place
    dirs_list = [".git", "src", "venv", "__pycache__", "node_modules", "site-packages"]
    
    def mock_walker(path):
        yield ("/app", dirs_list, [])

    discover_repository_modules(
        root_path="/app",
        walker_func=mock_walker,
        importer_func=MagicMock()
    )

    # Verification: Only allowed directories should remain
    assert "src" in dirs_list
    assert ".git" not in dirs_list
    assert "venv" not in dirs_list
    assert "node_modules" not in dirs_list
    assert "site-packages" not in dirs_list


def test_discovery_skips_already_loaded_modules():
    """Verifies that modules present in `sys.modules` are skipped to prevent re-importing.
    
    Scenario:
        - 'main' module is already loaded in sys.modules.
        - Walker finds 'main.py'.
    
    Expectation:
        - The importer function should NOT be called.
    """
    def mock_walker(path):
        yield ("/app", [], ["main.py"])

    mock_importer = MagicMock()

    # Patch sys.modules to simulate that 'main' is already loaded
    with patch.dict(sys.modules, {"main": "<module_obj>"}):
        discover_repository_modules(
            root_path="/app",
            walker_func=mock_walker,
            importer_func=mock_importer
        )

    mock_importer.assert_not_called()


def test_discovery_resilience_to_import_errors():
    """Verifies robustness against broken user code.
    
    Scenario:
        - First file ('broken.py') raises an ImportError/SyntaxError.
        - Second file ('valid.py') is correct.
    
    Expectation:
        - The process should catch the exception for the first file and proceed to the second.
        - It should not crash the test suite.
    """
    def mock_walker(path):
        yield ("/app", [], ["broken.py", "valid.py"])

    # Side effect: First call raises Error, second call returns True
    mock_importer = MagicMock(side_effect=[ImportError("Syntax error in user code"), True])

    discover_repository_modules(
        root_path="/app",
        walker_func=mock_walker,
        importer_func=mock_importer
    )

    # Ensure both attempts were made
    assert mock_importer.call_count == 2
    assert mock_importer.call_args_list[0][0][0] == "broken"
    assert mock_importer.call_args_list[1][0][0] == "valid"


# ==========================================
# 2. IO WRAPPERS (Real FS Interaction)
# ==========================================

def test_default_file_walker_real_fs(tmp_path):
    """Integration test for `_default_walker`.
    
    Scenario:
        - Create a temporary directory structure using `tmp_path`.
    
    Expectation:
        - The default walker (wrapping os.walk) should correctly find the files on disk.
    """
    # Setup: Create /subdir/hello.py
    d = tmp_path / "subdir"
    d.mkdir()
    p = d / "hello.py"
    p.write_text("print('hello')")

    # Execution
    iterator = _default_walker(str(tmp_path))
    results = list(iterator)

    # Verification: Search results for our file
    found = False
    for root, dirs, files in results:
        # Note: root is an absolute path, so we check if "subdir" is part of it
        if "subdir" in str(root) and "hello.py" in files:
            found = True
    
    assert found is True, "The default walker failed to find the created file on disk."


def test_default_importer_real_loading(tmp_path):
    """Integration test for `_default_importer`.
    
    Scenario:
        - Create a valid Python module on disk.
        - Attempt to import it using `_default_importer`.
    
    Expectation:
        - The module should be successfully imported.
        - The module should be available in `sys.modules`.
        - The attributes defined in the file should be accessible.
    """
    # 1. Create a real python module
    mod_name = "test_dynamic_mod_integration"
    file_path = tmp_path / f"{mod_name}.py"
    file_path.write_text("MY_VAR = 42\ndef hello(): pass")

    # 2. Run importer
    try:
        # We need to pass the absolute path as string
        result = _default_importer(mod_name, str(file_path))
        
        # 3. Verification
        assert result is True
        assert mod_name in sys.modules
        
        module = sys.modules[mod_name]
        assert hasattr(module, "MY_VAR")
        assert module.MY_VAR == 42
        assert hasattr(module, "hello")

    finally:
        # Cleanup: Remove from sys.modules to avoid polluting other tests
        sys.modules.pop(mod_name, None)


def test_default_importer_handles_bad_path():
    """Verifies that `_default_importer` handles non-existent paths gracefully.
    
    Expectation:
        - It should return False.
        - It should not raise an exception.
    """
    result = _default_importer("bad_mod", "/path/does/not/exist.py")
    assert result is False