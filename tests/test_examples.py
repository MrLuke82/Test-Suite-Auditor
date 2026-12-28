import unittest
from pathlib import Path

from test_suite_auditor.report import make_report
from test_suite_auditor.runner import audit


class ExampleTests(unittest.TestCase):
    def test_order_pricing_comparison(self):
        project = Path(__file__).resolve().parents[1] / "examples" / "order_pricing"
        target = project / "pricing.py"
        original = target.read_bytes()

        basic = audit(project, "pricing.py", "tests_basic")
        extended = audit(project, "pricing.py", "tests_extended")

        for result in (basic, extended):
            self.assertEqual(result.baseline.status, "passed")
            self.assertEqual(len(result.mutants), 8)

        self.assertEqual([m.mutation for m in basic.mutants],
                         [m.mutation for m in extended.mutants])

        basic_report = make_report(basic, "pricing.py", "tests_basic", 10, 80)
        extended_report = make_report(extended, "pricing.py", "tests_extended", 10, 80)

        self.assertEqual(basic.baseline.tests, 2)
        self.assertEqual(extended.baseline.tests, 8)
        self.assertEqual(basic_report["summary"]["mutation_score"], 25)
        self.assertEqual(extended_report["summary"]["mutation_score"], 100)
        self.assertEqual(basic_report["status"], "below_threshold")
        self.assertEqual(extended_report["status"], "complete")
        self.assertEqual(target.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
