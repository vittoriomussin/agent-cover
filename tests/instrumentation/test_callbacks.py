"""Tests for the Callback Handler module.

This module verifies the integration with LangChain's callback system.
It ensures that:
1. `on_llm_start` correctly detects 'Raw Strings' (global variables) by matching
   the prompt text against registered Regex patterns.
2. `on_chat_model_start` correctly extracts content from Message objects and
   performs the same Raw String detection.
3. `on_llm_end` and `on_chain_end` correctly siphon the generated text/data
   to the OutputAnalyzer for business logic verification.
"""

from unittest.mock import MagicMock

from agent_cover.instrumentation.callbacks import CoverageCallbackHandler
from agent_cover.registry import AgentRegistry

# ==========================================
# 1. RAW STRING DETECTION (INPUTS)
# ==========================================

def test_callback_detects_raw_string_usage():
    """Verifies that `on_llm_start` detects strings matching registered regex patterns.

    Scenario:
        The scanner has previously identified a global variable `PROMPT_SYS`
        and registered a regex for it. The runtime callback receives text
        that matches this regex.

    Expected:
        The registry should record an execution for that specific definition ID.
    """
    registry = AgentRegistry()
    canonical_id = "raw_prompt_id"
    
    # 1. Simulate a definition registered by the RawStringScanner
    registry.register_definition(
        key=canonical_id, 
        kind="PROMPT", 
        metadata={
            "class": "StringConstant",
            # Regex that matches "System: You are..." ignoring whitespace differences
            "regex_pattern": r"System:\s+You\s+are" 
        }
    )
    
    handler = CoverageCallbackHandler(registry=registry)
    
    # 2. Simulate the start of an LLM call with a matching prompt
    handler.on_llm_start(
        serialized={}, 
        prompts=["System: You are a bot."]
    )
    
    # 3. Assert execution is recorded
    assert canonical_id in registry.executions

def test_callback_chat_model_handling():
    """Verifies that `on_chat_model_start` extracts content from Message objects.

    LangChain Chat Models pass a list of Message objects (e.g., HumanMessage),
    not simple strings. The handler must extract `.content` before regex matching.
    """
    registry = AgentRegistry()
    canonical_id = "chat_prompt_id"
    
    # 1. Register definition with regex AND the required class metadata
    registry.register_definition(
        key=canonical_id,
        kind="PROMPT",
        metadata={
            "class": "StringConstant",  # <--- FIX: Required for _check_raw_strings
            "regex_pattern": r"Hello\s+AI"
        }
    )
    
    handler = CoverageCallbackHandler(registry=registry)
    
    # 2. Create a Mock Message object (simulating langchain.schema.HumanMessage)
    mock_message = MagicMock()
    mock_message.content = "Hello AI, how are you?"
    
    # 3. Trigger callback (LangChain passes a list of lists of messages)
    handler.on_chat_model_start(
        serialized={},
        messages=[[mock_message]]
    )
    
    # 4. Assert execution is recorded
    assert canonical_id in registry.executions

def test_callback_ignores_unmatched_strings():
    """Verifies that prompts not matching any regex are ignored."""
    registry = AgentRegistry()
    registry.register_definition(
        key="specific_prompt",
        kind="PROMPT",
        metadata={
            "class": "StringConstant", # <--- FIX: Required to ensure the regex logic actually runs
            "regex_pattern": r"Must\s+Match\s+This"
        }
    )
    
    handler = CoverageCallbackHandler(registry=registry)
    
    handler.on_llm_start(serialized={}, prompts=["Completely different text"])
    
    assert len(registry.executions) == 0

# ==========================================
# 2. OUTPUT ANALYSIS (GENERATIONS)
# ==========================================

def test_callback_analyzes_llm_output():
    """Verifies that the LLM output is passed to the Analyzer.

    Scenario:
        The LLM finishes generation. `on_llm_end` receives an `LLMResult`.
    
    Expected:
        The text content of the generation is extracted and passed to
        `analyzer.analyze()`.
    """
    # 1. Setup Mock Analyzer
    mock_analyzer = MagicMock()
    handler = CoverageCallbackHandler(analyzer=mock_analyzer)
    
    # 2. Simulate LangChain LLMResult object structure
    # Structure: response.generations = [[Generation(text="..."), ...]]
    mock_generation = MagicMock()
    mock_generation.text = "The operation was successful."
    
    mock_response = MagicMock()
    mock_response.generations = [[mock_generation]]
    
    # 3. Trigger callback
    handler.on_llm_end(mock_response)
    
    # 4. Assert Analyzer was called with the generated text
    mock_analyzer.analyze.assert_called_with("The operation was successful.")

def test_callback_analyzes_chain_output():
    """Verifies that final chain outputs are passed to the Analyzer.

    Scenario:
        An Agent or Chain finishes execution (`on_chain_end`).
    
    Expected:
        The output dictionary is passed to `analyzer.analyze()`.
    """
    mock_analyzer = MagicMock()
    handler = CoverageCallbackHandler(analyzer=mock_analyzer)
    
    outputs = {"output": "Final answer", "intermediate_steps": []}
    
    handler.on_chain_end(outputs)
    
    mock_analyzer.analyze.assert_called_with(outputs)