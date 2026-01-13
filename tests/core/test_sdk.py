"""# SDK Entry Point Tests.

**Scope:** Public API (`start_coverage`, `generate_report`).
**Target Module:** `agent_cover.sdk`

## 🎯 Goal
Verify the user-facing functions used in notebooks or scripts.

## 🧪 What we test
1.  **Start Coverage:** Config loading, discovery triggers, and `atexit` registration.
2.  **Generate Report:** File system interactions (creating folders, writing reports).
"""

import os
import sys
from unittest.mock import MagicMock, patch

from agent_cover.sdk import generate_report, start_coverage

# ==========================================
# 1. START COVERAGE
# ==========================================

@patch("agent_cover.sdk.load_config")
@patch("agent_cover.sdk.instrument_all")
@patch("agent_cover.sdk.instrument_promptflow")
@patch("agent_cover.sdk.discover_repository_modules")
@patch("agent_cover.sdk.scan_static_definitions")
def test_start_coverage_happy_path(mock_scan, mock_disc, mock_pf, mock_all, mock_load):
    """Verifies the initialization sequence."""
    fake_root = "/app"
    
    with patch.object(sys, "path", []):
        start_coverage(source_dir=fake_root, auto_save=False)
        
        assert os.path.abspath(fake_root) in sys.path
        mock_load.assert_called_once_with(fake_root)
        mock_all.assert_called_once()
        mock_disc.assert_called_once()

def test_start_coverage_atexit_registration():
    """Verifies that an exit handler is registered if auto_save=True."""
    mock_registrar = MagicMock()
    
    with patch("agent_cover.sdk.load_config"), \
         patch("agent_cover.sdk.instrument_all"), \
         patch("agent_cover.sdk.discover_repository_modules"):
        
        start_coverage(auto_save=True, atexit_registrar=mock_registrar)
        
        # Verify registration
        mock_registrar.assert_called_once()
        registered_closure = mock_registrar.call_args[0][0]
        
        # Verify logic inside closure
        with patch("agent_cover.sdk.generate_report") as mock_gen:
            registered_closure()
            mock_gen.assert_called_once()

# ==========================================
# 2. REPORT GENERATION
# ==========================================

@patch("agent_cover.sdk.generate_html_report")
@patch("agent_cover.sdk.generate_cobertura_xml")
@patch("agent_cover.sdk.scan_static_definitions")
@patch("agent_cover.sdk.get_config")
@patch("os.makedirs")
def test_generate_report_workflow(mock_mkdir, mock_cfg, mock_scan, mock_xml, mock_html):
    """Verifies that report generation triggers scanners and report builders."""
    generate_report(output_dir="/out", source_dir="/src")
    
    mock_mkdir.assert_called_with("/out")
    mock_scan.assert_called_once_with(root_path="/src")
    mock_html.assert_called_once()
    mock_xml.assert_called_once()