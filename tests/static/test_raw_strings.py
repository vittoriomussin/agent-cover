"""Test Suite for AgentCover - Raw String Heuristics.

This module tests the `agent_cover.instrumentation.raw_strings` package.
It covers two main areas:
1.  **Regex Generation**: Verifying that Python string templates (including f-strings)
    are correctly converted into robust Regex patterns for runtime matching.
2.  **Scanner Logic**: Verifying that the discovery mechanism correctly identifies
    variables based on naming conventions (prefixes/suffixes), filters out irrelevant
    data (short strings, external libs), and calculates line numbers correctly.

Test Strategy:
    - Unit tests for `_create_robust_regex` with various edge cases.
    - Integration tests for `scan_raw_string_prompts` using dependency injection
      (mocking module iteration and file reading) to avoid file system dependencies.
"""

import re

import pytest

from agent_cover.instrumentation.raw_strings.scanner import (
    _create_robust_regex,
    scan_raw_string_prompts,
    set_custom_prefixes,
    set_custom_suffixes,
)
from agent_cover.registry import AgentRegistry


# Fixture to provide a fresh registry for each test
@pytest.fixture
def clean_registry():
    """Returns a fresh AgentRegistry instance."""
    return AgentRegistry()

# ==========================================
# 1. REGEX GENERATION LOGIC
# ==========================================

def test_regex_generation_basic_string():
    """Verifies that a simple string is converted into a matching regex."""
    text = "Hello World"
    regex = _create_robust_regex(text)
    
    # The regex should match the original string
    assert re.search(regex, "Hello World")
    # It should not match unrelated strings
    assert not re.search(regex, "Goodbye World")

def test_regex_generation_f_strings_variables():
    """Verifies that f-string placeholders (e.g., {name}) are converted to wildcards.
    
    The heuristic assumes that `{var}` in a static string means a variable 
    substitution will happen at runtime. The regex should replace `{...}` with `.*?`.
    """
    definition = "Hello {user}, welcome to {place}."
    regex = _create_robust_regex(definition)
    
    # Runtime Case 1: Standard substitution
    runtime_output = "Hello Mario, welcome to Italy."
    assert re.search(regex, runtime_output)
    
    # Runtime Case 2: Different substitution
    runtime_output_2 = "Hello Administrator, welcome to Dashboard."
    assert re.search(regex, runtime_output_2)
    
    # Negative Case: Structure mismatch
    assert not re.search(regex, "Hello Mario, goodbye.")

def test_regex_generation_escapes_special_chars():
    """Verifies that regex special characters present in the prompt text are properly escaped so they are treated as literals."""
    # '?' and '()' are special regex characters
    definition = "Are you sure? (y/n)"
    regex = _create_robust_regex(definition)
    
    # Verify the generated regex contains escaped versions (implementation detail check)
    # Note: re.escape might behave differently across python versions, 
    # so we primarily check if it matches the literal string.
    assert re.search(regex, "Are you sure? (y/n)")
    
    # Ensure '?' is not treated as a quantifier (optional character)
    # "Are you sure (y/n)" (missing ?) should NOT match if ? is literal
    # However, since we use .*? for variables, we must ensure strict matching context
    assert not re.search(f"^{regex}$", "Are you sure (y/n)")

def test_regex_generation_handles_whitespace_variance():
    r"""Verifies that the regex is flexible regarding whitespace.

    Developers often define prompts using multi-line strings (`'''...'''`), 
    but the LLM might receive them flattened or with different indentation.
    The regex should use `\s+` instead of literal spaces/newlines.
    """
    definition = """
    System:
    You are a helpful bot.
    """
    regex = _create_robust_regex(definition)
    
    # Case A: Runtime has everything on one line
    runtime_flat = "System: You are a helpful bot."
    assert re.search(regex, runtime_flat.strip())
    
    # Case B: Runtime preserves newlines
    runtime_multiline = "System:\nYou are a helpful bot."
    assert re.search(regex, runtime_multiline)

def test_regex_generation_empty_input():
    """Verifies behavior with empty or whitespace-only input."""
    assert _create_robust_regex("") == ""
    assert _create_robust_regex("   ") == ""

# ==========================================
# 2. SCANNER DISCOVERY LOGIC
# ==========================================

def test_scanner_finds_matching_variables(clean_registry):
    """Verifies that the scanner identifies variables starting with default prefixes (PROMPT_) and registers them correctly in the registry."""
    # 1. Setup: Create a Mock Module
    # We simulate a module loaded in memory
    class DummyModule:
        __file__ = "/app/src/my_prompts.py" # Simulated file path
        PROMPT_MAIN = "You are a helpful assistant." # Valid target
        OTHER_VAR = "Ignore me" # Invalid: Wrong prefix
    
    # 2. Dependency Injection: Module Iterator
    # Instead of scanning real sys.modules, we inject our dummy
    module_iter = lambda: {"my_app.prompts": DummyModule} #noqa: E731
    
    # 3. Dependency Injection: Source Reader
    # We mock reading the file to return lines for line number resolution
    def mock_source_reader(filepath):
        return [
            "import os",
            "",
            'PROMPT_MAIN = "You are a helpful assistant."', # Line 3
            'OTHER_VAR = "Ignore me"'
        ]

    # 4. Execution
    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app", # Must match the __file__ prefix
        module_iterator=module_iter,
        source_reader=mock_source_reader
    )

    # 5. Assertions
    defs = clean_registry.definitions
    
    # Check if we found any definition containing the variable name
    found_entry = None
    for key, val in defs.items():
        if "PROMPT_MAIN" in key:
            found_entry = val
            break
            
    assert found_entry is not None, "PROMPT_MAIN was not registered"
    assert found_entry["line_number"] == 3
    assert found_entry["raw_content"] == "You are a helpful assistant."
    
    # Ensure unrelated variables were ignored
    assert not any("OTHER_VAR" in k for k in defs)

def test_scanner_heuristics_ignore_short_strings(clean_registry):
    """Verifies the heuristic that ignores strings shorter than 10 characters.

    This prevents false positives on variables like `PROMPT_ID = "1"`.
    """
    class ShortModule:
        __file__ = "/app/src/short.py"
        PROMPT_TOO_SHORT = "Hi" # < 10 chars
        PROMPT_JUST_RIGHT = "Hello World" # > 10 chars

    # FIX: Must provide source code lines so line number discovery succeeds
    mock_lines = [
        'PROMPT_TOO_SHORT = "Hi"',
        'PROMPT_JUST_RIGHT = "Hello World"'
    ]

    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app",
        module_iterator=lambda: {"app.short": ShortModule},
        source_reader=lambda x: mock_lines
    )
    
    defs = clean_registry.definitions
    assert not any("PROMPT_TOO_SHORT" in k for k in defs)
    assert any("PROMPT_JUST_RIGHT" in k for k in defs)

def test_scanner_heuristics_ignore_non_strings(clean_registry):
    """Verifies that the scanner ignores variables that match the prefix but are not strings (e.g. Dicts, Integers)."""
    class TypeModule:
        __file__ = "/app/src/types.py"
        PROMPT_CONFIG = {"key": "val"} # Dict
        PROMPT_TIMEOUT = 30 # Int
        PROMPT_VALID = "Valid string content"

    # FIX: Must provide source code lines
    mock_lines = [
        'PROMPT_CONFIG = {"key": "val"}',
        'PROMPT_TIMEOUT = 30',
        'PROMPT_VALID = "Valid string content"'
    ]

    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app",
        module_iterator=lambda: {"app.types": TypeModule},
        source_reader=lambda x: mock_lines
    )
    
    defs = clean_registry.definitions
    keys = list(defs.keys())
    
    assert not any("PROMPT_CONFIG" in k for k in keys)
    assert not any("PROMPT_TIMEOUT" in k for k in keys)
    assert any("PROMPT_VALID" in k for k in keys)

def test_scanner_ignores_external_libraries(clean_registry):
    """Verifies that the scanner ignores modules located in `site-packages` or outside the configured `root_path`."""
    class LibModule:
        # File is inside site-packages
        __file__ = "/usr/lib/python/site-packages/lib.py" 
        PROMPT_LIB = "Library prompt that should be ignored"
        
    class OutsideModule:
        # File is outside the scan root (/app)
        __file__ = "/etc/scripts/script.py"
        PROMPT_OUT = "Outside prompt"

    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app", # We only scan /app
        module_iterator=lambda: {"ext.lib": LibModule, "ext.script": OutsideModule},
        source_reader=lambda x: []
    )
    
    assert len(clean_registry.definitions) == 0

def test_scanner_custom_prefixes_and_suffixes(clean_registry):
    """Verifies that the user can register custom prefixes and suffixes via the configuration API."""
    # 1. Configure custom hooks
    set_custom_prefixes(["MY_BOT_"])
    set_custom_suffixes(["_TEMPLATE_V2"])
    
    class CustomModule:
        __file__ = "/app/src/custom.py"
        # Matches custom prefix
        MY_BOT_GREETING = "Welcome human."
        # Matches custom suffix
        EMAIL_BODY_TEMPLATE_V2 = "Dear {user}, ..."
        # Matches default prefix (should still work)
        PROMPT_DEFAULT = "Standard prompt."
        # No match
        RANDOM_VAR = "Ignore me."

    # FIX: Must provide source code lines
    mock_lines = [
        'MY_BOT_GREETING = "Welcome human."',
        'EMAIL_BODY_TEMPLATE_V2 = "Dear {user}, ..."',
        'PROMPT_DEFAULT = "Standard prompt."',
        'RANDOM_VAR = "Ignore me."'
    ]

    # 2. Run scan
    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app",
        module_iterator=lambda: {"app.custom": CustomModule},
        source_reader=lambda x: mock_lines
    )
    
    # 3. Verify
    keys = clean_registry.definitions.keys()
    assert any("MY_BOT_GREETING" in k for k in keys)
    assert any("EMAIL_BODY_TEMPLATE_V2" in k for k in keys)
    assert any("PROMPT_DEFAULT" in k for k in keys)
    assert not any("RANDOM_VAR" in k for k in keys)

def test_scanner_line_number_resolution(clean_registry):
    """Verifies the `_find_variable_line_number` logic via integration.

    It simulates a file content and checks if the correct line is assigned.
    """
    class LineModule:
        __file__ = "/app/src/lines.py"
        PROMPT_A = "A" * 20
        PROMPT_B = "B" * 20

    def mock_reader(filepath):
        # Simulating a file content
        return [
            "# Comment",             # Line 1
            "import something",      # Line 2
            "",                      # Line 3
            'PROMPT_A = "AAAA..."',  # Line 4
            '   PROMPT_B = "BBB"'    # Line 5 (indented)
        ]

    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app",
        module_iterator=lambda: {"app.lines": LineModule},
        source_reader=mock_reader
    )
    
    defs = clean_registry.definitions
    
    # Find entries
    entry_a = next(v for k, v in defs.items() if "PROMPT_A" in k)
    entry_b = next(v for k, v in defs.items() if "PROMPT_B" in k)
    
    assert entry_a["line_number"] == 4
    assert entry_b["line_number"] == 5


def test_scanner_ignores_local_scope_variables(clean_registry):
    """CONFIRMATION TEST: Verifies that the current scanner implementation intentionally ignores variables defined within local function scopes.
    
    Current Architecture: 
        The scanner uses `vars(module)` which only inspects the global namespace.
        It does not parse the AST (Abstract Syntax Tree), so local variables are invisible.
        
    Expected Behavior:
        - Global variables matching the prefix ARE found.
        - Local variables matching the prefix are NOT found.
    """
    # 1. Mock a module with mixed scopes
    class LocalScopeModule:
        __file__ = "/app/src/local.py"
        
        # This is global, must be detected
        PROMPT_GLOBAL = "I am global and visible"

        def my_function(self):
            # This is local, currently invisible to vars(module)
            # TODO: Future Feature - Implement AST parsing to support local variable discovery
            PROMPT_LOCAL = "I am hidden inside a function"
            return PROMPT_LOCAL

    # 2. Mock source lines (required for line number resolution)
    mock_lines = [
        'PROMPT_GLOBAL = "I am global and visible"',
        'def my_function():',
        '    # TODO: Support this in v2.0',
        '    PROMPT_LOCAL = "I am hidden inside a function"'
    ]

    # 3. Run Scanner
    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app",
        module_iterator=lambda: {"app.local": LocalScopeModule},
        source_reader=lambda x: mock_lines
    )
    
    # 4. Assertions
    defs = clean_registry.definitions
    keys = list(defs.keys())

    # The global variable must be present
    assert any("PROMPT_GLOBAL" in k for k in keys), "Should detect global constants"
    
    # The local variable must NOT be present (Current Limitation)
    assert not any("PROMPT_LOCAL" in k for k in keys), \
        "Should NOT detect local variables (Scanner does not support AST parsing yet)"