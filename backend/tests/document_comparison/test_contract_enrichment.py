from copy import deepcopy

from app.services.document_comparison.contract_enrichment import (
    ContractEnrichmentService,
)


def make_extraction():

    return {
        "document_type": "contract",

        "source_document": "test_contract.docx",

        "document_id": "DOC-TEST-CONTRACT",

        "fields": {
            "payment_terms": None,
        },

        "field_status": {
            "payment_terms": "missing",
        },

        "field_evidence": {
            "payment_terms": [],
        },
    }


def test_payment_terms_extraction():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Payment Terms 30 days "
            "Maximum Unit Price INR 1000"
        ),
    )

    assert (
        result["fields"]["payment_terms"]
        == "30 days"
    )

    assert (
        result["field_status"]["payment_terms"]
        == "extracted"
    )


def test_maximum_unit_price_extraction():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Currency INR "
            "Maximum Unit Price INR 1100"
        ),
    )

    assert (
        result["fields"]["maximum_unit_price"]
        == "1100"
    )

    assert result["fields"]["currency"] == "INR"


def test_audit_clause_extraction():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Audit Clause Annual compliance audit required."
        ),
    )

    assert (
        result["fields"]["audit_clause"]
        == "Annual compliance audit required."
    )

    assert (
        result["field_status"]["audit_clause"]
        == "extracted"
    )


def test_reviewed_confirmed_absence():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text="Payment Terms 30 days",
        confirmed_absent_fields={
            "audit_clause",
        },
    )

    assert (
        result["fields"]["audit_clause"]
        is None
    )

    assert (
        result["field_status"]["audit_clause"]
        == "confirmed_absent"
    )


def test_missing_is_not_confirmed_absent():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text="Payment Terms 30 days",
    )

    assert (
        result["field_status"]["audit_clause"]
        == "missing"
    )


def test_exact_evidence_offsets():

    text = (
        "Contract Number CT-1001 "
        "Payment Terms 45 days "
        "Maximum Unit Price INR 1100"
    )

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=text,
    )

    evidence = result[
        "field_evidence"
    ]["payment_terms"][0]

    start = evidence["start_index"]

    end = evidence["end_index"]

    assert (
        text[start:end]
        == evidence["source_quote"]
    )


def test_original_extraction_not_modified():

    extraction = make_extraction()

    original = deepcopy(extraction)

    ContractEnrichmentService.enrich(
        extraction=extraction,
        document_text="Payment Terms 30 days",
    )

    assert extraction == original


def test_existing_extracted_value_preserved():

    extraction = make_extraction()

    extraction["fields"][
        "payment_terms"
    ] = "30 days"

    extraction["field_status"][
        "payment_terms"
    ] = "extracted"

    result = ContractEnrichmentService.enrich(
        extraction=extraction,
        document_text="Payment Terms 45 days",
    )

    assert (
        result["fields"]["payment_terms"]
        == "30 days"
    )


def test_duplicate_labels_not_guessed():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Payment Terms 30 days "
            "Payment Terms 45 days"
        ),
    )

    assert (
        result["fields"]["payment_terms"]
        is None
    )


def test_conflicting_currency_not_accepted():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Currency INR "
            "Maximum Unit Price USD 1100"
        ),
    )

    assert (
        result["fields"]["maximum_unit_price"]
        is None
    )

    assert (
        result["field_status"]["maximum_unit_price"]
        == "uncertain"
    )


def test_existing_clause_overrides_absence_request():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Audit Clause Annual audit required."
        ),
        confirmed_absent_fields={
            "audit_clause",
        },
    )

    assert (
        result["field_status"]["audit_clause"]
        == "extracted"
    )

def test_confidentiality_word_inside_clause():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Confidentiality "
            "Both parties shall maintain confidentiality. "
            "Version 1 "
            "Payment Terms 30 days"
        ),
    )

    assert (
        result["fields"]["confidentiality_clause"]
        == "Both parties shall maintain confidentiality."
    )

    assert (
        result["field_status"]["confidentiality_clause"]
        == "extracted"
    )


def test_confidentiality_with_colon():

    result = ContractEnrichmentService.enrich(
        extraction=make_extraction(),
        document_text=(
            "Confidentiality: "
            "Both parties shall maintain confidentiality. "
            "Version: 2 "
            "Payment Terms: 45 days"
        ),
    )

    assert (
        result["fields"]["confidentiality_clause"]
        == "Both parties shall maintain confidentiality."
    )

    assert (
        result["fields"]["payment_terms"]
        == "45 days"
    )