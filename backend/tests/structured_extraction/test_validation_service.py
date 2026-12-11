
import pytest

from app.services.structured_extraction.validation_service import (
    FieldValidationService,
)


def test_valid_invoice_fields_pass_validation():
    service = FieldValidationService()

    fields = {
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

    result = service.validate(
        document_type="invoice",
        extracted_fields=fields,
    )

    assert result["validation_status"] == "success"
    assert result["fields"]["invoice_number"] == "INV-1001"
    assert result["field_status"]["invoice_number"] == "extracted"
    assert result["field_status"]["tax_amount"] == "missing"
    assert result["missing_required_fields"] == []
    assert result["validation_errors"] == []


def test_missing_required_invoice_fields_are_identified():
    service = FieldValidationService()

    fields = {
        "schema_version": "1.0",
        "invoice_number": None,
        "invoice_date": None,
        "vendor_name": None,
        "total_amount": None,
    }

    result = service.validate(
        document_type="invoice",
        extracted_fields=fields,
    )

    assert result["validation_status"] == "partial"

    assert "invoice_number" in result["missing_required_fields"]
    assert "invoice_date" in result["missing_required_fields"]
    assert "vendor_name" in result["missing_required_fields"]
    assert "total_amount" in result["missing_required_fields"]

    assert result["field_status"]["invoice_number"] == "missing"


def test_missing_optional_tax_amount_is_not_required():
    service = FieldValidationService()

    fields = {
        "schema_version": "1.0",
        "invoice_number": "INV-1001",
        "invoice_date": "2026-11-05",
        "vendor_name": "XYZ Supplies",
        "total_amount": "120000",
        "tax_amount": None,
    }

    result = service.validate(
        document_type="invoice",
        extracted_fields=fields,
    )

    assert result["field_status"]["tax_amount"] == "missing"
    assert "tax_amount" not in result["missing_required_fields"]


def test_invalid_currency_is_reported():
    service = FieldValidationService()

    fields = {
        "schema_version": "1.0",
        "invoice_number": "INV-1001",
        "invoice_date": "2026-11-05",
        "vendor_name": "XYZ Supplies",
        "total_amount": "120000",
        "currency": "XYZ",
    }

    result = service.validate(
        document_type="invoice",
        extracted_fields=fields,
    )

    assert result["validation_status"] == "invalid"
    assert result["validation_errors"]


def test_invalid_date_is_reported():
    service = FieldValidationService()

    fields = {
        "schema_version": "1.0",
        "invoice_number": "INV-1001",
        "invoice_date": "not-a-date",
        "vendor_name": "XYZ Supplies",
        "total_amount": "120000",
    }

    result = service.validate(
        document_type="invoice",
        extracted_fields=fields,
    )

    assert result["validation_status"] == "invalid"
    assert result["validation_errors"]


def test_tax_invoice_alias_is_normalized():
    service = FieldValidationService()

    result = service.validate(
        document_type="TAX INVOICE",
        extracted_fields={
            "schema_version": "1.0",
            "invoice_number": "INV-1001",
            "invoice_date": "2026-11-05",
            "vendor_name": "XYZ Supplies",
            "total_amount": "120000",
        },
    )

    assert result["document_type"] == "invoice"


def test_non_dictionary_input_raises_type_error():
    service = FieldValidationService()

    with pytest.raises(TypeError):
        service.validate(
            document_type="invoice",
            extracted_fields="not a dictionary",
        )
