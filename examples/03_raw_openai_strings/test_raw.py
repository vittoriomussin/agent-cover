"""
Integration test for the Raw OpenAI Bot.
"""
import os
import pytest
from simple_bot import SimpleBot

@pytest.mark.skipif(
    not os.environ.get("OPENAI_API_KEY"), 
    reason="Requires OpenAI API Key"
)
def test_bot_classification_coverage():
    """
    This test verifies that AgentCover tracks prompt usage even with raw f-strings.
    """
    bot = SimpleBot()
    
    # 1. Positive Case
    # The formatted string "Classify this text: 'I love this'..." is sent to OpenAI.
    # AgentCover intercepts the call, matches it against the PROMPT_USER_TEMPLATE regex,
    # and marks the prompt as "Covered".
    result = bot.classify("I love this product")
    assert "POSITIVE" in result.upper()

    # 2. Negative Case (Just to exercise the code)
    result_neg = bot.classify("This is terrible")
    assert "NEGATIVE" in result_neg.upper()