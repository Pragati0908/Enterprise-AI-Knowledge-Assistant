from pathlib import Path

import sys


# ==========================================================
# Frontend Import Path
# ==========================================================

FRONTEND_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)

if str(FRONTEND_ROOT) not in sys.path:

    sys.path.insert(
        0,
        str(FRONTEND_ROOT),
    )


from components.comparison import (
    get_eligible_targets,
    build_change_table,
    create_csv_export,
    format_delta,
    format_percentage,
)


# ==========================================================
# Sample Catalog
# ==========================================================

DOCUMENTS = [

    {
        "document_id": "PO-1001-V1",
        "logical_document_id": "PO-1001",
        "version": 1,
    },

    {
        "document_id": "PO-1001-V2",
        "logical_document_id": "PO-1001",
        "version": 2,
    },

    {
        "document_id": "PO-1001-V3",
        "logical_document_id": "PO-1001",
        "version": 3,
    },

    {
        "document_id": "INV-1001",
        "logical_document_id": "INV-1001",
        "version": 1,
    },
]


# ==========================================================
# Test 1 - Eligible Newer Versions
# ==========================================================

def test_version_target_filter():

    targets = get_eligible_targets(
        documents=DOCUMENTS,
        baseline=DOCUMENTS[0],
        mode="version",
    )

    target_ids = [
        document["document_id"]
        for document in targets
    ]

    assert target_ids == [
        "PO-1001-V2",
        "PO-1001-V3",
    ]


# ==========================================================
# Test 2 - Older Versions Excluded
# ==========================================================

def test_older_versions_excluded():

    targets = get_eligible_targets(
        documents=DOCUMENTS,
        baseline=DOCUMENTS[1],
        mode="version",
    )

    assert len(targets) == 1

    assert targets[0][
        "document_id"
    ] == "PO-1001-V3"


# ==========================================================
# Test 3 - Latest Version Has No Newer Target
# ==========================================================

def test_latest_version_has_no_target():

    targets = get_eligible_targets(
        documents=DOCUMENTS,
        baseline=DOCUMENTS[2],
        mode="version",
    )

    assert targets == []


# ==========================================================
# Test 4 - Cross-Document Selection
# ==========================================================

def test_cross_document_target_filter():

    targets = get_eligible_targets(
        documents=DOCUMENTS,
        baseline=DOCUMENTS[0],
        mode="cross_document",
    )

    target_ids = [
        document["document_id"]
        for document in targets
    ]

    assert "PO-1001-V1" not in target_ids

    assert "INV-1001" in target_ids

    assert len(target_ids) == 3


# ==========================================================
# Test 5 - Delta Formatting
# ==========================================================

def test_delta_formatting():

    assert format_delta(
        "20000"
    ) == "+20,000.00"

    assert format_delta(
        "-200"
    ) == "-200.00"

    assert format_delta(
        None
    ) == "—"


# ==========================================================
# Test 6 - Percentage Formatting
# ==========================================================

def test_percentage_formatting():

    assert format_percentage(
        "20"
    ) == "+20.00%"

    assert format_percentage(
        None
    ) == "—"


# ==========================================================
# Test 7 - Field-Level Change Table
# ==========================================================

def test_change_table():

    changes = [
        {
            "field_name": "unit_price",
            "old_value": "1000",
            "new_value": "1200",
            "category": "contradiction",
            "delta": "200",
            "percentage_change": "20",
            "review_required": True,
        }
    ]

    rows = build_change_table(
        changes
    )

    assert len(rows) == 1

    assert rows[0][
        "Field"
    ] == "Unit Price"

    assert rows[0][
        "Category"
    ] == "Contradiction"

    assert rows[0][
        "Delta"
    ] == "+200.00"

    assert rows[0][
        "Review Required"
    ] == "Yes"


# ==========================================================
# Test 8 - CSV Export
# ==========================================================

def test_csv_export():

    result = {
        "comparisons": [
            {
                "baseline": {
                    "document_id": "PO-1001",
                },
                "target": {
                    "document_id": "INV-1001",
                },
                "changes": [
                    {
                        "field_name": "unit_price",
                        "category": "contradiction",
                        "old_value": "1000",
                        "new_value": "1200",
                        "delta": "200",
                        "percentage_change": "20",
                        "review_required": True,
                    }
                ],
            }
        ]
    }

    csv_output = create_csv_export(
        result
    )

    assert "baseline_document" in csv_output

    assert "PO-1001" in csv_output

    assert "INV-1001" in csv_output

    assert "unit_price" in csv_output

    assert "contradiction" in csv_output


# ==========================================================
# Test 9 - CSV Formula Injection Protection
# ==========================================================

def test_csv_formula_protection():

    result = {
        "comparisons": [
            {
                "baseline": {
                    "document_id": "PO-1001",
                },
                "target": {
                    "document_id": "INV-1001",
                },
                "changes": [
                    {
                        "field_name": "supplier_name",
                        "old_value": "Supplier A",
                        "new_value": "=1+1",
                        "category": "contradiction",
                    }
                ],
            }
        ]
    }

    csv_output = create_csv_export(
        result
    )

    assert "'=1+1" in csv_output