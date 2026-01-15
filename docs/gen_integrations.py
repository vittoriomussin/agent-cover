"""Script to automatically generate the integrations.md page based on the
definitions found in the source code (targets.py files).
"""

import os
import sys

import mkdocs_gen_files

# 1. Aggiungiamo 'src' al path per poter importare i moduli della tua libreria
src_path = os.path.join(os.getcwd(), "src")
if src_path not in sys.path:
    sys.path.insert(0, src_path)

# 2. Importiamo le liste di target direttamente dal codice
try:
    from agent_cover.instrumentation.agents.targets import SUPPORTED_AGENTS
    from agent_cover.instrumentation.llm_providers.targets import SUPPORTED_PROVIDERS
    from agent_cover.instrumentation.promptflow.targets import (
        SUPPORTED_TARGETS as SUPPORTED_PROMPTFLOW,
    )
    from agent_cover.instrumentation.prompts.targets import (
        SUPPORTED_FRAMEWORKS as SUPPORTED_PROMPTS,
    )
    from agent_cover.instrumentation.tools.targets import SUPPORTED_TOOLS
except ImportError as e:
    print(f"Warning: Could not import targets for documentation generation: {e}")
    # Fallback vuoti se l'ambiente non è settato correttamente
    SUPPORTED_AGENTS = []
    SUPPORTED_PROVIDERS = []
    SUPPORTED_PROMPTS = []
    SUPPORTED_TOOLS = []
    SUPPORTED_PROMPTFLOW = []


def format_methods(target_dict):
    """Helper per formattare la colonna Metodi/Strategie."""
    methods = target_dict.get("methods")
    params = target_dict.get("params", {})

    # Caso 1: Dizionario (Agents) -> method: strategy
    if isinstance(methods, dict):
        return ", ".join([f"`{m}` ({s})" for m, s in methods.items()])

    # Caso 2: Lista (Tools, Prompts) -> [method, method]
    if isinstance(methods, list):
        return ", ".join([f"`{m}`" for m in methods])

    # Caso 3: PromptFlow/Providers (usano params)
    if params.get("type"):
        return f"Patch Type: `{params['type']}`"

    return "-"


def generate_markdown_table(
    targets, headers=["Module", "Class", "Intercepted Methods"]
):
    """Genera una tabella Markdown standard."""
    if not targets:
        return "_No targets defined in the code._"

    # Header
    md = "| " + " | ".join(headers) + " |\n"
    md += "| " + " | ".join(["---"] * len(headers)) + " |\n"

    # Rows
    for t in targets:
        module = f"`{t.get('module')}`"
        cls_name = f"`{t.get('class_name')}`"
        methods = format_methods(t)

        # Gestione versioni (opzionale)
        versions = []
        if t.get("min_version"):
            versions.append(f"min: {t['min_version']}")
        if t.get("max_version"):
            versions.append(f"max: {t['max_version']}")
        version_str = f"<br>_({', '.join(versions)})_" if versions else ""

        row = [module, cls_name + version_str, methods]
        md += "| " + " | ".join(row) + " |\n"

    return md


# 3. Scriviamo il file virtuale
with mkdocs_gen_files.open("user-guide/integrations.md", "w") as f:
    print("# Supported Integrations\n", file=f)
    print(
        "AgentCover uses a patching system to instrument popular LLM frameworks without requiring you to change your agent's code.\n",
        file=f,
    )

    # --- AGENTS ---
    print("## 🕵️ Agents Orchestrators\n", file=f)
    print(
        "Instrumentation tracks when execution enters the agent's scope (Context Tracking).\n",
        file=f,
    )
    print(generate_markdown_table(SUPPORTED_AGENTS), file=f)
    print("\n", file=f)

    # --- LLM PROVIDERS ---
    print("## 🤖 LLM Providers\n", file=f)
    print(
        "Instrumentation intercepts the raw API call to extract the generated text/JSON (Output Analysis).\n",
        file=f,
    )
    print(generate_markdown_table(SUPPORTED_PROVIDERS), file=f)
    print("\n", file=f)

    # --- PROMPTS ---
    print("## 📝 Prompts Frameworks\n", file=f)
    print(
        "Instrumentation tracks the formatting/rendering of prompt templates.\n", file=f
    )
    print(generate_markdown_table(SUPPORTED_PROMPTS), file=f)
    print("\n", file=f)

    # --- TOOLS ---
    print("## 🛠️ Tools Frameworks\n", file=f)
    print("Instrumentation tracks the definition and execution of tools.\n", file=f)
    print(generate_markdown_table(SUPPORTED_TOOLS), file=f)
    print("\n", file=f)

    # --- PROMPTFLOW ---
    print("## 🌊 Microsoft PromptFlow\n", file=f)
    print("Specialized support for PromptFlow's DAG and Jinja2 templates.\n", file=f)
    print(generate_markdown_table(SUPPORTED_PROMPTFLOW), file=f)
