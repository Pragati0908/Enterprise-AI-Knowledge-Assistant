
from pathlib import Path

from app.services.document_metadata_service import (
    DocumentMetadataService
)

from app.services.entity_extraction_service import (
    EntityExtractionService
)


class DocumentIntelligenceService:
    """
    Combines document-level metadata and extracted entities
    under one common document ID.

    This service does not modify the database, parsers,
    upload pipeline, embeddings, or FAISS index.
    """

    @staticmethod
    def analyze_document(
        file_path: str | Path,
        text: str,
        document_id: str
    ) -> dict:
        """
        Analyse a document using the existing metadata service
        and the new entity extraction service.

        Args:
            file_path: Existing document file path.
            text: Text already extracted from the document.
            document_id: Existing document identifier.

        Returns:
            A combined document intelligence structure.
        """

        if not document_id or not document_id.strip():
            raise ValueError("A valid document_id is required.")

        if not isinstance(text, str):
            raise TypeError("Document text must be a string.")

        if not text.strip():
            raise ValueError("Document text cannot be empty.")

        file_path = Path(file_path)

        # Step 1: Extract document-level metadata.
        metadata = DocumentMetadataService.extract_metadata(
            file_path,
            text
        )

        # Step 2: Extract entities using the same document ID.
        entities = EntityExtractionService.extract_entities(
            text,
            document_id=document_id
        )

        # Step 3: Associate metadata with the same document ID.
        metadata["document_id"] = document_id

        # Step 4: Return one combined document-level result.
        return {
            "document_id": document_id,
            "document_name": file_path.name,
            "metadata": metadata,
            "entities": entities,
            "total_entities": len(entities)
        }
