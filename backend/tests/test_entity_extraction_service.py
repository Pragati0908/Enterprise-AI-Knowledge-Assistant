
from app.services.entity_extraction_service import (
    EntityExtractionService
)


def test_invoice_entity_extraction():
    text = """
    Invoice Number: INV-1001
    Purchase Order Reference: PO-1001
    Supplier: XYZ Supplies
    Buyer: ABC Manufacturing
    Invoice Date: 05 November 2026
    Quantity: 100 units
    Unit Price: INR 1200
    Total Amount: INR 120000
    """

    entities = EntityExtractionService.extract_entities(
        text,
        document_id="DOC-1001"
    )

    values = [
        (entity["entity_type"], entity["entity_value"])
        for entity in entities
    ]

    assert ("DOCUMENT_ID", "INV-1001") in values
    assert ("REFERENCE_ID", "PO-1001") in values
    assert ("ORGANISATION", "XYZ Supplies") in values
    assert ("ORGANISATION", "ABC Manufacturing") in values
    assert ("QUANTITY", "100 units") in values
    assert ("MONEY", "INR 1200") in values
    assert ("MONEY", "INR 120000") in values
    assert ("DATE", "05 November 2026") in values

    assert all(
        entity["document_id"] == "DOC-1001"
        for entity in entities
    )


def test_entity_offsets():
    text = "Supplier: XYZ Supplies"

    entities = EntityExtractionService.extract_entities(
        text,
        document_id="DOC-1001"
    )

    organisation = next(
        entity
        for entity in entities
        if entity["entity_type"] == "ORGANISATION"
    )

    assert text[
        organisation["start_index"]:
        organisation["end_index"]
    ] == "XYZ Supplies"


def test_empty_text():
    entities = EntityExtractionService.extract_entities("")

    assert entities == []


def test_reference_id_is_not_document_id():
    text = """
    Invoice Number: INV-1001
    Purchase Order Reference: PO-1001
    """

    entities = EntityExtractionService.extract_entities(
        text,
        document_id="DOC-1001"
    )

    entity_types = {
        entity["entity_value"]: entity["entity_type"]
        for entity in entities
    }

    assert entity_types["INV-1001"] == "DOCUMENT_ID"
    assert entity_types["PO-1001"] == "REFERENCE_ID"
