
"""
Week 3 - Incremental Evaluation Document Ingestion

Run from the backend directory:
    python -m scripts.ingest_week3_evaluation_docs

This script appends four evaluation documents to the existing
FAISS index. It does not rebuild or replace the existing vectors.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path

import faiss
import numpy as np

from app.services.document_processing_service import (
    extract_and_clean_text,
)
from app.services.chunker import TextChunker
from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.services.metadata_store import MetadataStore


# ------------------------------------------------------------
# Project paths
# ------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
VECTOR_DIR = BACKEND_DIR / "vector_db"

FAISS_PATH = VECTOR_DIR / "faiss.index"
METADATA_PATH = VECTOR_DIR / "metadata.json"

EVALUATION_DOCUMENTS = [
    PROJECT_ROOT / "sample_data" / "purchase_orders" / "PO-1001.docx",
    PROJECT_ROOT / "sample_data" / "invoices" / "INV-1001.docx",
    PROJECT_ROOT / "sample_data" / "compliance" / "CP-1001.docx",
    PROJECT_ROOT / "sample_data" / "contracts" / "CT-1001.docx",
]


def validate_existing_database(vector_store, metadata_store):
    """Validate the active database before any modification."""

    vector_count = vector_store.total_vectors()
    metadata_count = metadata_store.total()

    if vector_count != metadata_count:
        raise RuntimeError(
            "STOP: Existing FAISS and metadata counts differ. "
            f"FAISS={vector_count}, metadata={metadata_count}"
        )

    metadata_store.validate_alignment()

    if vector_store.index.d != 384:
        raise RuntimeError(
            f"Unexpected FAISS dimension: {vector_store.index.d}"
        )

    if vector_count != 42:
        raise RuntimeError(
            "STOP: Expected the original 42-vector database before "
            f"ingestion, but found {vector_count}. "
            "Review the database before proceeding."
        )

    return vector_count


def prepare_document_records():
    """Extract, clean, chunk and embed the four evaluation documents."""

    all_records = []
    all_embeddings = []

    for file_path in EVALUATION_DOCUMENTS:

        print("\n" + "=" * 65)
        print("Processing:", file_path.name)

        if not file_path.exists():
            raise FileNotFoundError(
                f"Evaluation document not found: {file_path}"
            )

        filename = file_path.name

        # Extract and clean using the existing application pipeline.
        cleaned_text = extract_and_clean_text(file_path)

        if not cleaned_text.strip():
            raise ValueError(
                f"No usable text extracted from {filename}"
            )

        # Use the existing chunking configuration.
        chunks = TextChunker.chunk_text(
            text=cleaned_text,
            source=filename,
            chunk_size=500,
            overlap=0,
        )

        if not chunks:
            raise ValueError(
                f"No chunks generated for {filename}"
            )

        print("Characters:", len(cleaned_text))
        print("Chunks:", len(chunks))

        chunk_texts = [
            chunk["text"]
            for chunk in chunks
        ]

        embeddings = EmbeddingService.generate_embeddings(
            chunk_texts
        )

        embeddings = np.asarray(
            embeddings,
            dtype=np.float32,
        )

        if embeddings.ndim != 2:
            raise ValueError(
                f"Invalid embedding shape for {filename}: "
                f"{embeddings.shape}"
            )

        if embeddings.shape[0] != len(chunks):
            raise ValueError(
                f"Chunk/embedding count mismatch for {filename}"
            )

        if embeddings.shape[1] != 384:
            raise ValueError(
                f"Expected 384-dimensional embeddings for {filename}; "
                f"received {embeddings.shape[1]}"
            )

        if not np.isfinite(embeddings).all():
            raise ValueError(
                f"Non-finite embedding values detected for {filename}"
            )

        # Keep metadata compatible with the existing Retriever.
        for chunk in chunks:

            record = {
                "document": filename,
                "source": filename,
                "page": 1,
                "chunk_id": chunk["chunk_id"],
                "text": chunk["text"],
                "start_index": chunk["start_index"],
                "end_index": chunk["end_index"],
                "chunk_length": chunk["chunk_length"],
            }

            all_records.append(record)

        all_embeddings.append(embeddings)

    combined_embeddings = np.vstack(all_embeddings).astype(
        np.float32
    )

    if combined_embeddings.shape[0] != len(all_records):
        raise RuntimeError(
            "Combined embedding count does not match metadata count."
        )

    return all_records, combined_embeddings


def validate_staged_files(staged_index_path, staged_metadata_path):
    """Validate staged files before replacing active files."""

    staged_index = faiss.read_index(str(staged_index_path))

    staged_records = json.loads(
        staged_metadata_path.read_text(encoding="utf-8")
    )

    if staged_index.d != 384:
        raise RuntimeError("Staged FAISS dimension is incorrect.")

    if staged_index.ntotal != len(staged_records):
        raise RuntimeError(
            "Staged FAISS and metadata counts do not match."
        )

    for index, record in enumerate(staged_records):
        if record.get("vector_id") != index:
            raise RuntimeError(
                f"Staged metadata alignment error at position {index}."
            )

    return staged_index.ntotal, len(staged_records)


def main():

    print("=" * 70)
    print("WEEK 3 - INCREMENTAL EVALUATION DOCUMENT INGESTION")
    print("=" * 70)
    print("Project root:", PROJECT_ROOT)

    if not FAISS_PATH.exists() or not METADATA_PATH.exists():
        raise FileNotFoundError(
            "Existing FAISS index or metadata file is missing."
        )

    # Load the existing database from the backend working directory.
    vector_store = VectorStore(dimension=384)
    metadata_store = MetadataStore()

    original_count = validate_existing_database(
        vector_store,
        metadata_store,
    )

    print("\nOriginal vectors:", original_count)
    print("Original metadata:", metadata_store.total())

    # Prevent duplicate document indexing.
    for file_path in EVALUATION_DOCUMENTS:

        existing = metadata_store.get_by_document(
            file_path.name
        )

        if existing:
            raise RuntimeError(
                f"STOP: {file_path.name} is already indexed "
                f"({len(existing)} chunks)."
            )

    # Prepare all documents and embeddings before changing FAISS.
    new_records, new_embeddings = prepare_document_records()

    print("\nNew chunks:", len(new_records))
    print("New embedding shape:", new_embeddings.shape)

    # Prepare staged files in the same directory as the active files.
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    staged_index = VECTOR_DIR / f"faiss.week3_staged_{timestamp}.index"
    staged_metadata = VECTOR_DIR / f"metadata.week3_staged_{timestamp}.json"

    backup_index = VECTOR_DIR / f"faiss.pre_week3_{timestamp}.index"
    backup_metadata = VECTOR_DIR / f"metadata.pre_week3_{timestamp}.json"

    # Preserve in-memory metadata before appending.
    original_metadata = [
        dict(record)
        for record in metadata_store.get_all()
    ]

    try:

        # Append vectors to the already loaded FAISS index.
        vector_store.add_embeddings(new_embeddings)

        # Append metadata with sequential vector IDs.
        metadata_store.add_many(new_records)

        metadata_store.validate_alignment()

        expected_count = original_count + len(new_records)

        if vector_store.total_vectors() != expected_count:
            raise RuntimeError(
                "Unexpected FAISS count after appending."
            )

        if metadata_store.total() != expected_count:
            raise RuntimeError(
                "Unexpected metadata count after appending."
            )

        # Save staged copies, not the active database files.
        vector_store.save(staged_index)

        staged_store = MetadataStore(
            path=str(staged_metadata)
        )

        staged_store.metadata = [
            dict(record)
            for record in metadata_store.get_all()
        ]

        staged_store.save()

        staged_vectors, staged_metadata_count = validate_staged_files(
            staged_index,
            staged_metadata,
        )

        print("\nStaged database validation:")
        print("FAISS vectors:", staged_vectors)
        print("Metadata records:", staged_metadata_count)

        # Create rollback backups before committing.
        shutil.copy2(FAISS_PATH, backup_index)
        shutil.copy2(METADATA_PATH, backup_metadata)

        # Replace active files only after both staged files validate.
        faiss_replaced = False

        try:

            staged_index.replace(FAISS_PATH)
            faiss_replaced = True

            staged_metadata.replace(METADATA_PATH)

        except Exception:

            # Restore both active files if the two-file commit fails.
            if faiss_replaced:
                shutil.copy2(backup_index, FAISS_PATH)

            shutil.copy2(backup_metadata, METADATA_PATH)

            raise

        # Validate the actual files now on disk.
        final_index = faiss.read_index(str(FAISS_PATH))

        final_records = json.loads(
            METADATA_PATH.read_text(encoding="utf-8")
        )

        if final_index.ntotal != len(final_records):
            raise RuntimeError(
                "Final active database is not aligned."
            )

        if final_index.ntotal != expected_count:
            raise RuntimeError(
                "Final vector count differs from expected count."
            )

        for index, record in enumerate(final_records):
            if record.get("vector_id") != index:
                raise RuntimeError(
                    f"Final metadata alignment error at {index}."
                )

        print("\n" + "=" * 70)
        print("INGESTION COMPLETED SUCCESSFULLY")
        print("=" * 70)
        print("Original vectors:", original_count)
        print("New vectors:", len(new_records))
        print("Final vectors:", final_index.ntotal)
        print("Final metadata:", len(final_records))
        print("Dimension:", final_index.d)
        print("FAISS backup:", backup_index)
        print("Metadata backup:", backup_metadata)
        print("Aligned: True")

        for file_path in EVALUATION_DOCUMENTS:
            count = sum(
                1
                for record in final_records
                if record.get("document") == file_path.name
            )
            print(f"{file_path.name}: {count} chunks")

    
    except Exception:

        # Restore original in-memory metadata.
        metadata_store.metadata = original_metadata

        # Restore original active files if backups were created.
        if backup_index.exists() and backup_metadata.exists():
            shutil.copy2(backup_index, FAISS_PATH)
            shutil.copy2(backup_metadata, METADATA_PATH)

        # Remove incomplete staging files.
        staged_index.unlink(missing_ok=True)
        staged_metadata.unlink(missing_ok=True)

        raise


    finally:

        # Remove leftover staged files after a successful commit too.
        staged_index.unlink(missing_ok=True)
        staged_metadata.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
