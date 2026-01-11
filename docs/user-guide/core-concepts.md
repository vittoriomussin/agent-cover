# Core Concepts

Unlike traditional code coverage (which tracks if lines of Python code were executed), **AgentCover** tracks if your Agent's *logic* and *assets* were utilized effectively.

## 1. Decision Coverage (Business Logic)

This is the verification of your agent's outputs against business rules. 

In traditional software, `if/else` blocks are static. in LLM Agents, the "branching" happens inside the LLM's stochastic response. AgentCover treats possible output values as branches that must be tested.

* **Goal**: Ensure the LLM outputs every expected variation of a field (e.g., Statuses, Intents, Sentiment).
* **How it works**: The `OutputAnalyzer` intercepts the response, parses it (handling JSON inside Markdown if necessary), and compares fields against your `agent-cover.yaml`.

## 2. Prompt Coverage (Static Assets)

Prompts are the "source code" of an LLM application. 

* **Static Scan**: The library scans your codebase for:
    * `PromptTemplate` objects (LangChain/LlamaIndex).
    * Raw strings matching patterns (e.g., `PROMPT_SYSTEM = "..."`).
    * Jinja2 templates (PromptFlow).
* **Runtime Tracking**: When a test runs, we patch the rendering methods. 
* **Metric**: We report which prompts were actually formatted and sent to an LLM versus which are dead code.

## 3. Tool Coverage

Agents are defined by their ability to use tools. If a tool is defined but never used by the LLM during your test suite, your agent might be hallucinating or the tests might be insufficient.

* **Definition**: We detect tools via class inheritance (e.g., `BaseTool`) or decorators (`@tool`).
* **Execution**: We track the `.invoke()` or `.__call__()` methods.