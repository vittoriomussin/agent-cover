"""A legacy application file containing definitions but no tests.

AgentCover will statically discover these items.
"""

from langchain.tools import tool

# 1. Raw String Prompts (Detected by heuristic prefix 'PROMPT_')
PROMPT_SYSTEM = "You are a legacy system maintenance bot."
PROMPT_ERROR = "An error occurred in module {module_name}."


# 2. Tools (Detected by @tool decorator or BaseTool inheritance)
@tool
def reset_database(force: bool = False):
    """Dangerous tool to reset the DB."""
    pass


@tool
def check_disk_space(path: str):
    """Checks available disk space."""
    return "10GB Free"
