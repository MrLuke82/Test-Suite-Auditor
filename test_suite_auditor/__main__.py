"""Command line entry point for Test Suite Auditor."""

import argparse
import json
import math
import sys
import tokenize
from pathlib import Path

from .report import make_report
from .runner import audit


def percentage(value):
    number = float(value)
    if not math.isfinite(number) or not 0 <= number <= 100:
        raise argparse.ArgumentTypeError("Use a percentage from 0 to 100")
    return number


def print_report(report):
    baseline = report["baseline"]
    summary = report["summary"]

    print(f"Target: {report['target']}")
    print(f"Baseline: {baseline['status']}")

    if baseline["tests"] is not None:
        print(f"Baseline tests: {baseline['tests']} "
              f"(skipped: {baseline['skipped']})")

    if baseline["status"] != "passed":
        print(baseline["output"].rstrip())

    for mutant in report["mutants"]:
        mutation = mutant["mutation"]
        print(f"{mutation['id']}  "
              f"{mutation['line']}:{mutation['column']}  "
              f"{mutation['original']} -> {mutation['replacement']}  "
              f"{mutant['status']}")

    print()
    print(f"Mutations: {summary['total']}")
    print(f"Killed: {summary['killed']}")
    print(f"Survived: {summary['survived']}")
    print(f"Timeouts: {summary['timeout']}")
    print(f"Errors: {summary['error']}")
    print(f"Scored mutations: {summary['scored']}/{summary['total']}")

    score = summary["mutation_score"]
    print(f"Mutation score: {score:.2f}%" if score is not None
          else "Mutation score: N/A")

    if report["min_score"] is not None:
        print(f"Minimum score: {report['min_score']:g}%")
    print(f"Audit status: {report['status']}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="test-suite-auditor",
        description="Measure how well a unittest suite detects code mutations.",
    )
    parser.add_argument("project", type=Path, help="Local project directory")
    parser.add_argument("target", type=Path, help="Python file inside the project")
    parser.add_argument("--tests", type=Path, default=Path("tests"),
                        help="Test directory inside the project")
    parser.add_argument("--timeout", type=float, default=10.0,
                        help="Time limit in seconds per test run")
    parser.add_argument("--min-score", type=percentage,
                        help="Minimum mutation score for a successful audit")
    parser.add_argument("--json", type=Path, dest="json_report",
                        help="Write the report to a new JSON file")
    args = parser.parse_args(argv)

    try:
        if args.json_report is not None and args.json_report.exists():
            raise FileExistsError(f"Report already exists: {args.json_report}")

        result = audit(args.project, args.target, args.tests, args.timeout)
        report = make_report(result, args.target, args.tests,
                             args.timeout, args.min_score)

        if args.json_report is not None:
            with args.json_report.open("x", encoding="utf-8") as file:
                json.dump(report, file, indent=2, ensure_ascii=False,
                          allow_nan=False)
                file.write("\n")

    except (OSError, ValueError, SyntaxError, tokenize.TokenError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    print_report(report)
    if args.json_report is not None:
        print(f"Report saved: {args.json_report}")

    return 0 if report["status"] == "complete" else 1


if __name__ == "__main__":
    sys.exit(main())
