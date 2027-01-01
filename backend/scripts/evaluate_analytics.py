import argparse
import json
from dataclasses import asdict
from pathlib import Path

from app.analytics.evaluation import (
    EvaluationReport,
    evaluate_match,
)
from app.database.session import SessionLocal


def print_evaluation(
    report: EvaluationReport,
) -> None:
    print()
    print("=" * 65)
    print("TOUCHLINE AI - ANALYTICS EVALUATION")
    print("=" * 65)

    print(f"Match ID: {report.match_id}")

    print(f"Total checks: {report.total_checks}")

    print(f"Passed checks: {report.passed_count}")

    print(f"Failed checks: {report.failed_count}")

    status = "PASSED" if report.is_valid else "FAILED"

    print(f"Overall status: {status}")

    print("=" * 65)

    if report.is_valid:
        print("\nAll implemented analytics integrity checks passed.")

        return

    print("\nFAILED CHECKS")
    print("-" * 65)

    for check in report.failed_checks:
        print()
        print(f"Check: {check.name}")
        print(f"Detail: {check.detail}")


def export_evaluation(
    report: EvaluationReport,
    output_path: Path,
) -> None:
    payload = {
        "match_id": report.match_id,
        "summary": {
            "total_checks": report.total_checks,
            "passed_count": report.passed_count,
            "failed_count": report.failed_count,
            "is_valid": report.is_valid,
        },
        "checks": [asdict(check) for check in report.checks],
    }

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            payload,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nEvaluation report exported to: {output_path.resolve()}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=("Validate a unified football match analytics report.")
    )

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Optional JSON evaluation report path",
    )

    args = parser.parse_args()

    with SessionLocal() as session:
        try:
            report = evaluate_match(
                session,
                args.match_id,
            )

        except ValueError as error:
            parser.error(str(error))

    print_evaluation(report)

    if args.output is not None:
        export_evaluation(
            report,
            args.output,
        )

    return 0 if report.is_valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
