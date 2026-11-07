import os
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SandboxExecutionResult(BaseModel):
    success: bool = Field(..., description="True if code executed and all tests passed with exit code 0")
    exit_code: int = Field(..., description="Process exit code")
    stdout: str = Field(default="", description="Captured standard output")
    stderr: str = Field(default="", description="Captured standard error")
    execution_time_ms: int = Field(default=0, description="Execution duration in milliseconds")
    tests_run: int = Field(default=0, description="Total number of test assertions/cases executed")
    tests_passed: int = Field(default=0, description="Number of passed tests")
    tests_failed: int = Field(default=0, description="Number of failed tests")
    errors_detected: List[str] = Field(default_factory=list, description="Extracted error messages or tracebacks")


class SandboxRunner:
    """Deterministic, isolated test runner executing code in a sandboxed process with timeouts."""

    DEFAULT_TIMEOUT_SECONDS = 15

    @staticmethod
    def execute_python_code(
        code_files: List[Dict[str, str]],
        test_files: Optional[List[Dict[str, str]]] = None,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> SandboxExecutionResult:
        """Write source and test files to an isolated tempdir and run automated unit tests."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # 1. Write source files
            main_script = None
            for f in code_files:
                fname = f.get("filename", "solution.py")
                fpath = os.path.join(temp_dir, fname)
                with open(fpath, "w", encoding="utf-8") as fp:
                    fp.write(f.get("content", ""))
                if not main_script:
                    main_script = fpath

            # 2. Write test files
            first_test_file = None
            if test_files:
                for tf in test_files:
                    tfname = tf.get("filename", "test_solution.py")
                    tfpath = os.path.join(temp_dir, tfname)
                    with open(tfpath, "w", encoding="utf-8") as fp:
                        fp.write(tf.get("content", ""))
                    if not first_test_file:
                        first_test_file = tfpath

            # 3. Determine command to execute
            # If test files exist, invoke pytest on the test directory; otherwise run the main script
            if first_test_file:
                cmd = [sys.executable, "-m", "pytest", temp_dir, "-v"]
            elif main_script:
                cmd = [sys.executable, main_script]
            else:
                return SandboxExecutionResult(
                    success=True,
                    exit_code=0,
                    stdout="No executable code files provided.",
                )

            # 4. Execute inside subprocess with timeout
            start_time = time.perf_counter()
            try:
                proc = subprocess.run(
                    cmd,
                    cwd=temp_dir,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                )
                duration_ms = int((time.perf_counter() - start_time) * 1000)
                stdout = proc.stdout
                stderr = proc.stderr
                exit_code = proc.returncode

            except subprocess.TimeoutExpired as e:
                duration_ms = int((time.perf_counter() - start_time) * 1000)
                return SandboxExecutionResult(
                    success=False,
                    exit_code=-1,
                    stdout=e.stdout or "",
                    stderr=f"Execution timed out after {timeout_seconds} seconds (possible infinite loop).",
                    execution_time_ms=duration_ms,
                    errors_detected=[f"TimeoutExpired: Process terminated after {timeout_seconds}s limit"],
                )
            except Exception as e:
                duration_ms = int((time.perf_counter() - start_time) * 1000)
                return SandboxExecutionResult(
                    success=False,
                    exit_code=-1,
                    stderr=str(e),
                    execution_time_ms=duration_ms,
                    errors_detected=[f"SubprocessExecutionError: {str(e)}"],
                )

            # 5. Parse test results from stdout
            tests_passed, tests_failed, tests_run, errors = SandboxRunner._parse_test_summary(
                stdout, stderr, exit_code
            )

            is_success = exit_code == 0 and tests_failed == 0

            return SandboxExecutionResult(
                success=is_success,
                exit_code=exit_code,
                stdout=stdout,
                stderr=stderr,
                execution_time_ms=duration_ms,
                tests_run=tests_run,
                tests_passed=tests_passed,
                tests_failed=tests_failed,
                errors_detected=errors,
            )

    @staticmethod
    def _parse_test_summary(stdout: str, stderr: str, exit_code: int) -> tuple[int, int, int, List[str]]:
        """Extract test counts and errors from pytest output."""
        tests_passed = 0
        tests_failed = 0
        errors: List[str] = []

        # Pytest summary line e.g. "== 5 passed, 1 failed in 0.12s =="
        passed_match = re.search(r"(\d+)\s+passed", stdout)
        if passed_match:
            tests_passed = int(passed_match.group(1))

        failed_match = re.search(r"(\d+)\s+failed", stdout)
        if failed_match:
            tests_failed = int(failed_match.group(1))

        error_match = re.search(r"(\d+)\s+error", stdout)
        if error_match:
            tests_failed += int(error_match.group(1))

        tests_run = tests_passed + tests_failed

        # If pytest was not run or no tests found, check exit code
        if tests_run == 0:
            if exit_code == 0:
                tests_run = 1
                tests_passed = 1
            else:
                tests_run = 1
                tests_failed = 1

        # Extract error messages from stderr or stdout
        if exit_code != 0:
            for line in (stderr + "\n" + stdout).splitlines():
                line_s = line.strip()
                if (
                    line_s.startswith("FAILED")
                    or line_s.startswith("ERROR")
                    or "Exception" in line_s
                    or "Traceback" in line_s
                    or "SyntaxError" in line_s
                ):
                    errors.append(line_s)

        return tests_passed, tests_failed, tests_run, errors[:10]
