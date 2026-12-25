"""Automated tests for the Week 7 risk engine."""

import copy
import json
import unittest

from decimal import Decimal
from pathlib import Path

from pydantic import ValidationError

from app.services.risk_detection import (
    RiskEngine,
    AssessmentRequest,
    RiskConfig,
)

from app.services.risk_detection.adapters import (
    snapshot_from_extraction,
    comparison_from_week6,
    mapped_evidence,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week7"
    / "risk_scenarios.json"
)

CASES = json.loads(
    DATASET_PATH.read_text(
        encoding="utf-8"
    )
)


def fixture(number):

    return copy.deepcopy(
        CASES[number - 1]["assessment"]
    )


def run(payload):

    request = AssessmentRequest.model_validate(
        payload
    )

    return RiskEngine().assess(request)


def keys(result):

    return {

        (
            finding.rule_id,

            tuple(finding.document_ids),

            tuple(finding.fields),

            finding.severity,
        )

        for finding in result.findings
    }


class TestRiskEngine(unittest.TestCase):

    # -------------------------------------------
    # 1. Evaluate all ten synthetic scenarios
    # -------------------------------------------

    def test_all_reviewable_synthetic_scenarios(self):

        for case in CASES:

            with self.subTest(
                case=case["scenario_id"]
            ):

                actual = keys(
                    run(case["assessment"])
                )

                expected = {

                    (
                        finding["rule_id"],

                        tuple(sorted(
                            finding["document_ids"]
                        )),

                        tuple(sorted(
                            finding["fields"]
                        )),

                        finding["severity"],
                    )

                    for finding
                    in case["expected_findings"]
                }

                self.assertEqual(
                    actual,
                    expected,
                )

    # -------------------------------------------
    # 2. Financial discrepancy calculations
    # -------------------------------------------

    def test_deltas(self):

        findings = run(
            fixture(1)
        ).findings

        delta = {

            finding.fields[0]: finding.values

            for finding in findings
        }

        self.assertEqual(

            delta["total_amount"]["signed_delta"],

            "20000",
        )

        self.assertEqual(

            Decimal(
                delta["unit_price"]["absolute_pct"]
            ),

            Decimal("20"),
        )

        self.assertTrue(

            all(
                finding.review_required
                for finding in findings
            )
        )

    # -------------------------------------------
    # 3. Zero reference amount
    # -------------------------------------------

    def test_zero_reference(self):

        payload = fixture(1)

        payload["documents"][1]["fields"][
            "unit_price"
        ] = "0"

        finding = next(

            item

            for item in run(payload).findings

            if item.fields == ["unit_price"]
        )

        self.assertIsNone(
            finding.values["absolute_pct"]
        )

    # -------------------------------------------
    # 4. Exact severity threshold
    # -------------------------------------------

    def test_exact_threshold(self):

        payload = fixture(2)

        payload["documents"][0]["fields"][
            "unit_price"
        ] = "1100"

        finding = next(

            item

            for item in run(payload).findings

            if item.fields == ["unit_price"]
        )

        self.assertEqual(
            finding.severity,
            "high",
        )

    # -------------------------------------------
    # 5. Invalid numeric values
    # -------------------------------------------

    def test_invalid_numbers(self):

        payload = fixture(2)

        payload["documents"][0]["fields"][
            "unit_price"
        ] = "NaN"

        self.assertIn(

            "R010",

            [
                finding.rule_id
                for finding in run(payload).findings
            ],
        )

    # -------------------------------------------
    # 6. Non-finite amount
    # -------------------------------------------

    def test_non_finite_amount(self):

        payload = fixture(2)

        payload["documents"][0]["fields"][
            "total_amount"
        ] = "Infinity"

        self.assertIn(

            "R002",

            [
                finding.rule_id
                for finding in run(payload).findings
            ],
        )

    # -------------------------------------------
    # 7. Invalid deadline
    # -------------------------------------------

    def test_invalid_deadline(self):

        payload = fixture(5)

        payload["documents"][0]["fields"][
            "renewal_date"
        ] = "2026-02-31"

        self.assertIn(

            "R005",

            [
                finding.rule_id
                for finding in run(payload).findings
            ],
        )

    # -------------------------------------------
    # 8. Versions must not be duplicate invoices
    # -------------------------------------------

    def test_version_not_duplicate(self):

        payload = fixture(4)

        payload["documents"][1][
            "logical_document_id"
        ] = payload["documents"][0][
            "logical_document_id"
        ]

        self.assertNotIn(

            "R007",

            [
                finding.rule_id
                for finding in run(payload).findings
            ],
        )

    # -------------------------------------------
    # 9. Unknown compliance applicability
    # -------------------------------------------

    def test_unconfirmed_limit_not_violation(self):

        payload = fixture(7)

        payload["links"][0][
            "applicability"
        ] = "unknown"

        payload["links"][0]["basis"] = None

        self.assertEqual(

            [
                finding.rule_id
                for finding in run(payload).findings
            ],

            ["R008"],
        )

    # -------------------------------------------
    # 10. Non-applicable compliance limit
    # -------------------------------------------

    def test_not_applicable_limit(self):

        payload = fixture(7)

        payload["links"][0][
            "applicability"
        ] = "not_applicable"

        self.assertEqual(
            run(payload).findings,
            [],
        )

    # -------------------------------------------
    # 11. Invalid compliance limit
    # -------------------------------------------

    def test_invalid_limit(self):

        payload = fixture(7)

        payload["documents"][1]["fields"][
            "maximum_unit_price"
        ] = "0"

        self.assertEqual(

            run(payload).findings[0].rule_id,

            "R012",
        )

    # -------------------------------------------
    # 12. Currency validation
    # -------------------------------------------

    def test_missing_currency(self):

        self.assertEqual(

            [
                finding.rule_id

                for finding
                in run(fixture(10)).findings
            ],

            ["R009"],
        )

    # -------------------------------------------
    # 13. Uncertainty must not imply absence
    # -------------------------------------------

    def test_uncertain_not_absence(self):

        payload = fixture(3)

        payload["documents"][0]["field_status"][
            "vendor_name"
        ] = "uncertain"

        finding = run(
            payload
        ).findings[0]

        self.assertEqual(

            finding.values["field_state"],

            "uncertain",
        )

        self.assertEqual(
            finding.confidence,
            "low",
        )

    # -------------------------------------------
    # 14. Unavailable evidence
    # -------------------------------------------

    def test_evidence_unavailable(self):

        payload = fixture(1)

        for document in payload["documents"]:
            document["evidence"] = []

        self.assertTrue(

            all(

                finding.evidence_status == "unavailable"

                and finding.confidence == "low"

                for finding in run(payload).findings
            )
        )

    # -------------------------------------------
    # 15. Partial evidence
    # -------------------------------------------

    def test_partial_evidence(self):

        payload = fixture(1)

        payload["documents"][0]["evidence"] = []

        self.assertTrue(

            all(

                finding.evidence_status
                == "partial_or_unverified"

                for finding in run(payload).findings
            )
        )

    # -------------------------------------------
    # 16. Avoid repeated comparison findings
    # -------------------------------------------

    def test_duplicate_change_not_duplicate_risk(self):

        payload = fixture(1)

        payload["comparisons"] = [

            {
                "baseline_id": "PO-1001",
                "target_id": "INV-1001",
                "field": "unit_price",
                "change_type": "contradiction",
            },
        ]

        self.assertEqual(

            len(run(payload).findings),

            2,
        )

    # -------------------------------------------
    # 17. Stable finding IDs
    # -------------------------------------------

    def test_stable_ids(self):

        payload = fixture(1)

        first = run(payload)

        payload["documents"].reverse()

        second = run(payload)

        self.assertEqual(

            [
                finding.finding_id
                for finding in first.findings
            ],

            [
                finding.finding_id
                for finding in second.findings
            ],
        )

    # -------------------------------------------
    # 18. Invalid document relationship
    # -------------------------------------------

    def test_invalid_link_type(self):

        payload = fixture(1)

        payload["links"][0][
            "relationship"
        ] = "price_limit"

        with self.assertRaises(ValidationError):

            run(payload)

    # -------------------------------------------
    # 19. Unknown document reference
    # -------------------------------------------

    def test_unknown_link_id(self):

        payload = fixture(1)

        payload["links"][0][
            "reference_id"
        ] = "NOT_FOUND"

        with self.assertRaises(ValidationError):

            run(payload)

    # -------------------------------------------
    # 20. Duplicate document identifier
    # -------------------------------------------

    def test_duplicate_document_id(self):

        payload = fixture(1)

        payload["documents"] += [
            payload["documents"][0]
        ]

        with self.assertRaises(ValidationError):

            run(payload)

    # -------------------------------------------
    # 21. Invalid configuration
    # -------------------------------------------

    def test_config_validation(self):

        with self.assertRaises(ValueError):

            RiskConfig(
                high_delta_pct=Decimal("1")
            )

    # -------------------------------------------
    # 22. Week 5 adapter conversion
    # -------------------------------------------

    def test_adapter(self):

        document = snapshot_from_extraction(

            {
                "document_type": "invoice",

                "fields": {
                    "price": "100"
                },

                "field_status": {
                    "price": "extracted"
                },
            },

            document_id="INV",

            aliases={
                "unit_price": "price"
            },
        )

        self.assertEqual(

            document.fields["unit_price"],

            "100",
        )

        self.assertEqual(

            document.field_status["unit_price"],

            "extracted",
        )

    # -------------------------------------------
    # 23. Unknown adapter field status
    # -------------------------------------------

    def test_adapter_unknown_status(self):

        document = snapshot_from_extraction(

            {
                "document_type": "invoice",

                "fields": {
                    "price": "100"
                },

                "field_status": {},
            },

            document_id="INV",

            aliases={
                "unit_price": "price"
            },
        )

        self.assertEqual(

            document.field_status["unit_price"],

            "uncertain",
        )

    # -------------------------------------------
    # 24. Week 6 comparison adapter
    # -------------------------------------------

    def test_comparison_adapter(self):

        comparison = comparison_from_week6(

            {
                "field_name": "total_amount",
                "category": "contradiction",
            },

            baseline_id="A",

            target_id="B",

            field_paths={
                "field": ["field_name"],
                "change_type": ["category"],
            },
        )

        self.assertEqual(

            comparison.field,

            "total_amount",
        )

    # -------------------------------------------
    # 25. Evidence mapping
    # -------------------------------------------

    def test_evidence_adapter(self):

        evidence = mapped_evidence(

            {
                "passage": {
                    "text": "price: 100"
                }
            },

            document_id="A",

            field="unit_price",

            field_paths={
                "quotation": ["passage", "text"]
            },
        )

        self.assertIsNone(
            evidence.upstream_verified
        )

        self.assertIsNone(
            evidence.chunk_id
        )

    # -------------------------------------------
    # 26. Validate evidence offsets
    # -------------------------------------------

    def test_offset_validation(self):

        with self.assertRaises(ValidationError):

            mapped_evidence(

                {
                    "quote": "abc",
                    "start": 1,
                    "end": 4,
                },

                document_id="A",

                field="price",

                field_paths={
                    "quotation": ["quote"],
                    "start_index": ["start"],
                    "end_index": ["end"],
                },
            )


if __name__ == "__main__":

    unittest.main()