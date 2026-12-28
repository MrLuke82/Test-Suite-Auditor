"""Summarize audit results and prepare a JSON report."""

from dataclasses import asdict

from .runner import AuditResult


def summarize(result: AuditResult) -> dict:
    counts = dict.fromkeys(("killed", "survived", "timeout", "error"), 0)
    for mutant in result.mutants:
        counts[mutant.status] += 1

    scored = counts["killed"] + counts["survived"]
    score = 100 * counts["killed"] / scored if scored else None

    return {
        "total": len(result.mutants),
        **counts,
        "scored": scored,
        "mutation_score": score,
    }


def make_report(result, target, test_dir, timeout, min_score=None):
    summary = summarize(result)
    score = summary["mutation_score"]

    if result.baseline.status != "passed":
        status = "baseline_" + result.baseline.status
    elif summary["error"] or summary["timeout"]:
        status = "incomplete"
    elif not summary["total"]:
        status = "no_mutations"
    elif min_score is not None and score < min_score:
        status = "below_threshold"
    else:
        status = "complete"

    return {
        "schema_version": 1,
        "target": str(target),
        "test_dir": str(test_dir),
        "timeout_seconds": timeout,
        "min_score": min_score,
        "status": status,
        "summary": summary,
        "baseline": asdict(result.baseline),
        "mutants": [asdict(mutant) for mutant in result.mutants],
    }
