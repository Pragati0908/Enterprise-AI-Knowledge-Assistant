from __future__ import annotations

import sys
import json

from decimal import Decimal
from pathlib import Path


# ==========================================================
# 1. PROJECT PATHS
# ==========================================================

BACKEND_ROOT = Path(
    __file__
).resolve().parents[1]

PROJECT_ROOT = BACKEND_ROOT.parent

if str(BACKEND_ROOT) not in sys.path:

    sys.path.insert(
        0,
        str(BACKEND_ROOT),
    )


# ==========================================================
# 2. APPLICATION IMPORTS
# ==========================================================

from app.services.document_comparison.schemas import (
    ComparisonRequest,
)

from app.services.document_comparison.document_catalog import (
    DocumentCatalog,
)

from app.services.document_comparison.comparison_service import (
    ComparisonService,
)

from app.services.document_processing_service import (
    extract_and_clean_text,
)


# ==========================================================
# 3. EVALUATION CONFIGURATION
# ==========================================================

DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week6"
    / "expected_comparisons.json"
)

OUTPUT_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week6"
)


# ==========================================================
# 4. JSON OUTPUT HELPER
# ==========================================================

def save_json(path, payload):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
            default=str,
        ),
        encoding="utf-8",
    )


# ==========================================================
# 5. SOURCE TEXT LOADING
# ==========================================================

def load_source_texts(documents_with_paths):

    source_texts = {}

    registered_paths = {}

    for document, source_path in documents_with_paths:

        source_path = Path(source_path).resolve()

        source_name = (
            document.identity.source_document
        )

        if not source_path.is_file():

            raise FileNotFoundError(
                f"Source document not found: "
                f"{source_path}"
            )

        if source_name in registered_paths:

            if registered_paths[source_name] != source_path:

                raise ValueError(
                    f"Conflicting source paths for "
                    f"{source_name}"
                )

            continue

        document_text = extract_and_clean_text(
            file_path=source_path,
        )

        if not document_text or not document_text.strip():

            raise ValueError(
                f"No readable source text found in "
                f"{source_name}"
            )

        source_texts[source_name] = document_text

        registered_paths[source_name] = source_path

    return source_texts


# ==========================================================
# 6. EVIDENCE METRICS
# ==========================================================

def calculate_evidence_metrics(result):

    total_evidence = 0

    verified_evidence = 0

    unverified_evidence = 0

    significant_changes = 0

    significant_changes_with_evidence = 0

    significant_categories = {
        "added",
        "removed",
        "modified",
        "contradiction",
    }

    for comparison in result.comparisons:

        for change in comparison.changes:

            old_evidence = change.old_evidence or []

            new_evidence = change.new_evidence or []

            evidence_records = [
                *old_evidence,
                *new_evidence,
            ]

            for evidence in evidence_records:

                total_evidence += 1

                if evidence.verified:

                    verified_evidence += 1

                else:

                    unverified_evidence += 1

            category = change.category.value

            if category in significant_categories:

                significant_changes += 1

                old_verified = any(
                    evidence.verified
                    for evidence in old_evidence
                )

                new_verified = any(
                    evidence.verified
                    for evidence in new_evidence
                )

                if category == "added":

                    evidence_available = new_verified

                elif category == "removed":

                    evidence_available = old_verified

                else:

                    evidence_available = (
                        old_verified
                        and new_verified
                    )

                if evidence_available:

                    significant_changes_with_evidence += 1

    return {
        "total_evidence_records": total_evidence,

        "verified_evidence_records": verified_evidence,

        "unverified_evidence_records": unverified_evidence,

        "evidence_verification_rate": (
            verified_evidence / total_evidence
            if total_evidence
            else None
        ),

        "significant_changes": significant_changes,

        "significant_changes_with_verified_quotes": (
            significant_changes_with_evidence
        ),

        "verified_quote_coverage_rate": (
            significant_changes_with_evidence
            / significant_changes
            if significant_changes
            else None
        ),
    }


# ==========================================================
# 7. FIELD-LEVEL EVALUATION
# ==========================================================

def evaluate_expected_changes(
    comparison,
    expected_changes,
):

    if not isinstance(expected_changes, dict):

        raise ValueError(
            "Expected changes must be a dictionary."
        )

    if not expected_changes:

        raise ValueError(
            "Expected changes cannot be empty."
        )

    actual = {
        change.field_name: change
        for change in comparison.changes
    }

    checks = []

    for field_name, expected in (
        expected_changes.items()
    ):

        change = actual.get(field_name)

        # --------------------------------------------------
        # Category validation
        # --------------------------------------------------

        category_passed = (
            change is not None
            and change.category.value
            == expected["category"]
        )

        # --------------------------------------------------
        # Numerical delta validation
        # --------------------------------------------------

        delta_required = "delta" in expected

        delta_passed = None

        if delta_required:

            delta_passed = (
                change is not None
                and change.delta is not None
                and change.delta
                == Decimal(str(expected["delta"]))
            )

        # --------------------------------------------------
        # Percentage validation, if configured
        # --------------------------------------------------

        percentage_required = (
            "percentage_change" in expected
        )

        percentage_passed = None

        if percentage_required:

            percentage_passed = (
                change is not None
                and change.percentage_change is not None
                and change.percentage_change
                == Decimal(
                    str(expected["percentage_change"])
                )
            )

        # --------------------------------------------------
        # Combined field result
        # --------------------------------------------------

        passed = (
            category_passed
            and (
                not delta_required
                or delta_passed
            )
            and (
                not percentage_required
                or percentage_passed
            )
        )

        checks.append({
            "field": field_name,

            "target_document": (
                comparison.target.document_id
            ),

            "expected": expected,

            "actual": (
                change.model_dump(mode="json")
                if change is not None
                else None
            ),

            "category_passed": category_passed,

            "delta_required": delta_required,

            "delta_passed": delta_passed,

            "percentage_required": percentage_required,

            "percentage_passed": percentage_passed,

            "passed": bool(passed),
        })

    return checks


# ==========================================================
# 8. EXECUTE AN EVALUATION CASE
# ==========================================================

def evaluate_case(case):

    baseline, baseline_path = (
        DocumentCatalog.load_document(
            case["baseline"]
        )
    )

    # ------------------------------------------------------
    # Support original single-target dataset format
    # and optional multiple-target format
    # ------------------------------------------------------

    target_ids = case.get("targets")

    if target_ids is None:

        target_ids = [
            case["target"]
        ]

    if not isinstance(target_ids, list):

        raise ValueError(
            "Targets must be a list."
        )

    if not target_ids:

        raise ValueError(
            "At least one target is required."
        )

    targets = []

    documents_with_paths = [
        (
            baseline,
            baseline_path,
        )
    ]

    for target_id in target_ids:

        target, target_path = (
            DocumentCatalog.load_document(
                target_id
            )
        )

        targets.append(target)

        documents_with_paths.append(
            (
                target,
                target_path,
            )
        )

    # ------------------------------------------------------
    # Construct comparison request
    # ------------------------------------------------------

    request = ComparisonRequest(
        mode=case["mode"],
        baseline=baseline,
        targets=targets,
    )

    # ------------------------------------------------------
    # Load actual source text for evidence verification
    # ------------------------------------------------------

    source_texts = load_source_texts(
        documents_with_paths
    )

    # ------------------------------------------------------
    # Execute comparison service
    # ------------------------------------------------------

    result = ComparisonService.compare(
        request=request,
        source_texts=source_texts,
    )

    if not result.comparisons:

        raise ValueError(
            "Comparison service returned no document pairs."
        )

    # ------------------------------------------------------
    # Validate pair count and ordering
    # ------------------------------------------------------

    actual_target_ids = [
        comparison.target.document_id
        for comparison in result.comparisons
    ]

    pair_order_passed = (
        actual_target_ids == target_ids
    )

    # ------------------------------------------------------
    # Evaluate expected field changes
    # ------------------------------------------------------

    checks = []

    for comparison in result.comparisons:

        target_id = (
            comparison.target.document_id
        )

        if len(target_ids) == 1:

            expected_changes = case[
                "expected_changes"
            ]

        else:

            expected_by_target = case[
                "expected_changes_by_target"
            ]

            expected_changes = expected_by_target[
                target_id
            ]

        pair_checks = evaluate_expected_changes(
            comparison=comparison,
            expected_changes=expected_changes,
        )

        checks.extend(pair_checks)

    # ------------------------------------------------------
    # Calculate evidence metrics
    # ------------------------------------------------------

    evidence_metrics = calculate_evidence_metrics(
        result
    )

    # ------------------------------------------------------
    # Construct case result
    # ------------------------------------------------------

    case_result = {
        "case_id": case["case_id"],

        "mode": case["mode"],

        "baseline": case["baseline"],

        "targets": target_ids,

        "pair_order_passed": pair_order_passed,

        "passed": (
            bool(checks)
            and pair_order_passed
            and all(
                check["passed"]
                for check in checks
            )
        ),

        "checks": checks,

        "evidence_metrics": evidence_metrics,

        "comparison": result.model_dump(
            mode="json"
        ),
    }

    save_json(
        OUTPUT_DIR / f"{case['case_id']}.json",
        case_result,
    )

    return case_result


# ==========================================================
# 9. PRINT FAILED FIELD DETAILS
# ==========================================================

def print_failed_checks(result):

    if result.get("error"):

        print(
            f"  Execution error: "
            f"{result['error']}"
        )

        return

    if not result.get("pair_order_passed", True):

        print(
            "  FAIL: Document pair count or order "
            "does not match expected targets."
        )

    for check in result.get("checks", []):

        if check["passed"]:

            continue

        expected = check["expected"]

        actual = check.get("actual") or {}

        print(
            f"\n  FAILED FIELD: "
            f"{check['field']}"
        )

        print(
            f"  Target: "
            f"{check.get('target_document')}"
        )

        print(
            f"  Expected category: "
            f"{expected.get('category')}"
        )

        print(
            f"  Actual category: "
            f"{actual.get('category', 'FIELD NOT FOUND')}"
        )

        print(
            f"  Baseline value: "
            f"{actual.get('old_value')}"
        )

        print(
            f"  Target value: "
            f"{actual.get('new_value')}"
        )

        print(
            f"  Baseline state: "
            f"{actual.get('old_state')}"
        )

        print(
            f"  Target state: "
            f"{actual.get('new_state')}"
        )

        if check.get("delta_required"):

            print(
                f"  Expected delta: "
                f"{expected.get('delta')}"
            )

            print(
                f"  Actual delta: "
                f"{actual.get('delta')}"
            )

        if check.get("percentage_required"):

            print(
                f"  Expected percentage: "
                f"{expected.get('percentage_change')}"
            )

            print(
                f"  Actual percentage: "
                f"{actual.get('percentage_change')}"
            )

        print(
            f"  Review required: "
            f"{actual.get('review_required')}"
        )

        print(
            f"  Review reasons: "
            f"{actual.get('review_reasons', [])}"
        )

        print(
            f"  Explanation: "
            f"{actual.get('explanation', '')}"
        )


# ==========================================================
# 10. AGGREGATE EVALUATION METRICS
# ==========================================================

def calculate_aggregate_metrics(results):

    all_checks = [
        check
        for result in results
        for check in result.get("checks", [])
    ]

    category_checks = len(all_checks)

    category_passed = sum(
        bool(check.get("category_passed"))
        for check in all_checks
    )

    delta_checks = [
        check
        for check in all_checks
        if check.get("delta_required")
    ]

    delta_passed = sum(
        bool(check.get("delta_passed"))
        for check in delta_checks
    )

    percentage_checks = [
        check
        for check in all_checks
        if check.get("percentage_required")
    ]

    percentage_passed = sum(
        bool(check.get("percentage_passed"))
        for check in percentage_checks
    )

    evidence_results = [
        result.get("evidence_metrics", {})
        for result in results
    ]

    total_evidence = sum(
        metrics.get("total_evidence_records", 0)
        for metrics in evidence_results
    )

    verified_evidence = sum(
        metrics.get("verified_evidence_records", 0)
        for metrics in evidence_results
    )

    significant_changes = sum(
        metrics.get("significant_changes", 0)
        for metrics in evidence_results
    )

    covered_changes = sum(
        metrics.get(
            "significant_changes_with_verified_quotes",
            0,
        )
        for metrics in evidence_results
    )

    return {
        "total_field_checks": category_checks,

        "correct_category_checks": category_passed,

        "category_accuracy": (
            category_passed / category_checks
            if category_checks
            else None
        ),

        "total_delta_checks": len(delta_checks),

        "correct_delta_checks": delta_passed,

        "delta_accuracy": (
            delta_passed / len(delta_checks)
            if delta_checks
            else None
        ),

        "total_percentage_checks": len(
            percentage_checks
        ),

        "correct_percentage_checks": percentage_passed,

        "percentage_accuracy": (
            percentage_passed / len(percentage_checks)
            if percentage_checks
            else None
        ),

        "total_evidence_records": total_evidence,

        "verified_evidence_records": verified_evidence,

        "unverified_evidence_records": (
            total_evidence - verified_evidence
        ),

        "evidence_verification_rate": (
            verified_evidence / total_evidence
            if total_evidence
            else None
        ),

        "significant_changes": significant_changes,

        "significant_changes_with_verified_quotes": (
            covered_changes
        ),

        "verified_quote_coverage_rate": (
            covered_changes / significant_changes
            if significant_changes
            else None
        ),

        "execution_error_cases": sum(
            bool(result.get("error"))
            for result in results
        ),
    }


# ==========================================================
# 11. FORMAT METRICS
# ==========================================================

def format_rate(value):

    if value is None:

        return "N/A"

    return f"{value * 100:.2f}%"


# ==========================================================
# 12. MAIN EVALUATION RUNNER
# ==========================================================

def main():

    print("=" * 65)

    print(
        "WEEK 6 - DOCUMENT COMPARISON EVALUATION"
    )

    print("=" * 65)

    if not DATASET_PATH.is_file():

        raise FileNotFoundError(
            f"Evaluation dataset not found: "
            f"{DATASET_PATH}"
        )

    cases = json.loads(
        DATASET_PATH.read_text(
            encoding="utf-8"
        )
    )

    if not isinstance(cases, list):

        raise ValueError(
            "Evaluation dataset must contain a list."
        )

    if not cases:

        raise ValueError(
            "Evaluation dataset is empty."
        )

    case_ids = [
        case["case_id"]
        for case in cases
    ]

    if len(case_ids) != len(set(case_ids)):

        raise ValueError(
            "Duplicate evaluation case IDs detected."
        )

    results = []

    # ------------------------------------------------------
    # Execute evaluation cases
    # ------------------------------------------------------

    for case in cases:

        try:

            result = evaluate_case(case)

        except Exception as exc:

            result = {
                "case_id": case["case_id"],

                "passed": False,

                "error": str(exc),
            }

            save_json(
                OUTPUT_DIR / f"{case['case_id']}.json",
                result,
            )

        results.append(result)

        status = (
            "PASS"
            if result["passed"]
            else "FAIL"
        )

        print(
            f"\n{case['case_id']}: {status}"
        )

        if not result["passed"]:

            print_failed_checks(result)

        evidence = result.get(
            "evidence_metrics",
            {},
        )

        if evidence:

            print(
                "  Evidence verified: "
                f"{evidence['verified_evidence_records']}"
                "/"
                f"{evidence['total_evidence_records']}"
            )

    # ------------------------------------------------------
    # Calculate scenario results
    # ------------------------------------------------------

    passed = sum(
        bool(result["passed"])
        for result in results
    )

    failed = len(results) - passed

    metrics = calculate_aggregate_metrics(
        results
    )

    summary = {
        "total_cases": len(results),

        "passed_cases": passed,

        "failed_cases": failed,

        "pass_rate": passed / len(results),

        "metrics": metrics,

        "results": results,
    }

    # ------------------------------------------------------
    # Save final evaluation summary
    # ------------------------------------------------------

    summary_path = (
        OUTPUT_DIR
        / "week6_evaluation_summary.json"
    )

    save_json(
        summary_path,
        summary,
    )

    # ------------------------------------------------------
    # Print evaluation summary
    # ------------------------------------------------------

    print("\n" + "=" * 65)

    print("WEEK 6 EVALUATION SUMMARY")

    print("=" * 65)

    print(
        f"Total cases: {len(results)}"
    )

    print(
        f"Passed: {passed}/{len(results)}"
    )

    print(
        f"Failed: {failed}"
    )

    print(
        "Scenario pass rate: "
        f"{format_rate(summary['pass_rate'])}"
    )

    print(
        "Category accuracy: "
        f"{format_rate(metrics['category_accuracy'])}"
    )

    print(
        "Numerical delta accuracy: "
        f"{format_rate(metrics['delta_accuracy'])}"
    )

    print(
        "Percentage accuracy: "
        f"{format_rate(metrics['percentage_accuracy'])}"
    )

    print(
        "Evidence verification rate: "
        f"{format_rate(metrics['evidence_verification_rate'])}"
    )

    print(
        "Verified quote coverage: "
        f"{format_rate(metrics['verified_quote_coverage_rate'])}"
    )

    print(
        "Verified evidence records: "
        f"{metrics['verified_evidence_records']}"
        "/"
        f"{metrics['total_evidence_records']}"
    )

    print(
        "Execution error cases: "
        f"{metrics['execution_error_cases']}"
    )

    print(
        f"\nSummary saved to: {summary_path}"
    )

    if failed:

        sys.exit(1)


# ==========================================================
# 13. SCRIPT ENTRY POINT
# ==========================================================

if __name__ == "__main__":

    main()