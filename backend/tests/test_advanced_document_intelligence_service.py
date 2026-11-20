from app.services.advanced_document_intelligence_service import (
    AdvancedDocumentIntelligenceService,
)


def test_complete_document_intelligence():
    invoice_text = """
    Invoice Number: INV-1001
    Purchase Order Reference: PO-1001
    Supplier: XYZ Supplies
    Invoice Date: 05 November 2026
    Description: Industrial Components
    Quantity: 100 units
    Unit Price: INR 1200
    Total Amount: INR 120000
    """

    chunks = [
        {
            "vector_id": 5,
            "chunk_id": "CH-INV-001",
            "document": "INV-1001.docx",
            "page": 1,
            "source": "INV-1001.docx",
            "start_index": 0,
            "end_index": len(invoice_text),
            "chunk_length": len(invoice_text),
            "text": invoice_text,
        }
    ]

    result = (
        AdvancedDocumentIntelligenceService.process_document(
            text=invoice_text,
            chunks=chunks,
            filename="INV-1001.docx",
            document_id="DOC-INV-1001",
        )
    )

    assert result["status"] == "completed"

    assert (
        result["document_metadata"]["document_type"]
        == "invoice"
    )

    assert (
        "XYZ Supplies"
        in result["document_metadata"]["organisations"]
    )

    entity_values = [
        entity["entity_value"]
        for entity in result["entities"]
    ]

    assert "INV-1001" in entity_values
    assert "INR 120000" in entity_values

    assert len(result["passages"]) == 1

    passage = result["passages"][0]

    assert passage["document_id"] == "DOC-INV-1001"
    assert passage["chunk_id"] == "CH-INV-001"
    assert passage["evidence_id"]
    assert passage["source_location"]["page"] == 1

    # Existing FAISS-related identifier must be preserved.
    assert passage["vector_id"] == 5