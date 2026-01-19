"""A simple bot using the OpenAI Client directly without frameworks."""

import os

from openai import OpenAI

# 1. Raw String Prompts
# AgentCover's Scanner detects these variables by prefix 'PROMPT_'.
# It generates a regex to match the runtime formatted string.
PROMPT_SYSTEM = "You are a concise helper."
PROMPT_USER_TEMPLATE = (
    "Classify this text: '{text}'. Return only 'POSITIVE' or 'NEGATIVE'."
)


class SimpleBot:
    """A simple bot implementation using raw OpenAI calls."""

    def __init__(self):
        """Initialize the bot and check API keys."""
        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("OPENAI_API_KEY is required.")
        self.client = OpenAI()

    def classify(self, user_text: str) -> str:
        """Sends a request to OpenAI.

        AgentCover's LLMProviderInstrumentor intercepts the 'client.chat.completions.create' call.
        It checks if the 'content' sent matches PROMPT_USER_TEMPLATE.
        """
        # Format the f-string (AgentCover matches the result against the pattern)
        user_message = PROMPT_USER_TEMPLATE.format(text=user_text)

        response = self.client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": PROMPT_SYSTEM},
                {"role": "user", "content": user_message},
            ],
            temperature=0,
        )

        return response.choices[0].message.content.strip()
