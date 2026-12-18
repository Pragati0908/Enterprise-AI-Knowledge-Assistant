from app.services.document_comparison.extraction_adapter import (
    ExtractionAdapter,
)

from app.services.document_comparison.evidence_service import (
    ComparisonEvidenceService,
)


def test_week5_evidence_mapping():

    source_text = (
        "Invoice Number INV-1001 "
        "Unit Price INR 1200 "
        "Total Amount INR 120000"
    )

    records = [
        {
            "source_document": "INV-1001.docx",
            "page_number": None,
            "chunk_id": 1,
            "source_quote": "Unit Price INR 1200",
            "document_id": "DOC-INV-1001",
            "vector_id": None,
            "evidence_id": "test-evidence-001",
            "source_location": {
                "start_index": 0,
                "end_index": len(source_text),
                "source": "INV-1001.docx",
            },
        }
    ]

    evidence = ExtractionAdapter.map_evidence(
        records,
        "INV-1001.docx",
    )

    assert len(evidence) == 1

    reference = evidence[0]

    assert reference.quotation == (
        "Unit Price INR 1200"
    )

    assert reference.chunk_id == 1

    assert reference.evidence_id == (
        "test-evidence-001"
    )

    assert reference.offset_scope == "chunk"

    assert ComparisonEvidenceService.verify_reference(
        reference,
        "INV-1001.docx",
        {
            "INV-1001.docx": source_text
        },
    )


def test_quote_outside_referenced_chunk():

    source_text = (
        "Invoice Number INV-1001 "
        "Unit Price INR 1200"
    )

    records = [
        {
            "source_document": "INV-1001.docx",
            "source_quote": "Unit Price INR 1200",
            "chunk_id": 1,
            "source_location": {
                "start_index": 0,
                "end_index": 10,
            },
        }
    ]

    reference = ExtractionAdapter.map_evidence(
        records,
        "INV-1001.docx",
    )[0]

    assert not ComparisonEvidenceService.verify_reference(
        reference,
        "INV-1001.docx",
        {
            "INV-1001.docx": source_text
        },
    )