
from app.services.document_intelligence_service import (
    DocumentIntelligenceService
)


def test_document_metadata_and_entities_share_document_id(tmp_path):
    file_path = tmp_path / "INV-1001.docx"
    file_path.touch()

    document_id = "DOC-1001"

    text = """
    Invoice Number: INV-1001
    Purchase Order Reference: PO-1001
    Supplier: XYZ Supplies
    Buyer: ABC Manufacturing
    Invoice Date: 05 November 2026
    Version: 1.0
    Quantity: 100 units
    Unit Price: INR 1200
    Total Amount: INR 120000
    """

    result = DocumentIntelligenceService.analyze_document(
        file_path=file_path,
        text=text,
        document_id=document_id
    )

    assert result["document_id"] == document_id

    assert result["document_name"] == "INV-1001.docx"

    assert result["metadata"]["document_id"] == document_id

    assert result["metadata"]["document_type"] == "invoice"

    assert result["metadata"]["document_date"] == "05 November 2026"

    assert result["total_entities"] == len(result["entities"])

    assert all(
        entity["document_id"] == document_id
        for entity in result["entities"]
    )

    entity_values = {
        (entity["entity_type"], entity["entity_value"])
        for entity in result["entities"]
    }

    assert ("DOCUMENT_ID", "INV-1001") in entity_values
    assert ("REFERENCE_ID", "PO-1001") in entity_values
    assert ("ORGANISATION", "XYZ Supplies") in entity_values
    assert ("MONEY", "INR 120000") in entity_values


def test_document_intelligence_requires_document_id(tmp_path):
    file_path = tmp_path / "INV-1001.docx"
    file_path.touch()

    text = "Invoice Number: INV-1001"

    try:
        DocumentIntelligenceService.analyze_document(
            file_path=file_path,
            text=text,
            document_id=""
        )
        assert False, "Expected ValueError was not raised."

    except ValueError as error:
        assert "document_id" in str(error)


def test_document_intelligence_rejects_empty_text(tmp_path):
    file_path = tmp_path / "INV-1001.docx"
    file_path.touch()

    try:
        DocumentIntelligenceService.analyze_document(
            file_path=file_path,
            text="",
            document_id="DOC-1001"
        )
        assert False, "Expected ValueError was not raised."

    except ValueError as error:
        assert "empty" in str(error).lower()
