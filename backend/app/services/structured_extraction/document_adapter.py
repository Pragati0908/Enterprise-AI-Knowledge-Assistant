
"""
Document Adapter.

Adapts the output of process_document_file().

The existing process_document_file() returns:
- filename
- characters
- total_chunks
- chunks
- analytics_id
- analytics

It does not return cleaned text or document type.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping


def get_document_text(
    processed_document: Any,
    document_text: str,
) -> str:

    if not isinstance(
        processed_document,
        Mapping,
    ):
        raise TypeError(
            "processed_document must be a mapping."
        )

    if not isinstance(
        document_text,
        str,
    ):
        raise TypeError(
            "document_text must be a string."
        )

    document_text = document_text.strip()

    if not document_text:
        raise ValueError(
            "Document text is empty."
        )

    return document_text


def get_document_type(
    processed_document: Any,
    document_type: str,
) -> str:

    if not isinstance(
        processed_document,
        Mapping,
    ):
        raise TypeError(
            "processed_document must be a mapping."
        )

    if not isinstance(
        document_type,
        str,
    ):
        raise TypeError(
            "document_type must be a string."
        )

    document_type = document_type.strip()

    if not document_type:
        raise ValueError(
            "document_type must not be empty."
        )

    return document_type


def get_source_document(
    processed_document: Any,
    original_file_path: str,
) -> str:

    if not isinstance(
        processed_document,
        Mapping,
    ):
        raise TypeError(
            "processed_document must be a mapping."
        )

    filename = processed_document.get(
        "filename"
    )

    if isinstance(
        filename,
        str,
    ) and filename.strip():

        return filename.strip()

    original_path = Path(
        original_file_path
    )

    return original_path.name
