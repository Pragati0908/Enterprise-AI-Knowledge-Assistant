
"""
Tests for StructuredExtractionOrchestrator.
"""

from unittest.mock import Mock

import pytest

from app.services.structured_extraction.orchestrator import (
    StructuredExtractionOrchestrator,
)


@pytest.fixture
def extraction_result():
    return {
        "document_type": "invoice",
        "schema_version": "1.0",
        "source_document": "INV-1001.docx",
        "extraction_status": "success",
        "fields": {
            "invoice_number": "INV-1001",
            "invoice_date": "2026-11-05",
            "vendor_name": "XYZ Supplies",
            "total_amount": "120000",
        },
        "field_status": {
            "invoice_number": "extracted",
            "invoice_date": "extracted",
            "vendor_name": "extracted",
            "total_amount": "extracted",
        },
        "field_evidence": {},
        "validation_errors": [],
    }


@pytest.fixture
def orchestrator(extraction_result):

    extraction_service = Mock()

    extraction_service.extract.return_value = (
        extraction_result.copy()
    )

    validation_service = Mock()

    validation_service.validate.return_value = {
        "document_type": "invoice",
        "validation_status": "success",
        "fields": extraction_result["fields"].copy(),
        "field_status": extraction_result[
            "field_status"
        ].copy(),
        "missing_required_fields": [],
        "validation_errors": [],
    }

    evidence_service = Mock()

    def attach_evidence(
        extraction_result,
        evidence_by_field,
        document_text=None,
    ):

        extraction_result[
            "field_evidence"
        ] = evidence_by_field

        extraction_result[
            "evidence_warnings"
        ] = []

        return extraction_result

    evidence_service.attach_evidence.side_effect = (
        attach_evidence
    )

    return StructuredExtractionOrchestrator(
        extraction_service=extraction_service,
        validation_service=validation_service,
        evidence_service=evidence_service,
        schema_selector=lambda document_type: object(),
        evidence_resolver=lambda text, result: {},
    )


def test_normalize_document_type_po(
    orchestrator,
):

    result = (
        orchestrator.normalize_document_type(
            "PO"
        )
    )

    assert result == "purchase_order"


def test_normalize_document_type_invoice(
    orchestrator,
):

    result = (
        orchestrator.normalize_document_type(
            "invoice"
        )
    )

    assert result == "invoice"


def test_normalize_document_type_invalid(
    orchestrator,
):

    with pytest.raises(
        ValueError,
    ):

        orchestrator.normalize_document_type(
            "unsupported_document"
        )


def test_extract_success(
    orchestrator,
):

    result = orchestrator.extract(
        document_text=(
            "Invoice Number: INV-1001\n"
            "Invoice Date: 2026-11-05\n"
            "Vendor: XYZ Supplies\n"
            "Total Amount: INR 120000"
        ),
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result[
        "document_type"
    ] == "invoice"

    assert result[
        "extraction_status"
    ] == "success"

    assert result[
        "validation_status"
    ] == "success"

    assert result[
        "fields"
    ]["invoice_number"] == "INV-1001"


def test_validation_service_called(
    orchestrator,
):

    orchestrator.extract(
        document_text="Invoice Number: INV-1001",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    orchestrator.validation_service.validate.assert_called_once()


def test_evidence_service_called(
    orchestrator,
):

    orchestrator.extract(
        document_text="Invoice Number: INV-1001",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    orchestrator.evidence_service.attach_evidence.assert_called_once()


def test_empty_document_text_raises(
    orchestrator,
):

    with pytest.raises(
        ValueError,
    ):

        orchestrator.extract(
            document_text="",
            document_type="invoice",
            source_document="INV-1001.docx",
        )


def test_missing_source_document_raises(
    orchestrator,
):

    with pytest.raises(
        ValueError,
    ):

        orchestrator.extract(
            document_text="Invoice Number: INV-1001",
            document_type="invoice",
            source_document="",
        )


def test_extraction_failure_skips_validation(
    orchestrator,
):

    orchestrator.extraction_service.extract.return_value = {
        "document_type": "invoice",
        "schema_version": "1.0",
        "source_document": "INV-1001.docx",
        "extraction_status": "failed",
        "fields": {},
        "field_status": {},
        "field_evidence": {},
        "validation_errors": [
            "LLM invocation failed."
        ],
    }

    result = orchestrator.extract(
        document_text="Invoice Number: INV-1001",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result[
        "extraction_status"
    ] == "failed"

    orchestrator.validation_service.validate.assert_not_called()

    orchestrator.evidence_service.attach_evidence.assert_not_called()
