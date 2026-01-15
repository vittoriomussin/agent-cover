"""Scenario Tests for Streaming Safety.

This module validates critical stability scenarios involving Generators and Iterators.
It ensures that the instrumentation layer is transparent and does not accidentally
consume or break data streams meant for the user application.
"""

from unittest.mock import MagicMock

from agent_cover.instrumentation.llm_providers.patcher import LLMProviderInstrumentor

# ==========================================
# 1. GENERATOR CONSUMPTION SAFETY
# ==========================================


def test_llm_instrumentor_does_not_consume_generator():
    """CRITICAL SAFETY TEST: Preservation of Generator Data.

    Scenario:
        1. An LLM Provider returns a Python Generator (simulating streaming tokens).
        2. The Instrumentor intercepts the call.
        3. The Instrumentor attempts to extract the payload.

    Expected Result:
        - The Instrumentor must detect that the result is a generator/iterator.
        - It must NOT iterate over it to extract text (or it must clone it properly).
        - The return value to the user MUST yield all original items.
        - If the user receives an empty list, the test fails (Data Loss Bug).
    """

    # 1. Simulate a streaming response source
    def fake_llm_stream():
        yield "Hello"
        yield " "
        yield "World"

    fake_mod = MagicMock()
    # Note: We create a FRESH generator for the return value
    fake_mod.create = MagicMock(side_effect=fake_llm_stream)

    # 2. Setup Instrumentor with a dummy extractor
    # The extractor simulates a failure to read the generator
    # (or simply returning None if it respects types)
    mock_extractor = MagicMock()
    mock_extractor.extract.return_value = None

    inst = LLMProviderInstrumentor(
        module_iterator=lambda: {"openai": fake_mod},
        targets_provider=lambda: [
            {"module": "openai", "class_name": "create", "params": {"type": "function"}}
        ],
        extractors=[mock_extractor],
    )
    inst.instrument()

    # 3. User Call (The application executes the LLM call)
    result_stream = fake_mod.create()

    # 4. VERIFICATION
    # The user application consumes the stream here.
    content = list(result_stream)

    # Assertion: No data loss occurred.
    # If content is [], it means the instrumentor consumed the stream internally.
    assert content == [
        "Hello",
        " ",
        "World",
    ], "CRITICAL: Instrumentor consumed the stream unexpectedly!"
