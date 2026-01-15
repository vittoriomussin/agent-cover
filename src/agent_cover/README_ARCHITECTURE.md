# 🏗 Architecture & Internals

Agent Cover employs a **Hybrid Instrumentation Strategy** to calculate coverage. This architectural decision was made to balance **reliability** (minimizing false negatives) with **flexibility** (supporting various frameworks).

We realized that a "one-size-fits-all" approach (e.g., relying solely on Regex matching against LLM output) is too brittle for complex, structured templates, while a pure "patching" approach doesn't work for raw strings.

Therefore, the library runs two parallel tracks:

### Track A: Deterministic Object Patching (The "Happy Path")

* **Target:** Structured Framework Objects (e.g., LangChain `PromptTemplate`, `ChatPromptTemplate`, LlamaIndex `BasePromptTemplate`).
* **How it works:**
1. **Discovery:** We monkey-patch the `__init__` method to register the prompt when it is instantiated.
2. **Execution:** We monkey-patch the internal formatting methods (e.g., `format`, `format_messages`).


* **Why:** Frameworks often manipulate whitespace, strip newlines, or reformat messages before sending them to the LLM. Trying to match the original template string against the final LLM payload using Regex is error-prone and leads to flaky coverage. By hooking into the `.format()` method, we get a **deterministic** signal: if the code formatted the prompt, it was used.

### Track B: Callback Listening & String Scanning (The "Raw Path")

* **Target:** Raw string constants (e.g., `SYSTEM_MSG = "..."`) or frameworks without structured prompt objects.
* **How it works:**
1. **Discovery:** We statically scan the source code variables starting with specific prefixes (`PROMPT_`, `TEMPLATE_`).
2. **Execution:** We inject a global `CoverageCallbackHandler` that listens to the final text sent to the LLM. It performs a normalized substring check to see if the raw string appears in the payload.


* **Why:** Raw strings don't have methods to patch. We must rely on inspecting the traffic sent to the LLM.

---

# 🔧 Maintenance & Extending Support

If you plan to add support for new frameworks (e.g., AutoGen, CrewAI, DSPy) or native providers (OpenAI, Anthropic), follow this decision matrix to choose the correct instrumentation strategy.

### Decision Matrix: Which approach to use?

| Scenario | Strategy to Use | Implementation Guide |
| --- | --- | --- |
| **The Framework uses Classes**<br>

<br>(e.g., `dspy.Signature`, `llama_index.Prompt`) | **Strategy A: Patching** | 1. Patch `__init__` to register definition.<br>

<br>2. Patch the method that generates the string (e.g., `format()`, `forward()`).<br>

<br>3. **Do not** rely on Regex matching. |
| **The Framework uses Strings/Dicts**<br>

<br>(e.g., OpenAI `messages=[...]`) | **Strategy B: Listeners** | 1. Use the `CoverageCallbackHandler` or wrap the client.<br>

<br>2. Use text normalization/fuzzy matching on the output.<br>

<br>3. **Do not** try to patch execution flow if there is no central object. |
| **Native Tool Calling** | **Decorators** | For raw functions not managed by an agent, provide a `@instrument_tool` decorator. |

### How to add a new Framework (Example)

#### 1. Adding LlamaIndex Support (Object-based)

Since LlamaIndex uses `PromptTemplate` objects, do **not** rely on the callback handler.

* **File:** `src/agent_cover/instrumentation/llama_index/patcher.py`
* **Action:** Patch `llama_index.core.prompts.BasePromptTemplate.format`.
* **Logic:** When `format` is called, trigger `registry.register_execution(self._coverage_id)`.

#### 2. Adding Native OpenAI Support (Dict-based)

OpenAI uses raw dictionaries, so there is no object to patch.

* **File:** `src/agent_cover/instrumentation/openai/patcher.py`
* **Action:** Patch `openai.resources.chat.completions.Completions.create`.
* **Logic:** Extract the `messages` content, join it into a string, and pass it to `registry.check_raw_strings(text)` (reusing the logic from Track B).
