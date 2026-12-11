
import pytest

from app.services.structured_extraction.reconciliation_service import (
    ReconciliationService,
)

from app.services.structured_extraction.comparison_rules import (
    INVOICE_PO_COMPARISON_RULES,
)


def create_sample_invoice():
    return {
        "source_document": "INV-1001.docx",
        "fields": {
            "invoice_number": "INV-1001",
            "purchase_order_number": "PO-1001",
            "quantity": "100",
            "unit_price": "1200",
            "total_amount": "120000",
        },
    }


def create_sample_purchase_order():
    return {
        "source_document": "PO-1001.docx",
        "fields": {
            "po_number": "PO-1001",
            "quantity": "100",
            "unit_price": "1000",
            "total_amount": "100000",
        },
    }


def test_invoice_po_unit_price_conflict():
    invoice = create_sample_invoice()

    purchase_order = create_sample_purchase_order()

    rules = [
        {
            "field_a": "unit_price",
            "field_b": "unit_price",
            "comparison_type": "numeric",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=rules,
    )

    assert result["reconciliation_status"] == "conflict_detected"

    assert len(result["conflicts"]) == 1

    conflict = result["conflicts"][0]

    assert conflict["value_a"] == "1200"
    assert conflict["value_b"] == "1000"
    assert conflict["difference"] == "200"
    assert conflict["comparison_status"] == "conflict"


def test_invoice_po_total_amount_conflict():
    invoice = create_sample_invoice()

    purchase_order = create_sample_purchase_order()

    rules = [
        {
            "field_a": "total_amount",
            "field_b": "total_amount",
            "comparison_type": "numeric",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=rules,
    )

    assert result["reconciliation_status"] == "conflict_detected"

    conflict = result["conflicts"][0]

    assert conflict["value_a"] == "120000"
    assert conflict["value_b"] == "100000"
    assert conflict["difference"] == "20000"


def test_invoice_po_quantity_matches():
    invoice = create_sample_invoice()

    purchase_order = create_sample_purchase_order()

    rules = [
        {
            "field_a": "quantity",
            "field_b": "quantity",
            "comparison_type": "numeric",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=rules,
    )

    assert result["reconciliation_status"] == "matched"

    assert result["comparisons"][0]["comparison_status"] == "match"

    assert result["comparisons"][0]["difference"] == "0"

    assert result["conflicts"] == []


def test_invoice_po_number_matches():
    invoice = create_sample_invoice()

    purchase_order = create_sample_purchase_order()

    rules = [
        {
            "field_a": "purchase_order_number",
            "field_b": "po_number",
            "comparison_type": "string",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=rules,
    )

    assert result["reconciliation_status"] == "matched"

    assert result["comparisons"][0]["comparison_status"] == "match"


def test_missing_value_is_not_comparable():
    invoice = {
        "source_document": "INV-1001.docx",
        "fields": {
            "unit_price": None,
        },
    }

    purchase_order = {
        "source_document": "PO-1001.docx",
        "fields": {
            "unit_price": "1000",
        },
    }

    rules = [
        {
            "field_a": "unit_price",
            "field_b": "unit_price",
            "comparison_type": "numeric",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=rules,
    )

    assert result["reconciliation_status"] == "not_comparable"

    assert result["comparisons"][0]["comparison_status"] == "not_comparable"

    assert result["conflicts"] == []


def test_invalid_numeric_value_is_reported():
    invoice = {
        "source_document": "INV-1001.docx",
        "fields": {
            "unit_price": "not-a-number",
        },
    }

    purchase_order = {
        "source_document": "PO-1001.docx",
        "fields": {
            "unit_price": "1000",
        },
    }

    rules = [
        {
            "field_a": "unit_price",
            "field_b": "unit_price",
            "comparison_type": "numeric",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=rules,
    )

    assert result["reconciliation_status"] == "invalid"

    assert result["invalid_comparisons"]

    assert result["comparisons"][0]["comparison_status"] == "invalid"


def test_string_comparison_is_case_insensitive():
    document_a = {
        "source_document": "A.docx",
        "fields": {
            "supplier_name": "XYZ Supplies",
        },
    }

    document_b = {
        "source_document": "B.docx",
        "fields": {
            "supplier_name": "xyz supplies",
        },
    }

    rules = [
        {
            "field_a": "supplier_name",
            "field_b": "supplier_name",
            "comparison_type": "string",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=document_a,
        document_b=document_b,
        comparison_rules=rules,
    )

    assert result["comparisons"][0]["comparison_status"] == "match"


def test_unknown_comparison_type_is_invalid():
    document_a = {
        "source_document": "A.docx",
        "fields": {
            "amount": "100",
        },
    }

    document_b = {
        "source_document": "B.docx",
        "fields": {
            "amount": "100",
        },
    }

    rules = [
        {
            "field_a": "amount",
            "field_b": "amount",
            "comparison_type": "unsupported",
        }
    ]

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=document_a,
        document_b=document_b,
        comparison_rules=rules,
    )

    assert result["reconciliation_status"] == "invalid"

    assert result["invalid_comparisons"]


def test_ambiguous_candidate_values_are_identified():
    service = ReconciliationService()

    result = service.classify_field_candidates(
        candidates=[
            "01/02/2026",
            "02/01/2026",
        ]
    )

    assert result["field_status"] == "ambiguous"

    assert result["value"] is None

    assert len(result["candidates"]) == 2


def test_identical_candidate_values_are_extracted():
    service = ReconciliationService()

    result = service.classify_field_candidates(
        candidates=[
            "INV-1001",
            "INV-1001",
        ]
    )

    assert result["field_status"] == "extracted"

    assert result["value"] == "INV-1001"


def test_all_invoice_po_comparison_rules():
    invoice = create_sample_invoice()

    purchase_order = create_sample_purchase_order()

    service = ReconciliationService()

    result = service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=INVOICE_PO_COMPARISON_RULES,
    )

    assert result["reconciliation_status"] == "conflict_detected"

    assert len(result["comparisons"]) == 4

    assert len(result["conflicts"]) == 2

    statuses = [
        item["comparison_status"]
        for item in result["comparisons"]
    ]

    assert statuses == [
        "match",
        "match",
        "conflict",
        "conflict",
    ]


def test_original_extracted_values_are_not_modified():
    invoice = create_sample_invoice()

    purchase_order = create_sample_purchase_order()

    original_invoice_unit_price = (
        invoice["fields"]["unit_price"]
    )

    original_po_unit_price = (
        purchase_order["fields"]["unit_price"]
    )

    service = ReconciliationService()

    service.compare_fields(
        document_a=invoice,
        document_b=purchase_order,
        comparison_rules=[
            {
                "field_a": "unit_price",
                "field_b": "unit_price",
                "comparison_type": "numeric",
            }
        ],
    )

    assert (
        invoice["fields"]["unit_price"]
        == original_invoice_unit_price
    )

    assert (
        purchase_order["fields"]["unit_price"]
        == original_po_unit_price
    )
