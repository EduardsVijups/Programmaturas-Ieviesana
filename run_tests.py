import sys
import subprocess
import json
import logging
import os
from datetime import datetime
from pathlib import Path


# Configure logging
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "test_run.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def run_tests():
    project_root = Path(__file__).parent

    # Run pytest with JSON output
    cmd = [
        sys.executable, "-m", "pytest",
        "tests/",
        "-v",
        "--tb=short",
        "--json-report",
        "--json-report-file=-",  # Output to stdout
    ]

    env = {
        **os.environ,
        "PYTHONPATH": str(project_root),
    }

    logger.info("=" * 60)
    logger.info("Starting test run")
    logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Project root: {project_root}")
    logger.info("=" * 60)

    try:
        result = subprocess.run(
            cmd,
            cwd=project_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )

        # Parse JSON output from pytest
        json_output = None
        for line in result.stdout.splitlines():
            if line.strip().startswith('{'):
                try:
                    json_output = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue

        if json_output:
            log_results(json_output)
        else:
            # Fallback: parse text output
            log_from_text(result.stdout)

        # Log summary
        if result.returncode == 0:
            logger.info("=" * 60)
            logger.info("ALL TESTS PASSED")
            logger.info("=" * 60)
            return True
        else:
            logger.error("=" * 60)
            logger.error("SOME TESTS FAILED")
            logger.error("=" * 60)
            return False

    except subprocess.TimeoutExpired:
        logger.error("Test run timed out after 120 seconds")
        return False
    except Exception as e:
        logger.exception(f"Error running tests: {e}")
        return False


def log_results(report):
    tests = report.get("tests", [])
    summary = report.get("summary", {})

    passed = summary.get("passed", 0)
    failed = summary.get("failed", 0)
    errors = summary.get("error", 0)
    skipped = summary.get("skipped", 0)
    total = passed + failed + errors + skipped

    logger.info(f"Total tests: {total}")
    logger.info(f"  Passed: {passed}")
    logger.info(f"  Failed: {failed}")
    logger.info(f"  Errors: {errors}")
    logger.info(f"  Skipped: {skipped}")
    logger.info("-" * 60)

    for test in tests:
        nodeid = test.get("nodeid", "unknown")
        outcome = test.get("outcome", "unknown")
        duration = test.get("duration", 0)

        # Short name for logging
        short_name = nodeid.split("::")[-1] if "::" in nodeid else nodeid

        if outcome == "passed":
            logger.info(f"  [PASS] {short_name} ({duration:.3f}s)")
        elif outcome == "failed":
            logger.error(f"  [FAIL] {short_name} ({duration:.3f}s)")
            # Log failure details if available
            if "call" in test and "traceback" in test["call"]:
                for line in test["call"]["traceback"].splitlines()[-3:]:
                    logger.error(f"    {line}")
        elif outcome == "error":
            logger.error(f"  ✗ {short_name} (ERROR) ({duration:.3f}s)")
        elif outcome == "skipped":
            logger.warning(f"  ⊘ {short_name} (SKIPPED)")
        else:
            logger.warning(f"  ? {short_name} ({outcome})")


def log_from_text(output):
    lines = output.splitlines()

    for line in lines:
        if "test_" in line and ("PASSED" in line or "FAILED" in line or "ERROR" in line):
            if "PASSED" in line:
                logger.info(f"  [PASS] {line.strip()}")
            elif "FAILED" in line:
                logger.error(f"  [FAIL] {line.strip()}")
            elif "ERROR" in line:
                logger.error(f"  [FAIL] {line.strip()} (ERROR)")


run_tests()