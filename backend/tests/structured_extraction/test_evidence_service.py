
import pytest

from app.services.structured_extraction.evidence_service import (
    EvidenceService,
)


def test_evidence_is_attached_to_extracted_field():
    service = EvidenceService()

    result = {
        "fields": {
            "invoice_number": "INV-1001",
            "total_amount": "120000",
            "tax_amount": None,
        },
        "field_evidence": {},
    }

    evidence = {
        "invoice_number": [
            {
                "source_document": "INV-1001.docx",
                "page_number": 1,
                "chunk_id": 1,
                "source_quote": "Invoice Number: INV-1001",
            }
        ],
        "total_amount": [
            {
                "source_document": "INV-1001.docx",
                "page_number": 1,
                "chunk_id": 1,
                "source_quote": "Total Amount: INR 120000",
            }
        ],
    }

    document_text = (
        "Invoice Number: INV-1001\n"
        "Total Amount: INR 120000\n"
    )

    updated_result = service.attach_evidence(
        extraction_result=result,
        evidence_by_field=evidence,
        document_text=document_text,
    )

    assert (
        updated_result["field_evidence"]["invoice_number"][0]
        ["source_quote"]
        == "Invoice Number: INV-1001"
    )

    assert (
        updated_result["field_evidence"]["total_amount"][0]
        ["source_quote"]
        == "Total Amount: INR 120000"
    )

    assert updated_result["field_evidence"]["tax_amount"] == []

    assert updated_result["evidence_warnings"] == []


def test_evidence_quote_not_in_document_is_rejected():
    service = EvidenceService()

    result = {
        "fields": {
            "unit_price": "1200",
        },
        "field_evidence": {},
    }

    evidence = {
        "unit_price": [
            {
                "source_document": "INV-1001.docx",
                "page_number": 1,
                "chunk_id": 1,
                "source_quote": "Unit Price: INR 999",
            }
        ],
    }

    document_text = "Unit Price: INR 1200"

    updated_result = service.attach_evidence(
        extraction_result=result,
        evidence_by_field=evidence,
        document_text=document_text,
    )

    assert updated_result["field_evidence"]["unit_price"] == []

    assert updated_result["evidence_warnings"]


def test_missing_value_has_no_evidence():
    service = EvidenceService()

    result = {
        "fields": {
            "tax_amount": None,
        },
        "field_evidence": {},
    }

    evidence = {
        "tax_amount": [
            {
                "source_document": "INV-1001.docx",
                "page_number": 1,
                "chunk_id": 1,
                "source_quote": "Tax Amount: INR 100",
            }
        ],
    }

    updated_result = service.attach_evidence(
        extraction_result=result,
        evidence_by_field=evidence,
        document_text="Tax Amount: INR 100",
    )

    assert updated_result["field_evidence"]["tax_amount"] == []


def test_missing_evidence_defaults_to_empty_list():
    service = EvidenceService()

    result = {
        "fields": {
            "invoice_number": "INV-1001",
        },
        "field_evidence": {},
    }

    updated_result = service.attach_evidence(
        extraction_result=result,
        evidence_by_field={},
        document_text="Invoice Number: INV-1001",
    )

    assert updated_result["field_evidence"]["invoice_number"] == []


def test_invalid_evidence_record_is_skipped():
    service = EvidenceService()

    result = {
        "fields": {
            "invoice_number": "INV-1001",
        },
        "field_evidence": {},
    }

    evidence = {
        "invoice_number": [
            "not an evidence dictionary",
        ],
    }

    updated_result = service.attach_evidence(
        extraction_result=result,
        evidence_by_field=evidence,
        document_text="Invoice Number: INV-1001",
    )

    assert updated_result["field_evidence"]["invoice_number"] == []
    assert updated_result["evidence_warnings"]


def test_non_dictionary_fields_raises_type_error():
    service = EvidenceService()

    result = {
        "fields": "not a dictionary",
    }

    with pytest.raises(TypeError):
        service.attach_evidence(
            extraction_result=result,
            evidence_by_field={},
        )
