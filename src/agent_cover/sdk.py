"""Main entry point for the AgentCover SDK.

This module provides the high-level functions to manually control the coverage process.
Use this if you are running agents outside of a standard pytest environment (e.g.,
in a custom script or a notebook).

Exposed Functions:
    - [`start_coverage`][agent_cover.sdk.start_coverage]: Initializes and starts tracking.
    - [`generate_report`][agent_cover.sdk.generate_report]: Dumps the results to HTML/XML.
"""

import atexit
import logging
import os
import sys
from typing import Callable, Optional

from .config import get_config, load_config
from .discovery import discover_repository_modules
from .instrumentation import (
    instrument_all,
    instrument_promptflow,
    scan_static_definitions,
)
from .registry import registry
from .reporting.html import generate_html_report
from .reporting.xml import generate_cobertura_xml

logger = logging.getLogger(__name__)


# --- ATEXIT ABSTRACTION ---
def _default_atexit_registrar(func: Callable, *args, **kwargs):
    """Registers a function to be executed at program termination.

    This serves as a default wrapper around `atexit.register`.

    Args:
        func (Callable): The function to be executed at exit.
        *args: Variable length argument list to pass to the function.
        **kwargs: Arbitrary keyword arguments to pass to the function.
    """
    atexit.register(func, *args, **kwargs)


def start_coverage(
    source_dir: Optional[str] = None,
    report_dir: str = "agent_coverage_report",
    auto_save: bool = True,
    atexit_registrar: Optional[Callable] = None,
):
    """Manually starts the coverage tracking process.

    This function initializes configuration, instruments the code, performs
    static discovery of modules, and optionally registers an exit handler
    to save reports automatically.

    Args:
        source_dir (Optional[str]): The root directory of the source code to cover.
            Defaults to the current working directory.
        report_dir (str): The directory where coverage reports will be saved.
            Defaults to "agent_coverage_report".
        auto_save (bool): If True, registers an `atexit` hook to generate reports
            automatically when the script finishes.
        atexit_registrar (Optional[Callable]): Dependency injection for testing.

    Examples:
        **Basic Usage:**
        ```python
        from agent_cover.sdk import start_coverage

        # Start tracking and auto-save on exit
        start_coverage(source_dir="./src")

        # Run your agent logic...
        ```
    """
    # <--- ATEXIT INJECTION
    if atexit_registrar is None:
        atexit_registrar = _default_atexit_registrar

    # 1. Load Configuration
    root = source_dir if source_dir else os.getcwd()
    if os.path.abspath(root) not in sys.path:
        sys.path.insert(0, os.path.abspath(root))

    load_config(root)

    # 2. Activate Patcher/Instrumentation
    instrument_all()
    instrument_promptflow()

    # 3. Static Discovery
    try:
        discover_repository_modules(root_path=root)
        scan_static_definitions(root_path=root)
    except Exception as e:
        logger.warning(f"SDK Discovery warning: {e}", exc_info=True)

    # 4. Auto-Save Hook (Mockable)
    if auto_save:

        def _exit_handler():
            logger.debug(f"Process exiting. Generating report in {report_dir}...")
            generate_report(output_dir=report_dir, source_dir=root)

        atexit_registrar(_exit_handler)
        logger.debug(f"🛡️ Coverage started (Report will be saved to {report_dir})")


def generate_report(
    output_dir: str = "coverage_report",
    xml_file: str = "coverage.xml",
    source_dir: Optional[str] = None,
):
    """Generates coverage reports immediately and saves them to the disk.

    This is useful if you disabled `auto_save` in `start_coverage` or wish
    to generate intermediate reports.

    Args:
        output_dir (str): The directory for HTML output.
        xml_file (str): The filename for the Cobertura XML output.
        source_dir (Optional[str]): If provided, triggers a re-scan of static definitions.

    Returns:
        None
    """
    if source_dir:
        try:
            scan_static_definitions(root_path=source_dir)
        except Exception as e:
            logger.warning(e, exc_info=True)

    config = get_config()

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # HTML Report generation
    generate_html_report(
        registry.definitions,
        registry.executions,
        output_dir,
        decision_config=config,
        decision_hits=registry.decision_hits,
    )

    # XML (Cobertura) Report generation
    xml_path = os.path.join(output_dir, xml_file)
    generate_cobertura_xml(
        registry.definitions,
        registry.executions,
        config,
        registry.decision_hits,
        xml_path,
    )

    logger.debug(f"✅ Report ready at {os.path.abspath(output_dir)}/index.html")
