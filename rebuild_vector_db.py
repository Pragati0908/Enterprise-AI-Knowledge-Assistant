"""
Safe rebuild of the Enterprise AI Knowledge Assistant FAISS index + metadata.

Run from the project root:
    python rebuild_vector_db.py          # dry run; active files are not replaced
    python rebuild_vector_db.py --apply  # validate, back up, then replace active files

The script uses the project's own text extraction, cleaning, chunking, and embedding
services. It does not write to SQLite or document analytics.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import faiss
import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parent
BACKEND_DIR = PROJECT_ROOT / "backend"
UPLOAD_DIR = BACKEND_DIR / "uploads"
VECTOR_DIR = BACKEND_DIR / "vector_db"
FAISS_PATH = VECTOR_DIR / "faiss.index"
METADATA_PATH = VECTOR_DIR / "metadata.json"
EXPECTED_DIMENSION = 384
CHUNK_SIZE = 500
CHUNK_OVERLAP = 0

sys.path.insert(0, str(BACKEND_DIR))

from app.services.chunker import TextChunker
from app.services.document_processing_service import extract_and_clean_text
from app.services.embedding_service import EmbeddingService


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_existing_document_names() -> list[str]:
    if not METADATA_PATH.is_file():
        raise RuntimeError(f"Required metadata file not found: {METADATA_PATH}")

    with METADATA_PATH.open("r", encoding="utf-8") as stream:
        old_records = json.load(stream)

    if not isinstance(old_records, list) or not old_records:
        raise RuntimeError("metadata.json must contain a non-empty JSON list.")

    names = []
    seen = set()
    for position, record in enumerate(old_records):
        if not isinstance(record, dict):
            raise RuntimeError(f"Existing metadata record {position} is not an object.")
        name = Path(str(record.get("document") or record.get("source") or "")).name.strip()
        if not name:
            raise RuntimeError(
                f"Existing metadata record {position} has no document/source filename."
            )
        key = name.casefold()
        if key not in seen:
            seen.add(key)
            names.append(name)

    return names


def find_source_file(filename: str) -> Path:
    if not UPLOAD_DIR.is_dir():
        raise RuntimeError(f"Uploads folder not found: {UPLOAD_DIR}")

    matches = sorted(
        (path for path in UPLOAD_DIR.rglob("*")
         if path.is_file() and path.name.casefold() == filename.casefold()),
        key=lambda path: str(path).casefold(),
    )

    if len(matches) == 0:
        raise RuntimeError(
            f"Source document '{filename}' was not found under {UPLOAD_DIR}. "
            "No active index files have been changed."
        )
    if len(matches) > 1:
        # Multiple files with the same name are safe to treat as duplicates only
        # when their full contents are byte-for-byte identical.
        hashes = {path: sha256(path) for path in matches}
        distinct_hashes = set(hashes.values())

        if len(distinct_hashes) > 1:
            details = "\n".join(
                f"  - {path} | SHA256: {hashes[path]}" for path in matches
            )
            raise RuntimeError(
                f"More than one different file matches '{filename}'. "
                f"Do not choose automatically; resolve this ambiguity first:\n{details}"
            )

        # Identical contents: choose the first path in stable sorted order.
        selected = matches[0]
        print(f"Identical duplicate files found for '{filename}'; contents match.")
        for path in matches:
            marker = "[SELECTED]" if path == selected else "[IDENTICAL COPY]"
            print(f"  - {path}  {marker}")
        return selected

    return matches[0]


def normalize_like_chunker(text: str) -> str:
    # Must match TextChunker.chunk_text's normalization exactly.
    import re
    return re.sub(r"\s+", " ", text).strip()


def prepare_records():
    names = read_existing_document_names()
    print(f"Documents found in current metadata: {len(names)}")
    for name in names:
        print(f"  - {name}")

    # Resolve every source before starting extraction/embedding. Missing or duplicate
    # files therefore stop the run before any staging or active database write.
    sources = [(name, find_source_file(name)) for name in names]

    all_records = []
    all_embeddings = []
    per_document = []

    for name, source_path in sources:
        print(f"\nProcessing: {name}")
        print(f"Source path: {source_path}")

        cleaned_text = extract_and_clean_text(source_path)
        if not isinstance(cleaned_text, str) or not cleaned_text.strip():
            raise RuntimeError(f"No usable text could be extracted from '{name}'.")

        normalized_text = normalize_like_chunker(cleaned_text)
        chunks = TextChunker.chunk_text(
            text=cleaned_text,
            source=name,
            chunk_size=CHUNK_SIZE,
            overlap=CHUNK_OVERLAP,
        )
        if not chunks:
            raise RuntimeError(f"The chunker returned no chunks for '{name}'.")

        # Verify exact coverage and character offsets before embedding.
        expected_start = 0
        for number, chunk in enumerate(chunks, start=1):
            text = chunk.get("text")
            start = chunk.get("start_index")
            end = chunk.get("end_index")
            length = chunk.get("chunk_length")

            if not isinstance(text, str) or not text:
                raise RuntimeError(f"{name}: chunk {number} has empty/non-string text.")
            if not isinstance(start, int) or not isinstance(end, int):
                raise RuntimeError(f"{name}: chunk {number} has invalid offsets.")
            if start != expected_start:
                raise RuntimeError(
                    f"{name}: chunk {number} starts at {start}; expected {expected_start}."
                )
            if end - start != len(text) or length != len(text):
                raise RuntimeError(f"{name}: chunk {number} length/offset mismatch.")
            if len(text) > CHUNK_SIZE:
                raise RuntimeError(
                    f"{name}: chunk {number} is {len(text)} characters; limit is {CHUNK_SIZE}."
                )
            if normalized_text[start:end] != text:
                raise RuntimeError(
                    f"{name}: chunk {number} does not match its source text slice."
                )
            expected_start = end

        if expected_start != len(normalized_text):
            raise RuntimeError(
                f"{name}: chunks cover {expected_start} characters, "
                f"but normalized text has {len(normalized_text)}."
            )
        if "".join(chunk["text"] for chunk in chunks) != normalized_text:
            raise RuntimeError(f"{name}: joining chunk text does not reproduce source text.")

        chunk_texts = [chunk["text"] for chunk in chunks]
        embeddings = np.asarray(
            EmbeddingService.generate_embeddings(chunk_texts),
            dtype=np.float32,
        )

        if embeddings.ndim != 2:
            raise RuntimeError(f"{name}: embeddings have invalid shape {embeddings.shape}.")
        if embeddings.shape != (len(chunks), EXPECTED_DIMENSION):
            raise RuntimeError(
                f"{name}: expected embedding shape "
                f"({len(chunks)}, {EXPECTED_DIMENSION}), got {embeddings.shape}."
            )
        if not np.isfinite(embeddings).all():
            raise RuntimeError(f"{name}: embeddings contain NaN or infinite values.")

        first_id = len(all_records)
        for chunk in chunks:
            vector_id = len(all_records)
            text = chunk["text"]  # Intentionally do NOT strip; offsets refer to exact text.
            all_records.append({
                "vector_id": vector_id,
                "chunk_id": int(chunk["chunk_id"]),
                "document": name,
                "source": name,
                "page": 1,
                "text": text,
                "start_index": int(chunk["start_index"]),
                "end_index": int(chunk["end_index"]),
                "chunk_length": len(text),
            })

        all_embeddings.append(embeddings)
        per_document.append((name, len(chunks), len(normalized_text), first_id))
        print(
            f"  Extracted characters: {len(normalized_text)} | "
            f"Chunks: {len(chunks)} | "
            f"Chunk lengths: {min(map(len, chunk_texts))}–{max(map(len, chunk_texts))}"
        )

    if not all_records or not all_embeddings:
        raise RuntimeError("Rebuild produced no records or embeddings.")

    matrix = np.vstack(all_embeddings).astype(np.float32, copy=False)
    if matrix.shape != (len(all_records), EXPECTED_DIMENSION):
        raise RuntimeError(
            f"Combined embedding matrix has shape {matrix.shape}; "
            f"expected ({len(all_records)}, {EXPECTED_DIMENSION})."
        )

    # Build a NEW index in memory; do not mutate the active index.
    new_index = faiss.IndexFlatL2(EXPECTED_DIMENSION)
    new_index.add(matrix)

    if new_index.ntotal != len(all_records):
        raise RuntimeError(
            f"FAISS has {new_index.ntotal} vectors but metadata has {len(all_records)} records."
        )

    for position, record in enumerate(all_records):
        if record["vector_id"] != position:
            raise RuntimeError(f"Metadata vector_id mismatch at position {position}.")

    return new_index, all_records, per_document


def stage_and_validate(index, records) -> tuple[Path, Path]:
    VECTOR_DIR.mkdir(parents=True, exist_ok=True)
    token = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    staged_index = VECTOR_DIR / f".faiss_rebuild_{token}.index"
    staged_metadata = VECTOR_DIR / f".metadata_rebuild_{token}.json"

    try:
        faiss.write_index(index, str(staged_index))
        with staged_metadata.open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(records, stream, indent=2, ensure_ascii=False)
            stream.write("\n")

        # Reopen the staged artifacts from disk, not just the in-memory objects.
        disk_index = faiss.read_index(str(staged_index))
        with staged_metadata.open("r", encoding="utf-8") as stream:
            disk_records = json.load(stream)

        if disk_index.d != EXPECTED_DIMENSION:
            raise RuntimeError(f"Staged FAISS dimension is {disk_index.d}, not {EXPECTED_DIMENSION}.")
        if disk_index.ntotal != len(disk_records) or disk_index.ntotal == 0:
            raise RuntimeError(
                f"Staged count mismatch: FAISS={disk_index.ntotal}, metadata={len(disk_records)}."
            )
        if not isinstance(disk_records, list):
            raise RuntimeError("Staged metadata is not a JSON list.")
        for position, record in enumerate(disk_records):
            if record.get("vector_id") != position:
                raise RuntimeError(f"Staged metadata is misaligned at position {position}.")
            text = record.get("text")
            if not isinstance(text, str) or not text:
                raise RuntimeError(f"Staged metadata record {position} has empty text.")
            if record.get("chunk_length") != len(text):
                raise RuntimeError(f"Staged metadata record {position} has incorrect chunk_length.")
            if len(text) > CHUNK_SIZE:
                raise RuntimeError(f"Staged metadata record {position} exceeds chunk limit.")

        return staged_index, staged_metadata
    except Exception:
        staged_index.unlink(missing_ok=True)
        staged_metadata.unlink(missing_ok=True)
        raise


def create_verified_backup() -> Path:
    if not FAISS_PATH.is_file() or not METADATA_PATH.is_file():
        raise RuntimeError(
            "Both existing faiss.index and metadata.json must exist before --apply. "
            "Nothing has been replaced."
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = VECTOR_DIR / f"backup_rebuild_{timestamp}"
    # Do not overwrite any backup if two runs occur within the same second.
    suffix = 1
    while backup_dir.exists():
        backup_dir = VECTOR_DIR / f"backup_rebuild_{timestamp}_{suffix}"
        suffix += 1
    backup_dir.mkdir(parents=True)

    try:
        backup_index = backup_dir / "faiss.index"
        backup_metadata = backup_dir / "metadata.json"
        shutil.copy2(FAISS_PATH, backup_index)
        shutil.copy2(METADATA_PATH, backup_metadata)

        if sha256(FAISS_PATH) != sha256(backup_index):
            raise RuntimeError("FAISS backup verification failed.")
        if sha256(METADATA_PATH) != sha256(backup_metadata):
            raise RuntimeError("Metadata backup verification failed.")

        # Ensure the backup files can actually be parsed.
        backup_faiss = faiss.read_index(str(backup_index))
        with backup_metadata.open("r", encoding="utf-8") as stream:
            backup_records = json.load(stream)
        print(f"\nVerified backup created: {backup_dir}")
        print(
            f"Previous database: FAISS={backup_faiss.ntotal}, "
            f"metadata={len(backup_records)}"
        )
        return backup_dir
    except Exception:
        # Keep an incomplete backup directory for inspection; never delete originals.
        raise


def apply_staged_files(staged_index: Path, staged_metadata: Path, backup_dir: Path) -> None:
    # Replace only after the staged files and backup have both been verified.
    try:
        os.replace(staged_index, FAISS_PATH)
        os.replace(staged_metadata, METADATA_PATH)

        final_index = faiss.read_index(str(FAISS_PATH))
        with METADATA_PATH.open("r", encoding="utf-8") as stream:
            final_records = json.load(stream)

        if final_index.ntotal != len(final_records):
            raise RuntimeError(
                f"Post-replacement validation failed: FAISS={final_index.ntotal}, "
                f"metadata={len(final_records)}."
            )
        if final_index.d != EXPECTED_DIMENSION:
            raise RuntimeError(f"Post-replacement FAISS dimension is {final_index.d}.")
        for position, record in enumerate(final_records):
            if record.get("vector_id") != position:
                raise RuntimeError(f"Post-replacement metadata mismatch at {position}.")
    except Exception as error:
        # Restore both originals if either replacement or post-check fails.
        try:
            shutil.copy2(backup_dir / "faiss.index", FAISS_PATH)
            shutil.copy2(backup_dir / "metadata.json", METADATA_PATH)
            print("ERROR: Rebuild failed. Original files have been restored from backup.")
        except Exception as restore_error:
            raise RuntimeError(
                f"Rebuild failed ({error}) and automatic restore also failed ({restore_error}). "
                f"Restore manually from: {backup_dir}"
            ) from restore_error
        raise RuntimeError(f"Rebuild failed; original files restored. Cause: {error}") from error


def main() -> int:
    parser = argparse.ArgumentParser(description="Safely rebuild FAISS and metadata.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Replace active files only after full validation and a verified backup.",
    )
    parser.add_argument(
        "--keep-staged",
        action="store_true",
        help="Keep validated staged files after a dry run so they can be tested separately.",
    )
    args = parser.parse_args()

    print("=" * 72)
    print("ENTERPRISE AI KNOWLEDGE ASSISTANT — VECTOR DATABASE REBUILD")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Mode: {'APPLY (active files will be replaced after validation)' if args.apply else 'DRY RUN (active files will NOT be replaced)'}")
    print("=" * 72)

    staged_index = None
    staged_metadata = None
    keep_staged_files = False
    try:
        new_index, records, document_summary = prepare_records()
        staged_index, staged_metadata = stage_and_validate(new_index, records)

        print("\nVALIDATION PASSED")
        print(f"Documents: {len(document_summary)}")
        for name, chunks, chars, first_id in document_summary:
            print(f"  {name}: {chunks} chunks, {chars} normalized chars, first vector ID {first_id}")
        print(f"New FAISS vectors: {new_index.ntotal}")
        print(f"New metadata records: {len(records)}")
        print(f"Embedding dimension: {new_index.d}")
        print(f"Staged files verified: {staged_index.name}, {staged_metadata.name}")

        if not args.apply:
            print("\nDRY RUN COMPLETE: active faiss.index and metadata.json were not changed.")
            if args.keep_staged:
                keep_staged_files = True
                print("Validated staged files have been retained for separate testing:")
                print(f"  FAISS:    {staged_index}")
                print(f"  Metadata: {staged_metadata}")
            else:
                print("Temporary staged files will be removed after this run.")
            print("If the document list and counts above are correct, the next step is:")
            print("    python rebuild_vector_db.py --apply")
            return 0

        backup_dir = create_verified_backup()
        apply_staged_files(staged_index, staged_metadata, backup_dir)
        staged_index = None
        staged_metadata = None

        print("\nSUCCESS: the new FAISS index and metadata are installed and validated.")
        print(f"Final FAISS vectors: {faiss.read_index(str(FAISS_PATH)).ntotal}")
        with METADATA_PATH.open("r", encoding="utf-8") as stream:
            final_records = json.load(stream)
        print(f"Final metadata records: {len(final_records)}")
        print(f"Backup retained at: {backup_dir}")
        print("\nDo not rebuild Docker yet. First run the verification commands from the instructions.")
        return 0

    except Exception as error:
        print(f"\nSTOPPED: {error}")
        print("The active index/metadata have not been intentionally modified by a dry run.")
        return 1
    finally:
        if not keep_staged_files:
            if staged_index is not None:
                staged_index.unlink(missing_ok=True)
            if staged_metadata is not None:
                staged_metadata.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
