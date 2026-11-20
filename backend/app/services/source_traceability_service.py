
import hashlib
import json

from copy import deepcopy
from pathlib import Path
from typing import Any


class SourceTraceabilityService:
    """
    Connect document passages to their original source documents.

    This service:
    - Preserves existing chunk information.
    - Associates each chunk with a document ID.
    - Generates a deterministic evidence ID.
    - Records available source-location information.
    - Does not modify FAISS or the existing metadata.json.
    """

    @staticmethod
    def _make_evidence_id(
        document_id: str,
        chunk_id: str,
        start_index: int | None,
        end_index: int | None
    ) -> str:
        """
        Generate a reproducible evidence identifier.

        Identical document IDs, chunk IDs and offsets produce
        the same evidence ID.
        """

        source_key = json.dumps(
            {
                "document_id": document_id,
                "chunk_id": chunk_id,
                "start_index": start_index,
                "end_index": end_index
            },
            sort_keys=True,
            ensure_ascii=False
        )

        return hashlib.sha256(
            source_key.encode("utf-8")
        ).hexdigest()[:24]

    @staticmethod
    def attach_traceability(
        chunks: list[dict[str, Any]],
        document_id: str,
        filename: str,
        document_metadata: dict | None = None
    ) -> list[dict[str, Any]]:
        """
        Attach source traceability information to document chunks.

        Existing chunk fields are preserved.

        Args:
            chunks: Existing extracted document chunks.
            document_id: Common document identifier.
            filename: Original document filename.
            document_metadata: Optional document-level metadata.

        Returns:
            A new list of traceable chunk dictionaries.
        """

        if not document_id or not document_id.strip():
            raise ValueError("A valid document_id is required.")

        if not filename or not filename.strip():
            raise ValueError("A valid filename is required.")

        if not isinstance(chunks, list):
            raise TypeError("chunks must be a list.")

        document_metadata = document_metadata or {}

        if not isinstance(document_metadata, dict):
            raise TypeError("document_metadata must be a dictionary.")

        document_name = Path(filename).name

        traced_chunks = []

        for index, original_chunk in enumerate(chunks):

            if not isinstance(original_chunk, dict):
                raise TypeError(
                    f"Chunk at position {index} must be a dictionary."
                )

            # Copy the original chunk so the input is not modified.
            chunk = deepcopy(original_chunk)

            existing_document_id = chunk.get("document_id")

            if (
                existing_document_id is not None
                and existing_document_id != document_id
            ):
                raise ValueError(
                    "Chunk document_id does not match the supplied "
                    f"document_id: {existing_document_id}"
                )

            # Preserve an existing chunk ID.
            # Generate a fallback only if one is not available.
            chunk_id = chunk.get("chunk_id")

            if not chunk_id:
                chunk_id = (
                    f"{document_id}:chunk:{index + 1:05d}"
                )

            start_index = chunk.get("start_index")
            end_index = chunk.get("end_index")

            # Generate a deterministic evidence identifier.
            evidence_id = (
                SourceTraceabilityService._make_evidence_id(
                    document_id=document_id,
                    chunk_id=chunk_id,
                    start_index=start_index,
                    end_index=end_index
                )
            )

            # Preserve the original source if available.
            source = chunk.get("source", filename)

            # Keep all available source-location information.
            source_location = {
                "page": chunk.get("page"),
                "slide": chunk.get("slide"),
                "paragraph": chunk.get("paragraph"),
                "table": chunk.get("table"),
                "sheet": chunk.get("sheet"),
                "cell_range": chunk.get("cell_range"),
                "start_index": start_index,
                "end_index": end_index,
                "source": source
            }

            # Attach traceability without removing existing fields.
            chunk.update(
                {
                    "document_id": document_id,
                    "document_name": document_name,
                    "chunk_id": chunk_id,
                    "evidence_id": evidence_id,
                    "source_location": source_location,
                    "document_metadata": deepcopy(
                        document_metadata
                    )
                }
            )

            traced_chunks.append(chunk)

        return traced_chunks
