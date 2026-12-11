
import json

import pytest

from app.services.structured_extraction.extraction_service import (
    StructuredExtractionService,
)


def fake_llm(prompt: str) -> str:
    """
    Mock LLM response for invoice extraction.

    No live model is called.
    """

    return json.dumps(
        {
            "fields": {
                "schema_version": "1.0",
                "invoice_number": "INV-1001",
                "invoice_date": "2026-11-05",
                "due_date": "2026-12-05",
                "vendor_name": "XYZ Supplies",
                "buyer_name": "ABC Manufacturing",
                "purchase_order_number": "PO-1001",
                "currency": "INR",
                "subtotal": "120000",
                "tax_amount": None,
                "total_amount": "120000",
                "quantity": "100",
                "unit_price": "1200",
                "payment_terms": "Due 5 December 2026",
            }
        }
    )


def test_invoice_extraction_returns_valid_json():
    service = StructuredExtractionService(
        llm_callable=fake_llm
    )

    result = service.extract(
        document_text=(
            "Invoice Number INV-1001. "
            "Invoice Date 05 November 2026. "
            "PO Reference PO-1001. "
            "Vendor XYZ Supplies. "
            "Buyer ABC Manufacturing. "
            "Quantity 100 units. "
            "Unit Price INR 1200. "
            "Total INR 120000. "
            "Due Date 05 December 2026."
        ),
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result["document_type"] == "invoice"
    assert result["schema_version"] == "1.0"
    assert result["source_document"] == "INV-1001.docx"

    assert result["fields"]["invoice_number"] == "INV-1001"
    assert (
        result["fields"]["purchase_order_number"]
        == "PO-1001"
    )
    assert result["fields"]["currency"] == "INR"
    assert result["fields"]["quantity"] == "100"
    assert result["fields"]["unit_price"] == "1200"
    assert result["fields"]["total_amount"] == "120000"

    assert result["field_status"]["invoice_number"] == "extracted"
    assert result["field_status"]["tax_amount"] == "missing"

    assert result["extraction_status"] == "partial"
    assert result["field_evidence"] == {}
    assert result["validation_errors"] == []


def test_invoice_extraction_returns_success_when_all_fields_present():
    def complete_fake_llm(prompt: str) -> str:
        return json.dumps(
            {
                "fields": {
                    "schema_version": "1.0",
                    "invoice_number": "INV-1001",
                    "invoice_date": "2026-11-05",
                    "due_date": "2026-12-05",
                    "vendor_name": "XYZ Supplies",
                    "buyer_name": "ABC Manufacturing",
                    "purchase_order_number": "PO-1001",
                    "currency": "INR",
                    "subtotal": "120000",
                    "tax_amount": "0",
                    "total_amount": "120000",
                    "quantity": "100",
                    "unit_price": "1200",
                    "payment_terms": "Net 30 days",
                }
            }
        )

    service = StructuredExtractionService(
        llm_callable=complete_fake_llm
    )

    result = service.extract(
        document_text="Invoice INV-1001",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result["extraction_status"] == "success"
    assert result["validation_errors"] == []


def test_empty_document_returns_failed_status():
    service = StructuredExtractionService(
        llm_callable=fake_llm
    )

    result = service.extract(
        document_text="",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result["extraction_status"] == "failed"
    assert result["fields"] == {}
    assert result["validation_errors"]
    assert "empty" in result["validation_errors"][0].lower()


def test_malformed_json_returns_failed_status():
    def malformed_fake_llm(prompt: str) -> str:
        return "{ this is not valid JSON"

    service = StructuredExtractionService(
        llm_callable=malformed_fake_llm
    )

    result = service.extract(
        document_text="Invoice INV-1001",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result["extraction_status"] == "failed"
    assert result["fields"] == {}
    assert "Invalid JSON" in result["validation_errors"][0]


def test_missing_fields_object_returns_failed_status():
    def missing_fields_fake_llm(prompt: str) -> str:
        return json.dumps(
            {
                "invoice_number": "INV-1001",
            }
        )

    service = StructuredExtractionService(
        llm_callable=missing_fields_fake_llm
    )

    result = service.extract(
        document_text="Invoice INV-1001",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result["extraction_status"] == "failed"
    assert "fields" in result["validation_errors"][0].lower()


def test_invalid_currency_returns_validation_error():
    def invalid_currency_fake_llm(prompt: str) -> str:
        return json.dumps(
            {
                "fields": {
                    "schema_version": "1.0",
                    "invoice_number": "INV-1001",
                    "currency": "XYZ",
                }
            }
        )

    service = StructuredExtractionService(
        llm_callable=invalid_currency_fake_llm
    )

    result = service.extract(
        document_text="Invoice INV-1001 Currency XYZ",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result["extraction_status"] == "failed"
    assert result["fields"] == {}
    assert "validation" in result["validation_errors"][0].lower()


def test_supported_document_type_alias_is_normalized():
    service = StructuredExtractionService(
        llm_callable=fake_llm
    )

    result = service.extract(
        document_text="Invoice INV-1001",
        document_type="TAX INVOICE",
        source_document="INV-1001.docx",
    )

    assert result["document_type"] == "invoice"


def test_llm_exception_returns_failed_status():
    def failing_fake_llm(prompt: str) -> str:
        raise RuntimeError("Mock model failure")

    service = StructuredExtractionService(
        llm_callable=failing_fake_llm
    )

    result = service.extract(
        document_text="Invoice INV-1001",
        document_type="invoice",
        source_document="INV-1001.docx",
    )

    assert result["extraction_status"] == "failed"
    assert "LLM invocation failed" in result["validation_errors"][0]
