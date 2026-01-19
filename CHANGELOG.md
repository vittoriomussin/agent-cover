# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-01-17

### Added

#### Core Framework & Architecture

* **AgentContextManager**: Introduced an async-safe context switching mechanism (`contextvars`) to distinguish between test setup logic and actual agent execution, preventing false positives in coverage metrics.
* **AgentRegistry**: Implemented a central "Single Source of Truth" registry to track static definitions (what code exists) vs. runtime executions (what ran).
* **Decision Coverage Engine**: Added the `OutputAnalyzer` and `AgentCoverConfig` to verify business logic requirements.
* Supports defining rules in `agent-cover.yaml` (e.g., verifying specific intents like "REFUND" are triggered).
* Added **Structure Scanner**: Automatically inspects Pydantic models (Enums, Literals, Bools) to generate coverage rules without manual configuration.



#### Integrations & Support

* **LangChain Support**:
    * Agents: `AgentExecutor`, `LLMChain`.
    * Tools: `BaseTool`, `StructuredTool`.
    * Prompts: `PromptTemplate`, `ChatPromptTemplate`.
    * Callbacks: Introduced `CoverageCallbackHandler` for tracking raw string prompts via `on_llm_start`.


* **LlamaIndex Support**:
    * Agents: `AgentRunner` (Legacy v0.9 and Core v0.10+).
    * Tools: `FunctionTool`, `BaseTool`.
    * Prompts: `PromptTemplate`, `SelectorPromptTemplate`, `ChatPromptTemplate`.


* **Microsoft PromptFlow Support**:
    * Added static scanning for `flow.dag.yaml` to detect Jinja2 templates.
    * Added instrumentation for `@tool` decorators and internal `render_jinja_template` functions.


* **OpenAI SDK Support**:
    * Instrumentation for `openai.resources.chat.completions` (v1+) and legacy `ChatCompletion` (v0) to capture and analyze LLM outputs.



#### Instrumentation Capabilities

* **Raw String Heuristics**: Added a scanner to detect global string variables (e.g., `PROMPT_SALES = "..."`) using configurable prefixes/suffixes and Regex generation for runtime matching.
* **Direct Patching**: Implemented `PatchManager` for safe, idempotent wrapping of third-party library methods (sync, async, and generators).

#### Reporting & CLI

* **Pytest Plugin**: Integrated `pytest-agent-cover` plugin.
* Added CLI flags: `--agent-cov`, `--agent-cov-html`, `--agent-cov-xml`, `--agent-cov-json`.


* **HTML Reporting**: Generates a self-contained static HTML site with:
* Summary cards for Prompts and Decision Logic.
* File-level breakdown with line number details.
* Visual progress bars for business logic coverage.


* **Cobertura XML**: Added support for standard XML export for CI/CD integration (GitLab, Jenkins, Codecov).
* **Terminal Summary**: Added a colorful CLI summary table at the end of test sessions.
* **SDK**: Added `agent_cover.sdk` for manual instrumentation in scripts and notebooks (outside of pytest).
