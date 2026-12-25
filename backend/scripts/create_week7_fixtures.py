"""Create Week 7 synthetic risk evaluation scenarios."""

from __future__ import annotations

import argparse
import json

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DESTINATION = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week7"
)


def doc(
    document_id,
    kind,
    fields,
    logical=None,
    missing=(),
    quotes=(),
):

    return {

        "document_id": document_id,

        "logical_document_id":
            logical or document_id,

        "document_type": kind,

        "source_document":
            f"{document_id}.docx",

        "fields": fields,

        "field_status": {

            key: (
                "missing"
                if key in missing
                else "extracted"
            )

            for key in fields
        },

        # Synthetic evidence for controlled testing only.
        "evidence": [

            {
                "document_id": document_id,

                "field": field,

                "quotation":
                    f"{field}: {fields[field]}",

                "source_document":
                    f"{document_id}.docx",

                "upstream_verified": True,
            }

            for field in quotes
        ],
    }


def invoice(
    document_id="INV-1001",
    **overrides,
):

    return doc(

        document_id,

        "invoice",

        {
            "invoice_number": "INV-1001",
            "invoice_date": "2026-12-01",
            "vendor_name": "XYZ Supplies",
            "total_amount": "120000",
            "unit_price": "1200",
            "quantity": "100",
            "currency": "INR",
            **overrides,
        },

        quotes=(
            "unit_price",
            "total_amount",
            "currency",
            "vendor_name",
            "invoice_number",
        ),
    )


def po(**overrides):

    return doc(

        "PO-1001",

        "purchase_order",

        {
            "po_number": "PO-1001",
            "po_date": "2026-12-01",
            "supplier_name": "XYZ Supplies",
            "total_amount": "100000",
            "unit_price": "1000",
            "quantity": "100",
            "currency": "INR",
            **overrides,
        },

        quotes=(
            "unit_price",
            "total_amount",
            "currency",
            "supplier_name",
        ),
    )


def policy():

    return doc(

        "CP-1001",

        "compliance",

        {
            "policy_number": "CP-1001",
            "policy_name": "Purchase limit",
            "maximum_unit_price": "1000",
            "currency": "INR",
        },

        quotes=(
            "maximum_unit_price",
            "currency",
        ),
    )


def contract(
    document_id="CT-V1",
    logical="CT-1001",
    **overrides,
):

    return doc(

        document_id,

        "contract",

        {
            "contract_number": "CT-1001",
            "party_a": "Buyer",
            "party_b": "Supplier",
            "effective_date": "2026-01-01",
            **overrides,
        },

        logical,
    )


def link(
    subject_id,
    reference_id,
    relationship,
    applicability="confirmed",
):

    return {

        "subject_id": subject_id,

        "reference_id": reference_id,

        "relationship": relationship,

        "applicability": applicability,

        "basis": (
            "Synthetic fixture: "
            "applicability stipulated for test"

            if applicability == "confirmed"

            else None
        ),
    }


def expected(
    rule_id,
    document_ids,
    fields,
    severity,
):

    return {
        "rule_id": rule_id,
        "document_ids": sorted(document_ids),
        "fields": sorted(fields),
        "severity": severity,
    }


def sc(
    scenario_id,
    description,
    docs,
    expected_findings,
    links=(),
    comparisons=(),
):

    return {

        "scenario_id": scenario_id,

        "description": description,

        "review_status":
            "author_defined_pending_user_review",

        "assessment": {

            "as_of_date": "2026-12-21",

            "documents": docs,

            "links": list(links),

            "comparisons": list(comparisons),
        },

        "expected_findings": expected_findings,
    }


def scenarios():

    pair = [
        "INV-1001",
        "PO-1001",
    ]

    mismatch = link(
        "INV-1001",
        "PO-1001",
        "invoice_po",
    )

    match = invoice(
        unit_price="1000",
        total_amount="100000",
    )

    missing_vendor = invoice(vendor_name=None)

    missing_vendor["field_status"][
        "vendor_name"
    ] = "missing"

    missing_vendor["evidence"] = [

        e for e in missing_vendor["evidence"]

        if e["field"] != "vendor_name"
    ]

    duplicate = invoice("INV-COPY")

    future = contract(
        renewal_date="2027-01-01",
    )

    past = contract(
        "CT-V2",
        logical="CT-2001",
        renewal_date="2026-12-19",
    )

    unknown = link(
        "INV-1001",
        "CP-1001",
        "price_limit",
        "unknown",
    )

    confirmed = link(
        "INV-1001",
        "CP-1001",
        "price_limit",
    )

    missing_currency = invoice(
        currency=None,
        unit_price="1000",
        total_amount="100000",
    )

    missing_currency["field_status"][
        "currency"
    ] = "missing"

    missing_currency["evidence"] = [

        e for e in missing_currency["evidence"]

        if e["field"] != "currency"
    ]

    comparisons = [

        {
            "baseline_id": "PO-1001",
            "target_id": "INV-1001",
            "field": "supplier_name",
            "change_type": "contradiction",
            "old_value": "XYZ Supplies",
            "new_value": "Supplier XYZ Supplies",
            "review_required": True,
        },

        {
            "baseline_id": "PO-1001",
            "target_id": "INV-1001",
            "field": "po_reference",
            "change_type": "uncertain",
            "review_required": True,
        },
    ]

    versions = [

        contract(
            payment_terms="30 days",
        ),

        contract(
            "CT-V2",
            payment_terms="45 days",
        ),
    ]

    return [

        sc(
            "W7R001",
            "Invoice/PO financial discrepancies",

            [invoice(), po()],

            [
                expected(
                    "R011",
                    pair,
                    ["unit_price"],
                    "high",
                ),

                expected(
                    "R011",
                    pair,
                    ["total_amount"],
                    "high",
                ),
            ],

            [mismatch],
        ),

        sc(
            "W7R002",

            "Matched invoice and purchase order",

            [match, po()],

            [],

            [mismatch],
        ),

        sc(
            "W7R003",

            "Required vendor name missing",

            [missing_vendor],

            [
                expected(
                    "R001",
                    ["INV-1001"],
                    ["vendor_name"],
                    "medium",
                ),
            ],
        ),

        sc(
            "W7R004",

            "Potential duplicate invoices",

            [invoice(), duplicate],

            [
                expected(
                    "R007",
                    ["INV-1001", "INV-COPY"],
                    ["invoice_number", "vendor_name"],
                    "high",
                ),
            ],
        ),

        sc(
            "W7R005",

            "Upcoming and passed contract deadlines",

            [future, past],

            [
                expected(
                    "R006",
                    ["CT-V1"],
                    ["renewal_date"],
                    "medium",
                ),

                expected(
                    "R006",
                    ["CT-V2"],
                    ["renewal_date"],
                    "high",
                ),
            ],
        ),

        sc(
            "W7R006",

            "Price limit applicability unknown",

            [invoice(), policy()],

            [
                expected(
                    "R008",
                    ["INV-1001", "CP-1001"],
                    ["price_limit"],
                    "medium",
                ),
            ],

            [unknown],
        ),

        sc(
            "W7R007",

            "Applicable limit exceeded by 30 percent",

            [
                invoice(unit_price="1300"),
                policy(),
            ],

            [
                expected(
                    "R013",
                    ["INV-1001", "CP-1001"],
                    ["maximum_unit_price", "unit_price"],
                    "critical",
                ),
            ],

            [confirmed],
        ),

        sc(
            "W7R008",

            "Supplier contradiction and uncertainty",

            [match, po()],

            [
                expected(
                    "R014",
                    pair,
                    ["supplier_name"],
                    "medium",
                ),

                expected(
                    "R016",
                    pair,
                    ["po_reference"],
                    "medium",
                ),
            ],

            [mismatch],

            comparisons,
        ),

        sc(
            "W7R009",

            "Unusual amount and contract version change",

            [
                invoice(total_amount="1000000"),
                *versions,
            ],

            [
                expected(
                    "R004",
                    ["INV-1001"],
                    ["currency", "total_amount"],
                    "medium",
                ),

                expected(
                    "R015",
                    ["CT-V1", "CT-V2"],
                    ["payment_terms"],
                    "medium",
                ),
            ],

            [
                link(
                    "CT-V2",
                    "CT-V1",
                    "version",
                ),
            ],

            [
                {
                    "baseline_id": "CT-V1",
                    "target_id": "CT-V2",
                    "field": "payment_terms",
                    "change_type": "modified",
                    "old_value": "30 days",
                    "new_value": "45 days",
                },
            ],
        ),

        sc(
            "W7R010",

            "Unknown currency prevents comparison",

            [missing_currency, po()],

            [
                expected(
                    "R009",
                    pair,
                    ["currency"],
                    "medium",
                ),
            ],

            [mismatch],
        ),
    ]


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--force",
        action="store_true",
    )

    args = parser.parse_args()

    DESTINATION.mkdir(
        parents=True,
        exist_ok=True,
    )

    cases = scenarios()

    outputs = [

        (
            DESTINATION / "risk_scenarios.json",
            cases,
        ),

        (
            DESTINATION / "demo_assessment.json",
            cases[0]["assessment"],
        ),
    ]

    for file, data in outputs:

        if file.exists() and not args.force:
            raise SystemExit(
                f"Refusing to overwrite {file}"
            )

        file.write_text(

            json.dumps(data, indent=2) + "\n",

            encoding="utf-8",
        )

    print(
        f"Created {len(cases)} synthetic scenarios "
        "and demo bundle."
    )


if __name__ == "__main__":
    main()