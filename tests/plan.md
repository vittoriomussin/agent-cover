# 🧪 Piano di Testing Unitario: Agent-Cover

## 1. Core Modules

### `config.py`

Questo modulo gestisce lo schema dei dati. I test qui devono garantire che la validazione della configurazione sia robusta.

**Classe: `DecisionConfig` & `AgentCoverConfig**`

* **Test di Inizializzazione:** Verificare che i dataclass mantengano i valori corretti.
* **Default Values:** Verificare che `decisions` in `AgentCoverConfig` sia una lista vuota per default.

**Funzione: `_default_file_reader**`

* **File Esistente:** Creare un file temporaneo YAML valido, verificare che restituisca il dict.
* **File Non Esistente:** Verificare che restituisca un dict vuoto `{}` (non deve crashare).
* **File Vuoto/Corrotto:** Verificare il comportamento con file vuoti.

**Funzione: `parse_config_from_dict**`

* **Valid Mapping:** Passare un dict completo e verificare che `DecisionConfig` sia popolato correttamente.
* **Missing Fields:** Passare un dict senza campi opzionali (`description`) e verificare i default.
* **Extra Fields:** Passare campi extra nel dict (devono essere ignorati o gestiti senza errori).

**Funzione: `load_config**`

* **Mock Reader:** Iniettare un `reader_func` mock per evitare I/O su disco.
* **Singleton Update:** Verificare che la variabile globale `_config` venga aggiornata dopo il caricamento.
* **Error Handling:** Simulare un'eccezione nel reader e verificare che venga loggato un warning ma non crashi l'app.

---

### `context.py`

Gestisce lo stato di esecuzione. Fondamentale per la thread-safety.

**Classe: `AgentContextManager**`

* **State Toggle:** `set_active(True)` -> `is_active()` deve essere `True`.
* **Reset Token:** `set_active(True)` -> `reset(token)` -> `is_active()` deve tornare `False`.
* **Async Isolation (CRITICO):**
* Creare due task `asyncio` paralleli.
* Task A setta `active=True`.
* Task B setta `active=False`.
* Verificare che lo stato di A non interferisca con B (grazie a `contextvars`).



**Global Helpers (`set_agent_context`, etc.)**

* **Delegation:** Verificare che chiamino l'istanza globale `_global_context_manager`.

---

### `discovery.py`

Gestisce l'importazione dinamica. Qui i mock sono essenziali.

**Funzione: `discover_repository_modules**`

* **File Walking (Mocked):** Iniettare `walker_func`.
* *Scenario A:* Cartelle ignorate (`.venv`, `node_modules`). Verificare che il walker non entri o che i file vengano scartati.
* *Scenario B:* File non `.py` o `__init__.py`. Devono essere ignorati.


* **Importing (Mocked):** Iniettare `importer_func`.
* *Scenario Successo:* `importer_func` restituisce `True`. Contatore incrementato.
* *Scenario Fallimento:* `importer_func` lancia `ImportError` o `SyntaxError`. La funzione deve catturare l'eccezione e continuare (non crashare).


* **Sys Modules Check:** Verificare che se il modulo è già in `sys.modules`, `importer_func` NON venga chiamato.

---

### `registry.py`

Il "Single Source of Truth". Deve essere testato per consistenza dei dati.

**Classe: `AgentRegistry**`

* **`register_definition`**:
* Inserire una nuova definizione. Verificare presenza in `definitions`.
* Inserire duplicato. Verificare che non ci siano errori (idempotenza).


* **`register_execution`**:
* Aggiungere una chiave. Verificare presenza in `executions`.


* **`get_canonical_id`**:
* *New Content:* Passare un contenuto nuovo. Verificare che venga generato un hash e mappato su `current_id`.
* *Existing Content:* Passare lo stesso contenuto ma con `current_id` diverso. Deve restituire l'ID *vecchio* (già registrato).


* **`register_decision_hit`**:
* Verificare che i valori vengano aggiunti al set (evitando duplicati).


* **`clear/reset`**:
* Popolare il registry, chiamare `clear()`, verificare che tutto sia vuoto.



---

### `manager.py`

Il controller principale.

**Classe: `AgentCoverage**`

* **`start` (Idempotenza):** Chiamare `start()` due volte. Verificare che il warning venga loggato e l'inizializzazione non venga ripetuta.
* **Dependency Injection in `start`:** Passare mock per `importer_func`, `module_iterator`, etc. Verificare che vengano passati correttamente a `instrument_all`.
* **Version Checker Integration:** Passare un mock `VersionChecker` a `start`. Verificare che venga propagato agli instrumentor.
* **`stop`:**
* Verificare che venga chiamato `uninstrument()` su tutti gli instrumentor in ordine inverso.
* Verificare che la lista `instrumentors` venga pulita.


* **Context Manager:** Testare il blocco `with AgentCoverage() as ac:`. Verificare `start` all'ingresso e `stop` all'uscita (anche in caso di eccezione nel blocco `with`).

---

## 2. Instrumentation Core

### `instrumentation/base.py`

**Classe: `DefaultPatchManager**`

* **`apply_patch`**:
* Applicare patch. Verificare che l'attributo sull'oggetto target sia cambiato.
* Verificare che il wrapper abbia `_ac_patched = True`.
* Tentare di patchare un oggetto già patchato. Deve restituire l'originale senza ri-applicare (evitare "wrapper hell").


* **`restore_patch`**:
* Ripristinare l'originale. Verificare che l'attributo torni alla funzione originale.



**Classe: `BaseInstrumentor**`

* **`_should_instrument` (Logica Versioni):**
* Mockare `VersionChecker`.
* *Scenario:* `min_version="1.0"`, installata "0.9". Return `False`.
* *Scenario:* `max_version="2.0"`, installata "2.0". Return `False`.
* *Scenario:* Versione non rilevata. Return `True` (fail open).


* **`_resolve_target_class`**:
* Testare risoluzione di percorsi annidati (`module.SubModule.Class`).
* Testare percorso non valido (return `None`).


* **`uninstrument`**: Verificare che chiami `patch_manager.restore_patch` per ogni metodo salvato.

---

### `instrumentation/analyzer.py`

**Classe: `OutputAnalyzer**`

* **`analyze` (Input Parsing):**
* *Dict:* Passare `{'intent': 'SALES'}`. Match diretto.
* *Pydantic:* Passare un modello Pydantic. Il mock adapter deve convertirlo in dict.
* *String JSON:* Passare `'{"intent": "SALES"}'`. Deve essere parsato.
* *String Markdown:* Passare ````json\n{"intent": "SALES"}\n````. Deve estrarre e parsare.
* *String Plain:* Passare "Voglio comprare". Match fuzzy su stringa.


* **`analyze` (Decision Matching):**
* Configurare una `DecisionConfig` con `target_field="status"` e `expected_values=["DONE"]`.
* Passare payload `{'status': 'DONE'}` -> **Hit** registrato.
* Passare payload `{'status': 'PENDING'}` -> **Nessun Hit**.
* Passare payload `{'other': 'DONE'}` -> **Nessun Hit**.


* **Enum Handling:** Verificare che se il valore nel payload è un Enum, venga convertito in stringa (`val.name`) prima del confronto.

---

### `instrumentation/strategies.py`

Qui testiamo i wrapper che gestiscono il context switching.

* **`SyncContextWrapper`**:
* Definire una funzione dummy.
* Wrapparla.
* Chiamare il wrapper.
* **Assert:** `ctx_manager.set_active(True)` chiamato PRIMA. `ctx_manager.reset()` chiamato DOPO.
* **Assert Exception:** Se la funzione lancia eccezione, `reset()` deve comunque essere chiamato.


* **`AsyncContextWrapper`**: Simile sopra, ma con `async def` e `await`.
* **`SyncGenContextWrapper`**:
* Creare un generatore che fa `yield`.
* Verificare che `set_active` sia chiamato prima di ogni `yield` o all'ingresso del generatore.
* *Nota:* Questo è tricky. Assicurarsi che il contesto sia attivo durante l'esecuzione interna del generatore.



---

## 3. Specific Instrumentors

### `instrumentation/agents/patcher.py`

* **`AgentInstrumentor.instrument`**:
* Mockare `module_iterator` per restituire un modulo fake con una classe `AgentExecutor`.
* Verificare che i metodi (`invoke`, `stream`) vengano patchati.
* Verificare il flag `_ac_agent_patched` sulla classe.



### `instrumentation/llm_providers/patcher.py`

* **`LLMProviderInstrumentor`**:
* **Wrappers:** Quando il metodo wrappato viene chiamato, deve:
1. Eseguire la funzione originale e ottenere il risultato.
2. Chiamare `analyzer.analyze(result)`.
3. Restituire il risultato originale intatto.




* **Extractors:**
* **`OpenAIExtractor`**: Testare con un oggetto mock che ha `choices[0].message.content`. Testare con oggetto legacy `choices[0].text`. Testare con oggetto vuoto (Return `None`).
* **`StringExtractor`**: Testare input stringa e non stringa.



### `instrumentation/tools/patcher.py`

* **`ToolInstrumentor`**:
* **Class Patching (`_patch_tool_class`):**
* Creare una classe dummy `MyTool`.
* Strumentarla.
* Istanziare `MyTool`. Verificare che `__init__` registri la definizione nel registry (`definitions`).
* Chiamare `invoke`. Verificare che registri l'esecuzione (`executions`).


* **`register_existing_tools`**:
* Popolare `module_iterator` con un oggetto già istanziato che sembra un tool.
* Chiamare la funzione.
* Verificare che l'oggetto ottenga `_ac_tool_id` e venga registrato.


* **Stack Walker Injection:**
* Passare uno `stack_walker` mock che restituisce un frame fittizio (`my_script.py:10`).
* Verificare che la definizione del tool usi quel file/linea.





### `instrumentation/prompts/patcher.py`

* **`PromptInitStrategy`**:
* Istanziare un prompt wrappato.
* Verificare calcolo hash del contenuto.
* Verificare che `_coverage_id` sia settato sull'istanza.


* **`PromptExecutionStrategy`**:
* Chiamare `format`.
* *Caso 1 (Contesto Inattivo):* `register_execution` NON deve essere chiamato.
* *Caso 2 (Contesto Attivo):* `register_execution` DEVE essere chiamato con l'ID corretto.


* **`register_existing_prompts`**:
* Simile ai tools, scansionare moduli con prompt statici già definiti.



### `instrumentation/promptflow/patcher.py`

* **`_patch_render_function`**:
* Chiamare la funzione render wrappata con una stringa template.
* Verificare che `registry.get_canonical_id` venga chiamato usando l'hash della stringa.
* Se l'ID è `FILE:...`, registrare esecuzione.


* **`_patch_tool_decorator`**:
* Definire una funzione decorata `@tool`.
* Eseguirla.
* Verificare registrazione definizione e esecuzione.



---

## 4. Scanners (Static Analysis)

### `instrumentation/raw_strings/scanner.py`

* **`_create_robust_regex`**:
* Input: `Hello {name}, how represent?`
* Output atteso: Regex che matcha `Hello .*?, how represent\?` (escape del punto interrogativo, wildcard per `{name}`).


* **`scan_raw_string_prompts`**:
* Mockare `source_reader` per restituire codice sorgente finto.
* Verificare che variabili come `PROMPT_MAIN = "..."` vengano rilevate.
* Verificare che variabili `OTHER_VAR = "..."` vengano ignorate.



### `instrumentation/structures/scanner.py`

* **`scan_pydantic_models`**:
* Mockare `module_iterator` e `inspector`.
* Creare classe Pydantic Mock con campo `Enum`.
* Eseguire scan.
* Verificare che `config.decisions` contenga una nuova regola con i valori dell'Enum.



---

## 5. Plugin & Reporting

### `plugin.py`

* **`pytest_addoption`**: Verificare che le opzioni `--prompt-cov`, etc. siano registrate.
* **`pytest_configure`**:
* Se `--prompt-cov` è attivo, verificare che `AgentCoverage.start()` sia chiamato.
* Verificare caricamento config.


* **`pytest_sessionfinish`**:
* Mockare `AgentCoverage`.
* Verificare le chiamate a `generate_cobertura_xml` e `generate_html_report` se i flag sono passati.



### `reporting/html.py` & `xml.py`

* **Writer Injection:** Iniettare una funzione `writer(path, content)` che scrive in una stringa o dict invece che su disco.
* **Data Rendering:**
* Passare dati mock (1 prompt eseguito, 1 mancato).
* Verificare che l'HTML/XML generato contenga le stringhe attese (es. classi CSS `green`/`red`, attributi `line-rate`).



---

## 6. Diagramma di Flusso Test (Context Logic)

(Nota: Poiché non posso generare l'immagine reale, ecco la descrizione del test logico per `SyncContextWrapper` che dovresti implementare):

```mermaid
sequenceDiagram
    participant Test as Test Code
    participant Wrapper as SyncContextWrapper
    participant Context as AgentContextManager
    participant Original as Original Function

    Test->>Wrapper: Call wrapped function
    Wrapper->>Context: set_active(True)
    Context-->>Wrapper: Returns Token
    Wrapper->>Original: Call Original
    Original-->>Wrapper: Return Result
    Wrapper->>Context: reset(Token)
    Wrapper-->>Test: Return Result

```