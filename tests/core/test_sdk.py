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
from unittest.mock import patch

from agent_cover.sdk import generate_report, start_coverage

# ==========================================
# 1. START COVERAGE
# ==========================================


@patch("agent_cover.sdk.load_config")
@patch("agent_cover.sdk.instrument_all")
@patch("agent_cover.instrumentation.promptflow.instrument_promptflow")
@patch("agent_cover.sdk.discover_repository_modules")
@patch("agent_cover.instrumentation.promptflow.scan_promptflow_definitions")
def test_start_coverage_happy_path(
    mock_pf_scan, mock_disc, mock_pf_inst, mock_all, mock_load
):
    """Verifies the initialization sequence."""
    fake_root = "/app"

    with patch.object(sys, "path", []):
        start_coverage(source_dir=fake_root, auto_save=False)

        assert os.path.abspath(fake_root) in sys.path
        mock_load.assert_called_once_with(os.path.abspath(fake_root))
        mock_all.assert_called_once()
        mock_disc.assert_called_once()
        # Verify PromptFlow hooks are called
        mock_pf_scan.assert_called_once()
        mock_pf_inst.assert_called_once()


@patch("atexit.register")
def test_start_coverage_atexit_registration(mock_atexit):
    """Verifies that an exit handler is registered if auto_save=True."""
    with (
        patch("agent_cover.sdk.load_config"),
        patch("agent_cover.sdk.instrument_all"),
        patch("agent_cover.sdk.discover_repository_modules"),
        patch("agent_cover.instrumentation.promptflow.scan_promptflow_definitions"),
        patch("agent_cover.instrumentation.promptflow.instrument_promptflow"),
    ):
        start_coverage(auto_save=True)

        # Verify registration
        mock_atexit.assert_called()

        # Verify logic inside closure (optional, assumes we caught the right handler)
        registered_handler = mock_atexit.call_args[0][0]
        assert callable(registered_handler)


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

    mock_mkdir.assert_called_with("/out", exist_ok=True)

    mock_scan.assert_called_once_with(root_path="/src")
    mock_html.assert_called_once()
    mock_xml.assert_called_once()
