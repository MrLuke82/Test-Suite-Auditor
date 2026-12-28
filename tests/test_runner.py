import tempfile
import unittest
from pathlib import Path

from test_suite_auditor.runner import audit


class RunnerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / "tests").mkdir()

    def project(self, source, tests):
        (self.root / "logic.py").write_text(source, encoding="utf-8")
        (self.root / "tests" / "test_logic.py").write_text(
            "import unittest\nfrom logic import check\n\n"
            "class LogicTests(unittest.TestCase):\n" + tests,
            encoding="utf-8",
        )

    def run_audit(self, timeout=5):
        return audit(self.root, "logic.py", timeout=timeout)

    def test_killed_and_survived(self):
        source = "def check(x):\n    return x > 0 and True\n"
        self.project(source,
                     "    def test_zero(self):\n"
                     "        self.assertFalse(check(0))\n")
        result = self.run_audit()
        self.assertEqual(result.baseline.status, "passed")
        self.assertEqual([m.status for m in result.mutants],
                         ["killed", "killed", "survived"])
        self.assertEqual((self.root / "logic.py").read_text(), source)

    def test_baseline_failure_stops_audit(self):
        self.project("def check(x):\n    return x > 0\n",
                     "    def test_zero(self):\n"
                     "        self.assertTrue(check(0))\n")
        result = self.run_audit()
        self.assertEqual(result.baseline.status, "failed")
        self.assertEqual(result.mutants, [])

    def test_empty_suite_stops_audit(self):
        (self.root / "logic.py").write_text("value = True\n")
        result = self.run_audit()
        self.assertEqual(result.baseline.status, "error")
        self.assertEqual(result.baseline.tests, 0)
        self.assertEqual(result.mutants, [])

    def test_skipped_suite_stops_audit(self):
        self.project("def check(x):\n    return x > 0\n",
                     "    @unittest.skip('skip')\n"
                     "    def test_zero(self):\n"
                     "        pass\n")
        result = self.run_audit()
        self.assertEqual(result.baseline.status, "error")
        self.assertEqual(result.baseline.skipped, 1)
        self.assertEqual(result.mutants, [])

    def test_mutant_timeout(self):
        self.project("def check(x):\n    while False:\n        pass\n    return x\n",
                     "    def test_value(self):\n"
                     "        self.assertEqual(check(1), 1)\n")
        result = self.run_audit(timeout=2)
        self.assertEqual(result.baseline.status, "passed")
        self.assertEqual(result.mutants[0].status, "timeout")

    def test_isolated_copies(self):
        self.project("def check(x):\n    return x > 0 and True\n",
                     "    def test_copy(self):\n"
                     "        from pathlib import Path\n"
                     "        marker = Path('marker')\n"
                     "        self.assertFalse(marker.exists())\n"
                     "        marker.touch()\n")
        result = self.run_audit()
        self.assertEqual(result.baseline.status, "passed")
        self.assertEqual([m.status for m in result.mutants],
                         ["survived"] * 3)
        self.assertFalse((self.root / "marker").exists())

    def test_mutant_process_exit_is_error(self):
        self.project("def check(x):\n    if False:\n        import os\n"
                     "        os._exit(1)\n    return x\n",
                     "    def test_value(self):\n"
                     "        self.assertEqual(check(1), 1)\n")
        result = self.run_audit()
        self.assertEqual(result.mutants[0].status, "error")

    def test_mutant_skips_test(self):
        self.project("def check(x):\n    return False\n",
                     "    @unittest.skipIf(check(0), 'skip')\n"
                     "    def test_one(self):\n"
                     "        pass\n"
                     "    def test_two(self):\n"
                     "        pass\n")
        result = self.run_audit()
        self.assertEqual(result.mutants[0].run.status, "passed")
        self.assertEqual(result.mutants[0].status, "error")

    def test_paths_outside_project_are_rejected(self):
        with self.assertRaises(ValueError):
            audit(self.root, "../logic.py")
        with self.assertRaises(ValueError):
            audit(self.root, self.root / "logic.py")

    def test_symlink_is_rejected(self):
        self.project("def check(x):\n    return True\n",
                     "    def test_one(self):\n        pass\n")
        (self.root / "link").symlink_to(self.root / "logic.py")
        with self.assertRaises(ValueError):
            self.run_audit()

    def test_baseline_timeout(self):
        self.project("def check(x):\n    while True:\n        pass\n",
                     "    def test_one(self):\n        check(1)\n")
        result = self.run_audit(timeout=2)
        self.assertEqual(result.baseline.status, "timeout")
        self.assertEqual(result.mutants, [])

    def test_source_encoding_and_line_endings(self):
        self.project("def check(x):\n    return x > 0\n",
                     "    def test_zero(self):\n"
                     "        self.assertFalse(check(0))\n")
        source = b"# coding: latin-1\r\n# caf\xe9\r\ndef check(x):\r\n    return x > 0\r\n"
        (self.root / "logic.py").write_bytes(source)
        result = self.run_audit()
        self.assertEqual(result.mutants[0].status, "killed")
        self.assertEqual((self.root / "logic.py").read_bytes(), source)

    def test_no_mutations(self):
        self.project("def check(x):\n    return x\n",
                     "    def test_value(self):\n"
                     "        self.assertEqual(check(1), 1)\n")
        result = self.run_audit()
        self.assertEqual(result.baseline.status, "passed")
        self.assertEqual(result.mutants, [])


if __name__ == "__main__":
    unittest.main()
