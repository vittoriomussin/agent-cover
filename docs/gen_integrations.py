"""Script to automatically generate the integrations.md page based on the definitions found in the source code.

It scans targets.py files to build the documentation table.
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


def get_all_tables_markdown():
    """Genera tutto il blocco Markdown delle tabelle."""
    md = "### 🕵️ Agents Orchestrators\n"
    md += generate_markdown_table(SUPPORTED_AGENTS) + "\n\n"

    md += "### 🤖 LLM Providers\n"
    md += generate_markdown_table(SUPPORTED_PROVIDERS) + "\n\n"

    md += "### 📝 Prompts Frameworks\n"
    md += generate_markdown_table(SUPPORTED_PROMPTS) + "\n\n"

    md += "### 🛠️ Tools Frameworks\n"
    md += generate_markdown_table(SUPPORTED_TOOLS) + "\n\n"

    md += "### 🌊 Microsoft PromptFlow\n"
    md += generate_markdown_table(SUPPORTED_PROMPTFLOW) + "\n"
    return md


template_path = "user-guide/usage-and-frameworks.md"

with open(f"docs/{template_path}", "r", encoding="utf-8") as f:
    full_content = f.read()

# 2. Generiamo le tabelle
tables_md = get_all_tables_markdown()

# 3. Sostituiamo il placeholder con le tabelle
final_output = full_content.replace("{{ insert_generated_tables_here }}", tables_md)

# 4. Scriviamo il file finale tramite mkdocs_gen_files
# Questo file "virtuale" è quello che MkDocs userà per la build
with mkdocs_gen_files.open(template_path, "w") as f:
    f.write(final_output)
