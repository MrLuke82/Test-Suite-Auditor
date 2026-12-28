"""Run unittest suites on separate copies of a local project."""

import io
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import tokenize
from dataclasses import dataclass
from pathlib import Path

from .mutations import Mutation, generate_mutations


IGNORED = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".coverage", "build", "dist",
}

HARNESS = """
import json
import sys
import unittest

suite = unittest.defaultTestLoader.discover(sys.argv[1])
result = unittest.TextTestRunner(verbosity=2).run(suite)
with open(sys.argv[2], "w", encoding="utf-8") as file:
    json.dump({
        "tests": result.testsRun,
        "skipped": len(result.skipped),
        "passed": result.wasSuccessful(),
    }, file)
sys.exit(0 if result.wasSuccessful() else 1)
"""


@dataclass(frozen=True)
class TestRun:
    status: str
    exit_code: int | None
    tests: int | None
    skipped: int | None
    output: str


@dataclass(frozen=True)
class MutantResult:
    mutation: Mutation
    status: str
    run: TestRun


@dataclass(frozen=True)
class AuditResult:
    baseline: TestRun
    mutants: list[MutantResult]


def _relative_path(value):
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Use a path inside the project")
    return path


def _copy_project(source, destination):
    def ignore(directory, names):
        ignored = {name for name in names if name in IGNORED}
        for name in set(names) - ignored:
            if (Path(directory) / name).is_symlink():
                raise ValueError(f"Symbolic link in project: {name}")
        return ignored

    shutil.copytree(source, destination, ignore=ignore, symlinks=True)


def _run_tests(folder, test_dir, timeout):
    result_path = folder.parent / f"{folder.name}.json"
    log_path = folder.parent / f"{folder.name}.log"
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "PYTHONPYCACHEPREFIX"):
        env.pop(name, None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    with log_path.open("wb") as log:
        process = subprocess.Popen(
            [sys.executable, "-c", HARNESS, str(test_dir), str(result_path)],
            cwd=folder,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=(os.name == "posix"),
        )
        try:
            code = process.wait(timeout=timeout)
        except BaseException as error:
            if os.name == "posix":
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                process.kill()
            process.wait()
            if not isinstance(error, subprocess.TimeoutExpired):
                raise
            output = log_path.read_text(encoding="utf-8", errors="replace")
            return TestRun("timeout", None, None, None, output)

    output = log_path.read_text(encoding="utf-8", errors="replace")
    try:
        data = json.loads(result_path.read_text(encoding="utf-8"))
        count = data["tests"]
        skipped = data["skipped"]
        passed = data["passed"]
    except (OSError, ValueError, KeyError, TypeError):
        return TestRun("error", code, None, None, output)

    status = "error"
    if code == 0 and passed and count > skipped:
        status = "passed"
    elif code == 1 and not passed and count > 0:
        status = "failed"
    return TestRun(status, code, count, skipped, output)


def audit(project_root, target_file, test_dir="tests", timeout=10.0):
    root = Path(project_root).resolve(strict=True)
    target = _relative_path(target_file)
    tests = _relative_path(test_dir)

    if not root.is_dir():
        raise ValueError("Project root must be a directory")
    if target.suffix != ".py" or not (root / target).is_file():
        raise ValueError("Target must be a Python file inside the project")
    if not (root / tests).is_dir():
        raise ValueError("Test directory does not exist")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Timeout must be finite and positive")

    with tempfile.TemporaryDirectory(prefix="suite-audit-") as directory:
        work = Path(directory).resolve()
        if work.is_relative_to(root):
            raise ValueError("Project root contains the temporary directory")

        snapshot = work / "snapshot"
        _copy_project(root, snapshot)
        if not (snapshot / target).is_file() or not (snapshot / tests).is_dir():
            raise ValueError("Target or test directory was excluded from the copy")

        raw = (snapshot / target).read_bytes()
        encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
        source = raw.decode(encoding)
        baseline_dir = work / "baseline"
        shutil.copytree(snapshot, baseline_dir)
        baseline = _run_tests(baseline_dir, tests, timeout)

        if baseline.status != "passed":
            return AuditResult(baseline, [])

        mutations = generate_mutations(source)
        results = []
        for mutation in mutations:
            folder = work / mutation.id
            shutil.copytree(snapshot, folder)
            (folder / target).write_bytes(mutation.apply(source).encode(encoding))
            run = _run_tests(folder, tests, timeout)

            if run.status == "failed":
                status = "killed"
            elif run.status == "passed":
                same_count = run.tests == baseline.tests
                same_skips = run.skipped == baseline.skipped
                status = "survived" if same_count and same_skips else "error"
            else:
                status = run.status

            results.append(MutantResult(mutation, status, run))
            shutil.rmtree(folder)

        return AuditResult(baseline, results)
