"""Evaluate Week 7 risk detection against expected findings."""

from __future__ import annotations

import argparse
import json
import sys

from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(BACKEND_ROOT),
)


from app.services.risk_detection import (
    AssessmentRequest,
    RiskEngine,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]


DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week7"
    / "risk_scenarios.json"
)


OUTPUT_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week7"
    / "evaluation_report.json"
)


def key(finding):

    return (

        finding["rule_id"],

        tuple(sorted(
            finding["document_ids"]
        )),

        tuple(sorted(
            finding["fields"]
        )),
    )


def rate(numerator, denominator):

    return (

        round(
            numerator / denominator,
            4,
        )

        if denominator

        else None
    )


def run(dataset):

    seen = set()

    records = []

    total_tp = 0
    total_fp = 0
    total_fn = 0

    total_agreement = 0
    total_findings = 0

    any_evidence = 0

    fully_evidenced = 0

    expected_evidence_findings = 0

    for case in dataset:

        scenario_id = case["scenario_id"]

        if scenario_id in seen:

            raise ValueError(
                f"Duplicate scenario {scenario_id}"
            )

        seen.add(scenario_id)

        request = AssessmentRequest.model_validate(
            case["assessment"]
        )

        result = RiskEngine().assess(request)

        actual = [

            finding.model_dump(mode="json")

            for finding in result.findings
        ]

        expected = {

            key(finding): finding

            for finding
            in case["expected_findings"]
        }

        computed = {

            key(finding): finding

            for finding in actual
        }

        if (

            len(expected)
            != len(case["expected_findings"])

            or len(computed)
            != len(actual)
        ):

            raise ValueError(

                "Duplicate expected or computed "
                f"finding in {scenario_id}"
            )

        matched = (
            expected.keys()
            & computed.keys()
        )

        false_positives = (
            computed.keys()
            - expected.keys()
        )

        false_negatives = (
            expected.keys()
            - computed.keys()
        )

        agreed = sum(

            expected[item]["severity"]
            == computed[item]["severity"]

            for item in matched
        )

        total_tp += len(matched)

        total_fp += len(false_positives)

        total_fn += len(false_negatives)

        total_agreement += agreed

        total_findings += len(actual)

        any_evidence += sum(

            bool(finding["evidence"])

            for finding in actual
        )

        eligible = [

            finding

            for finding in actual

            if finding["expected_evidence"]
        ]

        expected_evidence_findings += len(
            eligible
        )

        fully_evidenced += sum(

            finding["evidence_status"]
            == "upstream_verified_quotes"

            for finding in eligible
        )

        records.append({

            "scenario_id": scenario_id,

            "review_status":
                case["review_status"],

            "pass": (

                not false_positives

                and not false_negatives

                and agreed == len(matched)
            ),

            "expected": len(expected),

            "actual": len(computed),

            "matched": len(matched),

            "unexpected": [

                str(item)

                for item
                in sorted(false_positives)
            ],

            "missing": [

                str(item)

                for item
                in sorted(false_negatives)
            ],

            "severity_mismatches": [

                str(item)

                for item in sorted(matched)

                if (

                    expected[item]["severity"]

                    != computed[item]["severity"]
                )
            ],

            "result": result.model_dump(
                mode="json"
            ),
        })

    passed = sum(

        record["pass"]

        for record in records
    )

    report = {

        "scenarios": len(records),

        "passed": passed,

        "failed": len(records) - passed,

        "scenario_exact_pass_rate": rate(

            passed,

            len(records),
        ),

        "true_positives": total_tp,

        "false_positives": total_fp,

        "false_negatives": total_fn,

        "rule_precision": rate(

            total_tp,

            total_tp + total_fp,
        ),

        "rule_recall": rate(

            total_tp,

            total_tp + total_fn,
        ),

        "severity_agreement_on_matched": rate(

            total_agreement,

            total_tp,
        ),

        "findings_with_any_quote":
            any_evidence,

        "total_findings":
            total_findings,

        "quote_presence_coverage": rate(

            any_evidence,

            total_findings,
        ),

        "findings_with_expected_evidence":
            expected_evidence_findings,

        "findings_with_all_expected_upstream_verified_quotes":
            fully_evidenced,

        "upstream_verified_quote_coverage": rate(

            fully_evidenced,

            expected_evidence_findings,
        ),

        "dataset_note": (

            "Synthetic fixtures, author-defined "
            "expectations pending independent review. "
            "Not production validation."
        ),

        "results": records,
    }

    return report


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--dataset",

        type=Path,

        default=DATASET_PATH,
    )

    parser.add_argument(

        "--output",

        type=Path,

        default=OUTPUT_PATH,
    )

    args = parser.parse_args()

    dataset = json.loads(

        args.dataset.read_text(
            encoding="utf-8-sig"
        )
    )

    report = run(dataset)

    args.output.parent.mkdir(

        parents=True,

        exist_ok=True,
    )

    args.output.write_text(

        json.dumps(
            report,
            indent=2,
        ) + "\n",

        encoding="utf-8",
    )

    summary = {

        key: value

        for key, value in report.items()

        if key != "results"
    }

    print(
        json.dumps(
            summary,
            indent=2,
        )
    )

    return (
        1
        if report["failed"]
        else 0
    )


if __name__ == "__main__":

    raise SystemExit(main())