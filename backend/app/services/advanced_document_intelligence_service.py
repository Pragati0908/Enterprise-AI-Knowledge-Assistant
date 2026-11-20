from app.services.document_metadata_service import (
    DocumentMetadataService,
)

from app.services.entity_extraction_service import (
    EntityExtractionService,
)

from app.services.source_traceability_service import (
    SourceTraceabilityService,
)


class AdvancedDocumentIntelligenceService:
    """
    Combines:
    1. Document-level metadata extraction.
    2. Entity identification.
    3. Document-level source identification.
    4. Passage-level source traceability.

    Existing document parsing, OCR, chunking,
    FAISS and SQLite operations remain unchanged.
    """

    @staticmethod
    def process_document(
        text,
        chunks,
        filename,
        document_id,
        known_metadata=None,
    ):
        # -------------------------------------------------
        # 1. Extract document-level metadata.
        # -------------------------------------------------

        metadata = (
            DocumentMetadataService.extract_metadata_from_text(
                filename=filename,
                text=text,
                known_metadata=known_metadata,
            )
        )

        # Preserve the Project 2 document identifier.
        metadata["document_id"] = document_id

        # -------------------------------------------------
        # 2. Extract entities.
        # -------------------------------------------------

        entities = EntityExtractionService.extract_entities(
            text=text,
            document_id=document_id,
        )

        # -------------------------------------------------
        # 3. Attach source traceability to passages.
        # -------------------------------------------------

        traced_chunks = (
            SourceTraceabilityService.attach_traceability(
                chunks=chunks,
                document_id=document_id,
                filename=filename,
                document_metadata=metadata,
            )
        )

        # -------------------------------------------------
        # 4. Return integrated document intelligence.
        # -------------------------------------------------

        return {
            "document_id": document_id,
            "document_metadata": metadata,
            "entities": entities,
            "passages": traced_chunks,
            "status": "completed",
        }