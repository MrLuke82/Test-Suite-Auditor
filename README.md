# Test Suite Auditor

[![Tests](https://github.com/MrLuke82/Test-Suite-Auditor/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/MrLuke82/Test-Suite-Auditor/actions/workflows/tests.yml)

A passing test suite can miss bugs. I built this tool to see which small changes a Python test suite can detect. It changes one part of the code at a time, runs the tests and shows which changes went undetected.

The project uses the Python standard library and runs each version of the code in a separate temporary copy of the project.

## Example

The sample project calculates order totals in cents, including a member discount and shipping costs. Both test suites pass on the original code. The difference becomes clear when the code is changed.

| Result | Basic suite | Extended suite |
|---|---:|---:|
| Test methods passed | 2/2 | 8/8 |
| Mutations generated | 8 | 8 |
| Killed | 2 | 8 |
| Survived | 6 | 0 |
| Mutation score | 25% | 100% |

The basic suite misses changes to membership rules, discount rounding and price thresholds. Adding tests for those cases brings the score to 100% for these eight mutations.

See the [sample code](examples/order_pricing/pricing.py), [basic suite](examples/order_pricing/tests_basic/test_pricing.py) and [extended suite](examples/order_pricing/tests_extended/test_pricing.py).

The [basic audit](evidence/basic_audit.txt), [extended audit](evidence/extended_audit.txt) and their [JSON reports](evidence/) record the runs on Python 3.14.4 under Ubuntu.

## Installation

Python 3.12 or later is required. From the repository directory:

    python3 -m venv .venv
    .venv/bin/python -m pip install .
    .venv/bin/test-suite-auditor --help

No third-party packages are needed at runtime.

## Usage

Run the audit on a Python file inside a project. The tool uses unittest discovery to find the test suite.

    .venv/bin/test-suite-auditor examples/order_pricing pricing.py \
        --tests tests_extended \
        --min-score 80 \
        --json extended-report.json

To run the same audit with the basic suite, change --tests to tests_basic and use a different report filename.

| Option | Purpose |
|---|---|
| `--tests` | Test directory inside the project (default: `tests`) |
| `--timeout` | Time limit per test run (default: 10 seconds) |
| `--min-score` | Minimum score from 0 to 100 |
| `--json` | Save results and test output in a new JSON file |

The tool does not overwrite report files.

## Interpreting results

The auditor runs the original suite first. If that run fails, times out or has no tests that execute, the audit stops.

| Status | Meaning |
|---|---|
| `killed` | The suite reports a failure or test error after a mutation |
| `survived` | The suite passes with the same test and skip counts |
| `timeout` | The test process exceeds its time limit |
| `error` | The run cannot be scored |

Mutation score = killed / (killed + survived) × 100.

Timeouts and errors are reported separately and mark the audit as incomplete. A score of 100% does not prove that the program is bug-free. Some surviving mutations may have the same effect as the original code.

Exit code 0 means the audit completed and met any configured threshold. Code 1 means the audit did not complete successfully or the score fell below the threshold. Code 2 signals invalid input or a CLI error such as a report write failure.

## How it works

The mutation engine uses Python's abstract syntax tree and tokenizer to locate arithmetic, comparison and Boolean operators as well as Boolean literals. It replaces a single token without reformatting the file. Each mutant starts from the same project copy.

The tool currently supports Python files and unittest suites. It does not cover every possible code change.

Temporary directories keep the auditor's own mutations away from the original files. They are not a security sandbox. Run the tool only on projects you trust because tests execute with your account's permissions. Review test output before sharing a report.

## Tests

    python3 -m unittest discover -s tests -v

The [test suite](tests/) has 36 test methods covering mutation generation, file copies, timeouts, reports, CLI options and the pricing example. The [local test log](evidence/unit_tests.txt) records the Ubuntu run.

The GitHub Actions workflow is configured to run the suite and check the installed command with Python 3.12, 3.13 and 3.14.

## About

I developed this as a portfolio project with AI assistance. The code, examples and test data were created for this repository without using client material.

## License

[MIT License](LICENSE).
