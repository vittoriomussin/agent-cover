"""This module defines the targets for instrumentation.

This module contains a list of supported tools and their methods
for instrumentation purposes.  It defines the structure of the
target definitions, including the module, class name, and methods
to be instrumented.
"""
from agent_cover.instrumentation.definitions import TargetList

SUPPORTED_TOOLS: TargetList = [
    # --- LANGCHAIN ---
    {
        "module": "langchain_core.tools",
        "class_name": "BaseTool",
        "methods": ["invoke", "ainvoke", "run", "arun"]
    },
    {
        "module": "langchain.tools",
        "class_name": "BaseTool",
        "methods": ["invoke", "run"]
    },
    {
        "module": "langchain_core.tools",
        "class_name": "StructuredTool",
        "methods": ["_run", "_arun"]
    },
    {
        "module": "langchain.tools",
        "class_name": "StructuredTool",
        "methods": ["_run", "_arun"]
    },
    
    # --- LLAMA INDEX ---
    {
        "module": "llama_index.core.tools",
        "class_name": "BaseTool",
        "methods": ["__call__", "call", "acall"]
    },
    {
        "module": "llama_index.core.tools",
        "class_name": "FunctionTool",
        "methods": ["__call__", "call"]
    }
]
"""A list of supported tools and their methods for instrumentation.

Each dictionary represents a tool with its module, class name, and methods.
"""

def get_tool_targets() -> TargetList:
    """Returns the list of supported tools.

    Returns:
        TargetList: A list of dictionaries representing the supported tools.
    """
    return SUPPORTED_TOOLS
