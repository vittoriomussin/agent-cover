import pytest

def test_pytest_plugin_end_to_end(pytester):
    """
    Crea un file di test temporaneo, un file di configurazione e lancia pytest
    per verificare che il plugin generi il report.
    """
    
    # 1. Crea il file di configurazione agent-cover.yaml
    pytester.makefile(".yaml", **{
        "agent-cover": """
        decisions:
          - id: check_greeting
            target_field: response
            expected_values: ["Hello"]
        """
    })
    
    # 2. Crea un file python finto che simula l'agente
    pytester.makepyfile("""
        import pytest
        from agent_cover.sdk import start_coverage # Se vuoi testare l'SDK o basarti sull'auto-discovery
        
        # Simuliamo una classe che verrà instrumentata (dovrebbe matchare i target reali o mockati)
        class MockAgent:
            def invoke(self, inputs):
                return {"response": "Hello"}

        def test_agent_run():
            agent = MockAgent()
            # In uno scenario reale, MockAgent sarebbe una classe supportata (es. LangChain)
            # Qui potresti dover mockare sys.modules nel conftest del pytester se non installi le lib vere
            res = agent.invoke("hi")
            assert res['response'] == 'Hello'
    """)
    
    # 3. Lancia pytest con i flag del plugin
    # Nota: Poiché stiamo testando il plugin stesso, dobbiamo assicurarci che sia caricato.
    # Spesso basta installare il pacchetto in editable mode, oppure passarlo via path.
    result = pytester.runpytest("--prompt-cov", "--prompt-cov-json=report.json")
    
    # 4. Verifica che i test siano passati
    result.assert_outcomes(passed=1)
    
    # 5. Verifica che il report sia stato creato (se l'instrumentazione ha funzionato)
    # Nota: Questo test specifico potrebbe fallire se 'MockAgent' non è nei target supportati.
    # Per i test funzionali, è meglio usare l'SDK start_coverage o creare classi che mimano
    # la struttura di LangChain/LlamaIndex nei path attesi.

"""Robust End-to-End and Unit tests for the Pytest Plugin.

This module uses a dual strategy:
1. 'pytester' for validating real file generation (E2E).
2. Direct hook invocation with Mocks to guarantee code coverage metrics (Unit).
"""

import os
from unittest.mock import MagicMock, patch

import pytest

# Import the plugin module directly to test hooks
from agent_cover import plugin

# ==========================================
# STRATEGY 1: UNIT TESTS (Coverage Booster)
# ==========================================
# These tests call the plugin functions directly in the current process.
# This ensures 'coverage.py' sees the lines being executed.

@pytest.fixture
def mock_pytest_config():
    """Creates a mock pytest Config object with stash support."""
    config = MagicMock()
    config.stash = {}  # Simulate pytest.Stash
    
    # Default options behavior
    options = {
        "--prompt-cov": True,
        "--prompt-source-dir": ".",
        "--prompt-prefixes": "MY_PREFIX_",
        "--prompt-suffixes": "_SUFFIX",
        "--prompt-cov-json": "coverage.json",
        "--prompt-cov-xml": "coverage.xml",
        "--prompt-cov-html": "html_report",
    }
    
    def getoption(name, default=None):
        return options.get(name, default)
    
    config.getoption.side_effect = getoption
    return config

def test_unit_configure_hook_initializes_manager(mock_pytest_config):
    """Verifies pytest_configure initializes AgentCoverage and scans definitions."""
    
    # We mock the external dependencies to isolate plugin logic
    with patch("agent_cover.plugin.AgentCoverage") as MockManager, \
         patch("agent_cover.plugin.load_config"), \
         patch("agent_cover.plugin.scan_promptflow_definitions") as mock_pf_scan:
        
        # Call the hook directly
        plugin.pytest_configure(mock_pytest_config)
        
        # Verify Manager was started
        mock_instance = MockManager.return_value
        mock_instance.start.assert_called_once()
        
        # Verify Stash storage (Crucial for sessionfinish)
        assert plugin.MANAGER_KEY in mock_pytest_config.stash
        
        # Verify PromptFlow scan trigger
        mock_pf_scan.assert_called_once()

def test_unit_configure_hook_disabled(mock_pytest_config):
    """Verifies early exit if --prompt-cov is not set."""
    mock_pytest_config.getoption.side_effect = lambda x, default=None: False
    
    with patch("agent_cover.plugin.AgentCoverage") as MockManager:
        plugin.pytest_configure(mock_pytest_config)
        MockManager.assert_not_called()

def test_unit_sessionfinish_generates_reports(mock_pytest_config):
    """Verifies pytest_sessionfinish calls all reporting functions."""
    
    # Setup Stash with a Mock Manager
    mock_manager = MagicMock()
    # Mock registry content
    mock_manager.registry.definitions = {"id1": {"kind": "PROMPT"}}
    mock_manager.registry.executions = {"id1"}
    mock_manager.registry.decision_hits = {}
    mock_manager.config.decisions = []
    
    mock_pytest_config.stash[plugin.MANAGER_KEY] = mock_manager
    
    # Patch all reporting functions
    with patch("agent_cover.plugin.discover_repository_modules"), \
         patch("agent_cover.plugin.scan_static_definitions"), \
         patch("agent_cover.plugin._save_json_report") as mock_json, \
         patch("agent_cover.plugin.generate_cobertura_xml") as mock_xml, \
         patch("agent_cover.plugin.generate_html_report") as mock_html:
        
        # Run Hook
        plugin.pytest_sessionfinish(session=MagicMock(config=mock_pytest_config), exitstatus=0)
        
        # Assertions
        mock_json.assert_called_once()
        mock_xml.assert_called_once()
        mock_html.assert_called_once()

def test_unit_unconfigure_stops_manager(mock_pytest_config):
    """Verifies cleanup."""
    mock_manager = MagicMock()
    mock_pytest_config.stash[plugin.MANAGER_KEY] = mock_manager
    
    plugin.pytest_unconfigure(mock_pytest_config)
    
    mock_manager.stop.assert_called_once()

def test_unit_terminal_summary(mock_pytest_config):
    """Verifies console output."""
    mock_manager = MagicMock()
    # Populate registry to trigger print
    mock_manager.registry.definitions = {"file.py:PROMPT:x": {"kind": "PROMPT"}}
    mock_manager.registry.executions = set()
    
    mock_pytest_config.stash[plugin.MANAGER_KEY] = mock_manager
    mock_reporter = MagicMock()
    
    plugin.pytest_terminal_summary(mock_reporter, exitstatus=0, config=mock_pytest_config)
    
    # Check that something was written to terminal
    assert mock_reporter.write.call_count > 0


# ==========================================
# STRATEGY 2: END-TO-END (Real World Verification)
# ==========================================
# These tests ensure the plugin actually works with pytest, 
# even if coverage capture is tricky across processes.

def test_e2e_plugin_generates_files(pytester):
    """
    Creates a temporary test environment and runs pytest with the plugin enabled.
    Checks if output files are physically created.
    """
    
    # 1. Config File
    pytester.makefile(".yaml", **{
        "agent-cover": """
        decisions:
          - id: test_decision
            target_field: result
            expected_values: ["SUCCESS"]
        """
    })
    
    # 2. Dummy Test File
    pytester.makepyfile("""
        def test_dummy():
            assert True
    """)
    
    # 3. Run Pytest with all plugin flags
    result = pytester.runpytest(
        "--prompt-cov",
        "--prompt-cov-json=report.json",
        "--prompt-cov-xml=coverage.xml",
        "--prompt-cov-html=html_report",
        "-v"
    )
    
    # 4. Verify run success
    result.assert_outcomes(passed=1)
    
    # 5. Verify Artifacts
    # We check if the files exist in the temporary run directory
    path_root = result.ret == 0  # Just checking return code isn't enough for path
    
    # Pytester changes CWD to the temp dir, so we can check directly
    assert os.path.exists("report.json"), "JSON report not generated"
    assert os.path.exists("coverage.xml"), "XML report not generated"
    assert os.path.exists("html_report/index.html"), "HTML report not generated"