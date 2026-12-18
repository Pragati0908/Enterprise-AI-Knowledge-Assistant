from app.services.document_comparison.schemas import (
    EvidenceReference,
)

from app.services.document_comparison.evidence_service import (
    ComparisonEvidenceService,
)


def test_valid_quotation():

    evidence = EvidenceReference(
        source_document="INV-1001.docx",
        quotation="Unit Price INR 1200",
    )

    assert ComparisonEvidenceService.verify_reference(
        evidence,
        "INV-1001.docx",
        {
            "INV-1001.docx": (
                "Invoice\nUnit Price INR 1200"
            )
        },
    )


def test_invalid_quotation():

    evidence = EvidenceReference(
        source_document="INV-1001.docx",
        quotation="Unit Price INR 9000",
    )

    assert not ComparisonEvidenceService.verify_reference(
        evidence,
        "INV-1001.docx",
        {
            "INV-1001.docx": (
                "Unit Price INR 1200"
            )
        },
    )


def test_missing_source():

    evidence = EvidenceReference(
        source_document="INV-1001.docx",
        quotation="Unit Price INR 1200",
    )

    assert not ComparisonEvidenceService.verify_reference(
        evidence,
        "INV-1001.docx",
        {},
    )


def test_wrong_document_reference():

    evidence = EvidenceReference(
        source_document="PO-1001.docx",
        quotation="Unit Price INR 1200",
    )

    assert not ComparisonEvidenceService.verify_reference(
        evidence,
        "INV-1001.docx",
        {
            "INV-1001.docx": (
                "Unit Price INR 1200"
            )
        },
    )


def test_invalid_offsets():

    evidence = EvidenceReference(
        source_document="INV-1001.docx",
        quotation="Unit Price INR 1200",
        start_index=100,
        end_index=119,
    )

    assert not ComparisonEvidenceService.verify_reference(
        evidence,
        "INV-1001.docx",
        {
            "INV-1001.docx": (
                "Unit Price INR 1200"
            )
        },
    )