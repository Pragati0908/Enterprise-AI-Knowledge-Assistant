
from app.services.source_traceability_service import (
    SourceTraceabilityService
)


def test_traceability_preserves_existing_fields():
    chunks = [
        {
            "vector_id": 10,
            "chunk_id": "CH-001",
            "document": "INV-1001.docx",
            "page": 1,
            "source": "INV-1001.docx",
            "start_index": 0,
            "end_index": 100,
            "chunk_length": 100,
            "text": "Invoice Number: INV-1001"
        }
    ]

    original = dict(chunks[0])

    traced = SourceTraceabilityService.attach_traceability(
        chunks=chunks,
        document_id="DOC-1001",
        filename="INV-1001.docx"
    )

    assert traced[0]["vector_id"] == 10
    assert traced[0]["chunk_id"] == "CH-001"
    assert traced[0]["document"] == "INV-1001.docx"
    assert traced[0]["text"] == original["text"]
    assert traced[0]["page"] == 1
    assert traced[0]["start_index"] == 0
    assert traced[0]["end_index"] == 100
    assert traced[0]["document_id"] == "DOC-1001"
    assert traced[0]["document_name"] == "INV-1001.docx"
    assert traced[0]["evidence_id"]

    assert traced[0]["source_location"]["page"] == 1


def test_traceability_does_not_modify_original_chunks():
    chunks = [
        {
            "chunk_id": "CH-001",
            "text": "Invoice Number: INV-1001",
            "start_index": 0,
            "end_index": 25
        }
    ]

    original = {
        key: value
        for key, value in chunks[0].items()
    }

    SourceTraceabilityService.attach_traceability(
        chunks=chunks,
        document_id="DOC-1001",
        filename="INV-1001.docx",
        document_metadata={"document_type": "invoice"}
    )

    assert chunks[0] == original

    assert "evidence_id" not in chunks[0]
    assert "document_id" not in chunks[0]


def test_evidence_id_is_reproducible():
    chunks = [
        {
            "chunk_id": "CH-001",
            "start_index": 0,
            "end_index": 100,
            "text": "Invoice Number: INV-1001"
        }
    ]

    first_result = SourceTraceabilityService.attach_traceability(
        chunks=chunks,
        document_id="DOC-1001",
        filename="INV-1001.docx"
    )

    second_result = SourceTraceabilityService.attach_traceability(
        chunks=chunks,
        document_id="DOC-1001",
        filename="INV-1001.docx"
    )

    assert (
        first_result[0]["evidence_id"]
        == second_result[0]["evidence_id"]
    )


def test_missing_chunk_id_is_generated_without_inventing_page():
    chunks = [
        {
            "text": "Invoice Number: INV-1001",
            "start_index": 0,
            "end_index": 25
        }
    ]

    traced = SourceTraceabilityService.attach_traceability(
        chunks=chunks,
        document_id="DOC-1001",
        filename="INV-1001.docx"
    )

    assert traced[0]["chunk_id"] == "DOC-1001:chunk:00001"

    assert traced[0]["document_id"] == "DOC-1001"

    assert traced[0]["evidence_id"]

    assert traced[0]["source_location"]["page"] is None
