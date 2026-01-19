"""Genera le pagine di documentazione e la navigazione."""

from pathlib import Path

import mkdocs_gen_files

# 1. Inizializza l'oggetto Navigazione
nav = mkdocs_gen_files.Nav()

src_root = Path("src")  # Assicurati che 'src' sia corretto per il tuo progetto

for path in sorted(src_root.rglob("*.py")):
    module_path = path.relative_to(src_root).with_suffix("")
    doc_path = path.relative_to(src_root).with_suffix(".md")
    full_doc_path = Path("reference", doc_path)

    parts = tuple(module_path.parts)

    if parts[-1] == "__init__":
        parts = parts[:-1]
        doc_path = doc_path.with_name("index.md")
        full_doc_path = full_doc_path.with_name("index.md")
    elif parts[-1] == "__main__":
        continue

    # 2. Aggiungi il file all'albero di navigazione
    # Questo dice: "Al path A.B.C corrisponde il file doc_path"
    nav[parts] = doc_path.as_posix()

    # 3. Crea il file markdown virtuale
    with mkdocs_gen_files.open(full_doc_path, "w") as fd:
        identifier = ".".join(parts)
        fd.write(f"::: {identifier}")

    mkdocs_gen_files.set_edit_path(full_doc_path, path)

# 4. Scrivi l'indice di navigazione (SUMMARY.md)
# Questo genera la lista puntata che literate-nav userà per fare il menu
with mkdocs_gen_files.open("reference/SUMMARY.md", "w") as nav_file:
    nav_file.writelines(nav.build_literate_nav())
