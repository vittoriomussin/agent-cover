# Unit Tests

**Scope:** Internal Logic & State  
**Dependencies:** None (Mock filesystem/network)

## 🎯 Goal
Verify that the internal components of `agent-cover` behave correctly in isolation. If a test fails here, it means there is a logic bug in our code, not an issue with external libraries.

## 📂 Sub-directories

* **`core/`**: Tests the "Heart" of the system.
    * `Registry`: Hashing logic, canonical IDs.
    * `Context`: `contextvars` isolation.
    * `Config`: YAML parsing and error handling.
* **`analysis/`**: Tests Static Analysis.
    * `Discovery`: File walking (mocked).
    * `Scanner`: Regex generation for raw strings, AST inspection.
    * `Adapters`: Pydantic/Dataclass conversion logic.
* **`reporting/`**: Tests Output Generation.
    * Verify HTML/XML string formatting and calculations.

## ⚠️ Guidelines
* **No File I/O:** Use `unittest.mock` for file operations.
* **No Real Imports of Target Libs:** Do not import `langchain` or `openai` here. Mock them if needed.
* **Speed:** These tests should run in milliseconds.