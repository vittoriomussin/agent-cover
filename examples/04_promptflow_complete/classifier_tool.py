"""Classifier tool module.

This module contains the logic to classify user input using a Google Gemini model.
"""

import google.generativeai as genai
from promptflow.connections import CustomConnection
from promptflow.core import tool


@tool
def classifier(connection: CustomConnection, prompt: str) -> str:
    """Calls Gemini to classify the input as IN_SCOPE or OOS (Out Of Scope).

    Args:
        connection (CustomConnection): The connection object containing the API key.
        prompt (str): The rendered prompt containing the system instructions and user query.

    Returns:
        str: The classification result ('IN_SCOPE' or 'OOS').
    """
    # API Configuration
    genai.configure(api_key=connection.secrets["api_key"])
    model = genai.GenerativeModel("gemini-2.0-flash-lite")

    # Set temperature to 0.0 to ensure deterministic results for classification
    response = model.generate_content(
        prompt, generation_config=genai.types.GenerationConfig(temperature=0.0)
    )

    # Output cleaning
    return response.text.strip().upper()
