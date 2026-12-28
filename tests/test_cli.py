import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_suite_auditor.mutations import generate_mutations
from test_suite_auditor.report import make_report
from test_suite_auditor.runner import AuditResult, MutantResult, TestRun


class ReportTests(unittest.TestCase):
    def test_partial_score(self):
        mutations = generate_mutations("value = 1 > 0 and True")
        baseline = TestRun("passed", 0, 2, 0, "")
        killed = TestRun("failed", 1, 2, 0, "")
        passed = TestRun("passed", 0, 2, 0, "")
        timeout = TestRun("timeout", None, None, None, "")
        result = AuditResult(baseline, [
            MutantResult(mutations[0], "killed", killed),
            MutantResult(mutations[1], "survived", passed),
            MutantResult(mutations[2], "timeout", timeout),
        ])
        report = make_report(result, "logic.py", "tests", 5)
        self.assertEqual(report["summary"]["mutation_score"], 50)
        self.assertEqual(report["summary"]["scored"], 2)
        self.assertEqual(report["summary"]["total"], 3)
        self.assertEqual(report["status"], "incomplete")

    def test_only_errors_have_no_score(self):
        mutation = generate_mutations("value = True")[0]
        baseline = TestRun("passed", 0, 1, 0, "")
        error = TestRun("error", 1, None, None, "")
        result = AuditResult(baseline, [
            MutantResult(mutation, "error", error),
        ])
        report = make_report(result, "logic.py", "tests", 5)
        self.assertIsNone(report["summary"]["mutation_score"])
        self.assertEqual(report["status"], "incomplete")


class CLITests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "tests").mkdir()
        self.source = "def check(x):\n    return x > 0 and True\n"
        (self.root / "logic.py").write_text(self.source)
        self.test_file = self.root / "tests" / "test_logic.py"
        self.test_file.write_text(
            "import unittest\nfrom logic import check\n"
            "class Tests(unittest.TestCase):\n"
            "    def test_zero(self):\n"
            "        self.assertFalse(check(0))\n"
        )

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "test_suite_auditor",
             str(self.root), "logic.py", *args],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, timeout=15,
        )

    def test_json_and_console(self):
        path = self.root / "report.json"
        run = self.cli("--json", str(path))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Mutation score: 66.67%", run.stdout)
        report = json.loads(path.read_text())
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["summary"]["killed"], 2)
        self.assertEqual(report["summary"]["survived"], 1)
        self.assertEqual(report["summary"]["scored"], 3)
        self.assertEqual(len(report["mutants"]), 3)
        self.assertIn("test_zero", report["baseline"]["output"])
        self.assertEqual((self.root / "logic.py").read_text(), self.source)

    def test_threshold_failure(self):
        run = self.cli("--min-score", "80")
        self.assertEqual(run.returncode, 1)
        self.assertIn("Audit status: below_threshold", run.stdout)

    def test_threshold_pass(self):
        run = self.cli("--min-score", "60")
        self.assertEqual(run.returncode, 0)

    def test_invalid_threshold(self):
        for value in ("101", "-1", "nan", "inf"):
            with self.subTest(value=value):
                self.assertEqual(self.cli("--min-score", value).returncode, 2)

    def test_invalid_timeout(self):
        self.assertEqual(self.cli("--timeout", "0").returncode, 2)

    def test_baseline_failure_report(self):
        self.test_file.write_text(
            self.test_file.read_text().replace("assertFalse", "assertTrue")
        )
        path = self.root / "report.json"
        run = self.cli("--json", str(path))
        self.assertEqual(run.returncode, 1)
        report = json.loads(path.read_text())
        self.assertEqual(report["status"], "baseline_failed")
        self.assertEqual(report["mutants"], [])
        self.assertIsNone(report["summary"]["mutation_score"])

    def test_no_mutations(self):
        (self.root / "logic.py").write_text("def check(x):\n    return x\n")
        run = self.cli()
        self.assertEqual(run.returncode, 1)
        self.assertIn("Mutation score: N/A", run.stdout)
        self.assertIn("Audit status: no_mutations", run.stdout)

    def test_refuses_to_overwrite_report(self):
        path = self.root / "report.json"
        path.write_text("keep this")
        run = self.cli("--json", str(path))
        self.assertEqual(run.returncode, 2)
        self.assertEqual(path.read_text(), "keep this")


if __name__ == "__main__":
    unittest.main()
