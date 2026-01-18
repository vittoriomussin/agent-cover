"""Tests for the CLI Entry Point.

**Scope:** `agent_cover.cli` module.
**Goal:** Verify the orchestration logic, bootstrapping mechanism, and data aggregation.

This test suite covers:
1.  **Bootstrapping**: Verifies `sitecustomize.py` creation and PYTHONPATH injection.
2.  **Orchestration**: Ensures `subprocess.run` receives the correct environment variables.
3.  **Aggregation**: Verifies that `fragment_*.json` files are found, merged, and cleaned up.
4.  **Error Handling**: Verifies graceful exit on missing commands or corrupt fragments.
"""

import json
import sys
from unittest.mock import call, mock_open, patch

import pytest

from agent_cover import cli

# ==========================================
# 1. Main Execution & Bootstrapping
# ==========================================


@patch("gettext.dgettext", side_effect=lambda domain, msg: msg)
@patch("subprocess.run")
@patch("tempfile.mkdtemp")
@patch("shutil.rmtree")
@patch("os.path.exists")
@patch("builtins.open", new_callable=mock_open)
@patch("agent_cover.cli.aggregate_and_report")
def test_cli_main_happy_path(
    mock_aggregate,
    mock_file,
    mock_exists,
    mock_rmtree,
    mock_mkdtemp,
    mock_subprocess,
    mock_gettext,
):
    """Verifies the standard execution flow of the `run` command.

    Steps verified:
    1. Temp dir creation.
    2. sitecustomize.py injection (bootstrap).
    3. PYTHONPATH modification.
    4. Subprocess execution.
    5. Cleanup.
    """
    # Setup Mocks
    mock_mkdtemp.return_value = "/tmp/ac_bootstrap_123"
    mock_subprocess.return_value.returncode = 0
    mock_exists.return_value = True  # Pretend temp dir exists for cleanup

    # Simulate command line args
    test_args = ["agent-cover", "run", "--report-dir", "out", "python", "script.py"]

    with patch.object(sys, "argv", test_args):
        # We need to catch sys.exit to inspect the mock state
        with pytest.raises(SystemExit) as e:
            cli.main()
        assert e.value.code == 0

    # 1. Verify Bootstrap Creation
    expected_sitecustomize = "/tmp/ac_bootstrap_123/sitecustomize.py"
    mock_file.assert_called_with(expected_sitecustomize, "w", encoding="utf-8")

    # Verify content written includes bootstrapping logic
    handle = mock_file()
    # Join all writes to check content if multiple write calls happened
    written_content = "".join(args[0] for args, _ in handle.write.call_args_list)
    assert "agent_cover.sdk" in written_content
    assert "source_path =" in written_content

    # 2. Verify Subprocess Execution with Modified Env
    assert mock_subprocess.called
    args, kwargs = mock_subprocess.call_args
    cmd_executed = args[0]
    env_used = kwargs["env"]

    assert cmd_executed == ["python", "script.py"]

    # Critical Check: PYTHONPATH injection
    # It should prepend our temp dir
    assert env_used["PYTHONPATH"].startswith("/tmp/ac_bootstrap_123")
    assert env_used["PYTHONDONTWRITEBYTECODE"] == "1"

    # 3. Verify Aggregation Trigger
    mock_aggregate.assert_called_once()

    # 4. Verify Cleanup
    mock_rmtree.assert_called_with("/tmp/ac_bootstrap_123")


@patch("gettext.dgettext", side_effect=lambda domain, msg: msg)
@patch("subprocess.run")
def test_cli_handles_subprocess_failure(mock_subprocess, mock_gettext):
    """Verifies that the CLI passes through the subprocess exit code."""
    mock_subprocess.return_value.returncode = 127  # Example failure code

    test_args = ["agent-cover", "run", "failing_cmd"]

    with patch.object(sys, "argv", test_args):
        # Patch aggregation to do nothing (and patch open to allow bootstrap write)
        with (
            patch("agent_cover.cli.aggregate_and_report"),
            patch("builtins.open", mock_open()),
        ):
            with pytest.raises(SystemExit) as e:
                cli.main()
            assert e.value.code == 127


def test_cli_missing_command_args(capsys):
    """Verifies error message when no target command is provided."""
    test_args = ["agent-cover", "run", "--report-dir", "foo"]

    with patch.object(sys, "argv", test_args):
        with pytest.raises(SystemExit) as e:
            cli.main()
        assert e.value.code == 1

    captured = capsys.readouterr()
    assert "Error: No target command provided" in captured.err


@patch("gettext.dgettext", side_effect=lambda domain, msg: msg)
@patch("subprocess.run")
@patch("shutil.rmtree")
@patch("tempfile.mkdtemp")
@patch("builtins.open", new_callable=mock_open)
@patch("os.path.exists")  # FIX 3: Mock exists check to ensure cleanup triggers
def test_cli_cleanup_on_exception(
    mock_exists, mock_file, mock_mkdtemp, mock_rmtree, mock_subprocess, mock_gettext
):
    """Verifies that the temp directory is cleaned up even if subprocess raises an exception."""
    mock_mkdtemp.return_value = "/tmp/cleanup_test"
    # Ensure exists check returns True so rmtree is called
    mock_exists.return_value = True

    # Simulate a crash in subprocess.run (e.g., KeyboardInterrupt)
    mock_subprocess.side_effect = KeyboardInterrupt("Ctrl+C")

    test_args = ["agent-cover", "run", "cmd"]

    with patch.object(sys, "argv", test_args):
        with pytest.raises(KeyboardInterrupt):
            cli.main()

    # Cleanup must happen in 'finally' block
    mock_rmtree.assert_called_with("/tmp/cleanup_test")


# ==========================================
# 2. Aggregation Logic
# ==========================================


@patch("agent_cover.sdk.generate_report")
@patch("agent_cover.config.load_config")
@patch("agent_cover.instrumentation.scan_static_definitions")
@patch("agent_cover.instrumentation.instrument_all")
@patch("glob.glob")
@patch("os.remove")
@patch("agent_cover.registry.registry")
def test_aggregate_happy_path(
    mock_registry,
    mock_remove,
    mock_glob,
    mock_inst,
    mock_scan,
    mock_load,
    mock_gen_report,
):
    """Verifies correct merging of fragments into the registry."""
    # 1. Simulate finding fragments
    mock_glob.return_value = ["/logs/fragment_1.json", "/logs/fragment_2.json"]

    # 2. Simulate reading fragments
    fragment_1 = {"executions": ["id1"], "decision_hits": {"d1": ["A"]}}
    fragment_2 = {"executions": ["id2"], "decision_hits": {"d1": ["B"]}}

    # We use side_effect on mock_open to return different contents
    with patch("builtins.open", mock_open()) as mocked_file:  # noqa
        # Configure side effect for file reading
        # mock_open isn't great at handling multiple files with different content iteratively
        # so we mock json.load instead.
        with patch("json.load", side_effect=[fragment_1, fragment_2]):
            cli.aggregate_and_report("/logs", "/src")

    # 3. Verify Hydration
    mock_load.assert_called_with("/src")
    mock_inst.assert_called_once()
    mock_scan.assert_called_with(root_path="/src")

    # 4. Verify Merge Calls
    assert mock_registry.merge.call_count == 2
    mock_registry.merge.assert_has_calls([call(fragment_1), call(fragment_2)])

    # 5. Verify Cleanup
    assert mock_remove.call_count == 2
    mock_remove.assert_has_calls(
        [call("/logs/fragment_1.json"), call("/logs/fragment_2.json")]
    )

    # 6. Verify Report Generation
    mock_gen_report.assert_called_once_with(
        output_dir="/logs", xml_file="coverage.xml", source_dir="/src"
    )


@patch("agent_cover.sdk.generate_report")
@patch("glob.glob")
def test_aggregate_no_fragments_warning(mock_glob, mock_gen_report, capsys):
    """Verifies that absence of fragments logs a warning and skips reporting."""
    mock_glob.return_value = []

    # Mock hydration dependencies to avoid import side-effects
    with (
        patch("agent_cover.config.load_config"),
        patch("agent_cover.instrumentation.scan_static_definitions"),
        patch("agent_cover.instrumentation.instrument_all"),
    ):
        cli.aggregate_and_report("/empty_logs", "/src")

    # Check output for warning
    captured = capsys.readouterr()
    assert "Warning: No worker fragments found" in captured.out

    # Should NOT generate report
    mock_gen_report.assert_not_called()


@patch("glob.glob")
@patch("agent_cover.registry.registry")
def test_aggregate_corrupt_fragment_resilience(mock_registry, mock_glob, capsys):
    """Verifies that a corrupt JSON file does not stop the aggregation of valid files."""
    mock_glob.return_value = ["/logs/corrupt.json", "/logs/valid.json"]

    valid_data = {"executions": ["ok"]}

    with patch("builtins.open", mock_open()):
        # First load fails (JSONDecodeError), second succeeds
        with patch(
            "json.load", side_effect=[json.JSONDecodeError("Fail", "", 0), valid_data]
        ):
            # Mock other deps
            with (
                patch("agent_cover.sdk.generate_report"),
                patch("agent_cover.config.load_config"),
                patch("os.remove") as mock_remove,
                patch("agent_cover.instrumentation.scan_static_definitions"),
            ):
                cli.aggregate_and_report("/logs", "/src")

    # Verify Warning printed
    captured = capsys.readouterr()
    assert "Error merging fragment /logs/corrupt.json" in captured.out

    # Verify Valid data was merged
    mock_registry.merge.assert_called_once_with(valid_data)

    # Verify only valid file was removed (corrupt file usually stays for inspection,
    # logic in aggregate_and_report: os.remove is inside the try block, so corrupt is NOT removed)
    mock_remove.assert_called_once_with("/logs/valid.json")
