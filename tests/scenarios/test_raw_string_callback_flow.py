"""Tests for End-to-End Raw String Detection.

Verifies the pipeline: Static Scanner -> Registry Definition -> Callback Runtime Match -> Registry Execution.
"""

from agent_cover.instrumentation.callbacks import CoverageCallbackHandler
from agent_cover.instrumentation.raw_strings.scanner import scan_raw_string_prompts

# ==========================================
# 1. E2E DETECTION
# ==========================================

def test_raw_string_detection_end_to_end(clean_registry):
    """Verifies that a statically discovered variable is dynamically matched by the callback."""
    # 1. SETUP: Simulate Static Scan
    # Create a fake module with a prompt variable
    class FakeModule:
        __file__ = "/app/prompts.py"
        PROMPT_GREETING = "Hello user, welcome to {service}."
    
    # Run the scanner
    scan_raw_string_prompts(
        registry=clean_registry,
        root_path="/app",
        module_iterator=lambda: {"app.prompts": FakeModule},
        source_reader=lambda x: ['PROMPT_GREETING = "..."'] # Mock source lines
    )
    
    # Preliminary Check: Is definition in registry?
    assert any("PROMPT_GREETING" in k for k in clean_registry.definitions)
    
    # 2. RUNTIME: Simulate Callback Handler (LangChain style)
    handler = CoverageCallbackHandler(registry=clean_registry)
    
    # Simulate an LLM call using that formatted prompt
    # "Hello user, welcome to ChatGPT." matches the regex generated for PROMPT_GREETING
    handler.on_llm_start(
        serialized={}, 
        prompts=["System: Be nice.", "Hello user, welcome to ChatGPT."]
    )
    
    # 3. VERIFICATION: Execution must be recorded
    # Find the correct key
    target_key = [k for k in clean_registry.definitions if "PROMPT_GREETING" in k][0]
    assert target_key in clean_registry.executions