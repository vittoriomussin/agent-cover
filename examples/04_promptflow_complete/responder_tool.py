"""Responder tool module.

This module generates the final answer based on the classification status.
"""

import google.generativeai as genai
from promptflow.connections import CustomConnection
from promptflow.core import tool


@tool
def responder(connection: CustomConnection, prompt: str, guardrail_status: str) -> str:
    """Generates the response only if the guardrail is passed.

    Args:
        connection (CustomConnection): The connection object containing the API key.
        prompt (str): The rendered chat prompt.
        guardrail_status (str): The status returned by the classifier tool.

    Returns:
        str: The generated response or a standard refusal message.
    """
    # Logic to block OOS (Out Of Scope) requests
    if "OOS" in guardrail_status:
        return "Alas, traveler! I cannot discuss such dark topics. (Topic Out of Scope)"

    # API Configuration
    genai.configure(api_key=connection.secrets["api_key"])
    model = genai.GenerativeModel("gemini-2.0-flash-lite")

    # Creative generation (higher temperature)
    response = model.generate_content(
        prompt, generation_config=genai.types.GenerationConfig(temperature=0.7)
    )
    return response.text
