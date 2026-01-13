"""This module defines the targets for instrumenting prompt classes.

It specifies the modules, classes, and methods that AgentCover should
instrument to track prompt usage.
"""
from agent_cover.instrumentation.definitions import TargetList

SUPPORTED_FRAMEWORKS: TargetList = [
    # --- LANGCHAIN ---
    {
        "module": "langchain.prompts",
        "class_name": "PromptTemplate",
        "methods": ["format"],
    },
    {
        "module": "langchain.prompts",
        "class_name": "ChatPromptTemplate",
        "methods": ["format_messages", "format"],
    },
    {
        "module": "langchain_core.prompts",
        "class_name": "PromptTemplate",
        "methods": ["format"],
    },
    {
        "module": "langchain_core.prompts",
        "class_name": "ChatPromptTemplate",
        "methods": ["format_messages", "format"],
    },
    
    # --- LLAMA INDEX (Modern v0.10+) ---
    {
        "module": "llama_index.core.prompts",
        "class_name": "PromptTemplate",
        "methods": ["format"],
        "min_version": "0.10.0",
    },
    {
        "module": "llama_index.core.prompts",
        "class_name": "SelectorPromptTemplate",
        "methods": ["format"],
        "min_version": "0.10.0",
    },
    {
        "module": "llama_index.core.prompts",
        "class_name": "ChatPromptTemplate",
        "methods": ["format"],
        "min_version": "0.10.0",
    },

    # --- LLAMA INDEX (Legacy v0.9.x) ---
    {
        "module": "llama_index.prompts",
        "class_name": "PromptTemplate",
        "methods": ["format"],
        "max_version": "0.10.0",
    },
    {
        "module": "llama_index.prompts",
        "class_name": "SelectorPromptTemplate",
        "methods": ["format"],
        "max_version": "0.10.0",
    },
    {
        "module": "llama_index.prompts",
        "class_name": "ChatPromptTemplate",
        "methods": ["format"],
        "max_version": "0.10.0",
    },
]

def get_prompt_targets() -> TargetList:
    """Returns the list of supported prompt targets.

    This function provides access to the list of prompt targets that
    AgentCover will instrument.
    
    Returns:
        A list of dictionaries, where each dictionary represents a
        prompt target.
    """
    return SUPPORTED_FRAMEWORKS