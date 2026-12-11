
"""Week 5 Sample Structured Extractions.

Runs structured extraction against:
- INV-1001.docx
- PO-1001.docx
- CT-1001.docx
- CP-1001.docx

Command:
    python backend/scripts/run_week5_sample_extractions.py

LLM callable configuration:
    WEEK5_LLM_CALLABLE=python.module:function_name
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Callable

from app.db import database as database_module

from app.services.document_processing_service import (
    process_document_file,
    extract_and_clean_text,
)

from app.services.document_metadata_service import (
    DocumentMetadataService,
)

from app.services.structured_extraction.document_adapter import (
    get_document_text,
    get_document_type,
    get_source_document,
)

from app.services.structured_extraction.extraction_service import (
    StructuredExtractionService,
)

from app.services.structured_extraction.validation_service import (
    FieldValidationService,
)

from app.services.structured_extraction.evidence_service import (
    EvidenceService,
)

from app.services.structured_extraction.orchestrator import (
    StructuredExtractionOrchestrator,
)

from app.services.structured_extraction.output_service import (
    ExtractionOutputService,
)


# ==========================================================
# Project paths
# ==========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week5"
)


# ==========================================================
# Sample documents
# ==========================================================

SAMPLES = [
    {
        "path": (
            PROJECT_ROOT
            / "sample_data"
            / "invoices"
            / "INV-1001.docx"
        ),
        "expected_type": "invoice",
        "output": "invoice_INV-1001_extraction.json",
    },
    {
        "path": (
            PROJECT_ROOT
            / "sample_data"
            / "purchase_orders"
            / "PO-1001.docx"
        ),
        "expected_type": "purchase_order",
        "output": "purchase_order_PO-1001_extraction.json",
    },
    {
        "path": (
            PROJECT_ROOT
            / "sample_data"
            / "contracts"
            / "CT-1001.docx"
        ),
        "expected_type": "contract",
        "output": "contract_CT-1001_extraction.json",
    },
    {
        "path": (
            PROJECT_ROOT
            / "sample_data"
            / "compliance"
            / "CP-1001.docx"
        ),
        "expected_type": "compliance",
        "output": "compliance_CP-1001_extraction.json",
    },
]


# ==========================================================
# Existing LLM callable loader
# ==========================================================

def load_llm_callable() -> Callable[[str], str]:
    """
    Load the existing backend LLM callable.

    Environment variable format:
        WEEK5_LLM_CALLABLE=module:function_name
    """

    configured_path = os.getenv("WEEK5_LLM_CALLABLE")

    if not configured_path:
        raise RuntimeError(
            "WEEK5_LLM_CALLABLE is not configured.\n"
            "Set it to the actual existing backend LLM "
            "callable in module:function format."
        )

    if ":" not in configured_path:
        raise ValueError(
            "WEEK5_LLM_CALLABLE must use "
            "module:function format."
        )

    module_name, function_name = configured_path.split(
        ":",
        maxsplit=1,
    )

    module = importlib.import_module(module_name)

    llm_callable = getattr(
        module,
        function_name,
        None,
    )

    if not callable(llm_callable):
        raise TypeError(
            "Configured LLM object is not callable: "
            f"{configured_path}"
        )

    return llm_callable


# ==========================================================
# Database session resolver
# ==========================================================

def create_database_session():
    """
    Create a SQLAlchemy session from app.db.database.

    Supports common patterns:
    - SessionLocal()
    - SessionFactory()
    - session_factory()
    - get_db() yielding a session

    Returns:
        (db_session, cleanup_callable)
    """

    candidate_factory_names = [
        "SessionLocal",
        "SessionFactory",
        "session_factory",
    ]

    for factory_name in candidate_factory_names:

        factory = getattr(
            database_module,
            factory_name,
            None,
        )

        if callable(factory):

            db_session = factory()

            if not callable(
                getattr(db_session, "close", None)
            ):
                raise TypeError(
                    f"{factory_name} did not return "
                    "a closable database session."
                )

            return (
                db_session,
                db_session.close,
            )

    # ------------------------------------------------------
    # Handle a generator-based get_db dependency.
    # ------------------------------------------------------

    get_db = getattr(
        database_module,
        "get_db",
        None,
    )

    if callable(get_db):

        db_generator = get_db()

        if hasattr(db_generator, "__next__"):

            db_session = next(db_generator)

            def cleanup_generator():
                try:
                    db_generator.close()
                except Exception:
                    pass

            return (
                db_session,
                cleanup_generator,
            )

    raise RuntimeError(
        "Unable to create a database session from "
        "app.db.database.\n"
        "Expected SessionLocal, SessionFactory, "
        "session_factory, or generator-based get_db().\n"
        "Inspect backend/app/db/database.py."
    )


# ==========================================================
# Build orchestrator
# ==========================================================

def build_orchestrator():
    """
    Initialize the Week 5 structured extraction pipeline.
    """

    llm_callable = load_llm_callable()

    extraction_service = StructuredExtractionService(
        llm_callable=llm_callable,
    )

    validation_service = FieldValidationService()

    evidence_service = EvidenceService()

    orchestrator = StructuredExtractionOrchestrator(
        extraction_service=extraction_service,
        validation_service=validation_service,
        evidence_service=evidence_service,
    )

    return orchestrator


# ==========================================================
# Main runner
# ==========================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    orchestrator = build_orchestrator()

    db, cleanup_db = create_database_session()

    try:

        for sample in SAMPLES:

            file_path = sample["path"]

            print(
                "\n"
                + "=" * 70
            )

            print(
                f"Processing: {file_path.name}"
            )

            print(
                "=" * 70
            )

            if not file_path.exists():

                raise FileNotFoundError(
                    f"Missing sample: {file_path}"
                )

            # --------------------------------------------------
            # Stage 1: Existing document processing
            # --------------------------------------------------

            processed_document = process_document_file(
                file_path=file_path,
                filename=file_path.name,
                db=db,
            )

            # --------------------------------------------------
            # Stage 2: Obtain document text
            # --------------------------------------------------

            cleaned_text = extract_and_clean_text(
                file_path=file_path,
            )

            document_text = get_document_text(
                processed_document=processed_document,
                document_text=cleaned_text,
            )

            # --------------------------------------------------
            # Stage 3: Document type
            # --------------------------------------------------

            # Expected type is supplied as a sample-level
            # label for this controlled evaluation dataset.
            #
            # This is NOT a general document classifier.
            # It does not claim the document type was detected
            # automatically.

            document_type = get_document_type(
                processed_document=processed_document,
                document_type=sample["expected_type"],
            )

            # --------------------------------------------------
            # Stage 4: Source document
            # --------------------------------------------------

            source_document = get_source_document(
                processed_document=processed_document,
                original_file_path=str(file_path),
            )

            # --------------------------------------------------
            # Stage 5: Structured extraction with source traceability
            # --------------------------------------------------

            # The existing document processor must have
            # produced these chunks.

            chunks = processed_document.get("chunks") or []

            if not chunks:
                raise RuntimeError(
                    f"No chunks were produced for {source_document}. "
                    "Traceable structured extraction cannot continue."
                )

            # Use a stable document identifier for repeatable processing.

            document_id = f"DOC-{file_path.stem}"

            # Extract metadata from the same source text
            # used by the extraction pipeline.

            document_metadata = DocumentMetadataService.extract_metadata(
                file_path=file_path,
                text=document_text,
            )

            if not isinstance(document_metadata, dict):
                raise TypeError(
                    "DocumentMetadataService.extract_metadata() "
                    "must return a dictionary."
                )

            # Pass the existing chunks and metadata
            # to the structured extraction orchestrator.

            result = orchestrator.extract(
                document_text=document_text,
                document_type=document_type,
                source_document=source_document,
                chunks=chunks,
                document_id=document_id,
                document_metadata=document_metadata,
            )

            # --------------------------------------------------
            # Stage 6: Save result
            # --------------------------------------------------

            output_path = (
                OUTPUT_DIR
                / sample["output"]
            )

            saved_path = ExtractionOutputService.save_json(
                output_path=output_path,
                result=result,
            )

            # --------------------------------------------------
            # Stage 7: Display result summary
            # --------------------------------------------------

            print(
                f"Document type: {result.get('document_type')}"
            )

            print(
                f"Extraction status: "
                f"{result.get('extraction_status')}"
            )

            print(
                f"Validation status: "
                f"{result.get('validation_status', 'not_run')}"
            )

            print(
                f"Output: {saved_path}"
            )

    finally:

        cleanup_db()


if __name__ == "__main__":
    main()
