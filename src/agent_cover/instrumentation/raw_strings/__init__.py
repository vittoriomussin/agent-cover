"""# Raw String Heuristics.

This module scans your codebase for simple string variables acting as prompts (e.g., f-strings).

## 🔗 Architectural Relationships

Since raw strings are not objects, they cannot be patched directly. This module acts as a **Pattern Generator**.

* **Feeds:** [AgentRegistry][agent_cover.registry.AgentRegistry] (Registers the "Definition" with a generated Regex).
* **Enables:** [CoverageCallbackHandler][agent_cover.instrumentation.callbacks.CoverageCallbackHandler] (The handler uses the regexes generated here to match runtime text).
* **Configured by:** CLI flags (`--prompt-prefixes`, `--prompt-suffixes`).

## ⚠️ Limitations

**Global Scope Only:**
Currently, this scanner uses runtime introspection (`vars(module)`). Therefore, it **only detects global module-level constants**. 
Variables defined inside functions (local scope) are invisible to the scanner and will not be tracked.

## ⚙️ How it works

1.  **Static Scan:** It iterates through loaded modules looking for variables like `PROMPT_SALES`.
2.  **Regex Generation:** It converts the string content into a robust regex (handling whitespace and f-string placeholders like `{user}`).
3.  **Runtime Match:** When the LLM is called, the Callback Handler checks if the input text matches these regexes.

```mermaid
graph LR
    Source[User Code] -- "PROMPT_X = '...'" --> Scanner[RawStringScanner]
    Scanner -- 1. Generate Regex --> Registry[(AgentRegistry)]
    
    Runtime[LLM Callback] -- 2. Input Text --> Matcher{Regex Match?}
    Registry -- Patterns --> Matcher
    Matcher -- Yes --> Execution[Mark Covered]

```

## Usage

```python
from agent_cover.instrumentation.raw_strings import (
    set_custom_prefixes,
    scan_raw_string_prompts
)

# 1. Configure custom naming conventions
set_custom_prefixes(["BOT_SAY_", "USER_ASK_"])

# 2. Run the scan
scan_raw_string_prompts()

```

"""

from .scanner import (
    scan_raw_string_prompts,
    set_custom_prefixes,
    set_custom_suffixes,
)

__all__ = [
    "scan_raw_string_prompts",
    "set_custom_prefixes",
    "set_custom_suffixes",
]