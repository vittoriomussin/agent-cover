"""Integration test for the Banking Agent.

This test makes REAL calls to OpenAI.
"""

import os

import pytest
from bank_agent import create_bank_agent


# Skip this test if no API key is present
@pytest.mark.skipif(
    not os.environ.get("OPENAI_API_KEY"),
    reason="Requires OpenAI API Key for real LLM execution",
)
def test_banking_intents_coverage():
    """Runs the agent with different inputs to trigger different tools.

    AgentCover will record:
    1. The Prompt Template rendering.
    2. The Tool Execution (get_balance / transfer_funds).
    3. The Decision Output (BALANCE_SHOWN / TRANSFER_DONE).
    """
    agent_executor = create_bank_agent()

    # Scenario 1: User wants to see balance
    # Expected Flow: LLM -> Calls 'get_balance' -> LLM -> Returns "BALANCE_SHOWN"
    result_1 = agent_executor.invoke({"input": "What is my balance for account 123?"})
    assert "BALANCE_SHOWN" in result_1["output"]

    # Scenario 2: User wants to transfer money
    # Expected Flow: LLM -> Calls 'transfer_funds' -> LLM -> Returns "TRANSFER_DONE"
    result_2 = agent_executor.invoke({"input": "Transfer 50 USD to account 456"})
    assert "TRANSFER_DONE" in result_2["output"]
