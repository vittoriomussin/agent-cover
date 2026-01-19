"""Banking Agent implementation using LangChain and OpenAI.

This agent is designed to use tools to fetch balances or transfer funds.
"""

import os

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain.tools import tool
from langchain_core.prompts import ChatPromptTemplate

# We use the standard ChatOpenAI model
from langchain_openai import ChatOpenAI

# 1. Tool Definitions
# AgentCover will track these via the @tool decorator.
# They are only recorded if the LLM *decides* to call them inside the loop.


@tool
def get_balance(account_id: str) -> str:
    """Useful to get the balance of a specific account. Returns the amount."""
    # In a real app, this would query a DB.
    return "1000 USD"


@tool
def transfer_funds(amount: int, to_account: str) -> str:
    """Useful to transfer money to another account."""
    return "Success: Funds transferred."


# 2. Agent Setup
def create_bank_agent():
    """Constructs the LangChain Agent.

    Returns:
        AgentExecutor: The runnable agent loop.
    """
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("OPENAI_API_KEY is required for this example.")

    llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)

    tools = [get_balance, transfer_funds]

    # We enforce a specific system prompt to guide the output format
    # so we can validate it against agent-cover.yaml
    prompt = ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a bank assistant. "
                "If you show the balance, end your answer with 'BALANCE_SHOWN'. "
                "If you transfer money, end your answer with 'TRANSFER_DONE'.",
            ),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ]
    )

    agent = create_tool_calling_agent(llm, tools, prompt)

    # The AgentExecutor is what manages the context and tool invocation loop.
    # AgentCover instruments this execution flow.
    return AgentExecutor(agent=agent, tools=tools, verbose=True)
