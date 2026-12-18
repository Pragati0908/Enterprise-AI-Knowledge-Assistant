from __future__ import annotations

import json

from pathlib import Path

from .extraction_adapter import ExtractionAdapter

from app.services.document_processing_service import (
    extract_and_clean_text,
)


PROJECT_ROOT = Path(
    __file__
).resolve().parents[4]

CATALOG_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week6"
    / "document_catalog.json"
)


class DocumentCatalog:

    @staticmethod
    def load_catalog():

        return json.loads(
            CATALOG_PATH.read_text(
                encoding="utf-8"
            )
        )

    @staticmethod
    def resolve_path(relative_path):

        path = (
            PROJECT_ROOT / relative_path
        ).resolve()

        if not path.is_relative_to(PROJECT_ROOT):

            raise ValueError(
                "Invalid document path."
            )

        if not path.is_file():

            raise FileNotFoundError(
                "Document or extraction file missing."
            )

        return path

    @classmethod
    def load_document(cls, document_id):

        catalog = cls.load_catalog()

        if document_id not in catalog:

            raise FileNotFoundError(
                "Document not found."
            )

        record = catalog[document_id]

        extraction_path = cls.resolve_path(
            record["extraction_file"]
        )

        source_path = cls.resolve_path(
            record["source_file"]
        )

        extraction = json.loads(
            extraction_path.read_text(
                encoding="utf-8"
            )
        )

        document = ExtractionAdapter.adapt(
            extraction=extraction,
            document_id=document_id,
            logical_document_id=record[
                "logical_document_id"
            ],
            version=record["version"],
        )

        return document, source_path