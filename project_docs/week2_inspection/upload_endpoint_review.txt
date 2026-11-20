"""
===============================================================
Enterprise AI Knowledge Assistant

Document Upload API

Endpoint
--------
POST /upload/

Responsibilities
----------------
1. Receive uploaded document
2. Validate file type
3. Detect duplicate files using file content
4. Save document inside extension-specific folder
5. Automatically extract text
6. Automatically clean text
7. Automatically generate chunks
8. Count generated chunks
9. Update document analytics
10. Return upload and processing information
===============================================================
"""

from pathlib import Path
import hashlib

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile
)

from sqlalchemy.orm import Session

from werkzeug.utils import secure_filename

from app.db.database import get_db

from app.services.document_processing_service import (
    process_document_file
)


# ==========================================================
# Router
# ==========================================================

router = APIRouter(
    prefix="/upload",
    tags=["Document Upload"]
)


# ==========================================================
# Project Paths
# ==========================================================

# File location:
# backend/app/api/endpoints/upload.py
#
# parents[0] -> backend/app/api/endpoints
# parents[1] -> backend/app/api
# parents[2] -> backend/app
# parents[3] -> backend
# parents[4] -> project root

PROJECT_ROOT = Path(
    __file__
).resolve().parents[4]

UPLOAD_DIR = (
    PROJECT_ROOT
    / "backend"
    / "uploads"
)

UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# ==========================================================
# Allowed File Types
# ==========================================================

ALLOWED_EXTENSIONS = {
    "pdf",
    "docx",
    "pptx",
    "xlsx"
}


# ==========================================================
# Helper: Calculate SHA-256
# ==========================================================

def calculate_file_hash(
    contents: bytes
) -> str:
    """
    Calculate SHA-256 hash of uploaded file contents.

    The hash uniquely represents the file contents for
    duplicate detection.

    Files with different filenames but identical contents
    will produce the same hash.
    """

    return hashlib.sha256(
        contents
    ).hexdigest()


# ==========================================================
# Helper: Find Duplicate File
# ==========================================================

def find_duplicate_file(
    contents: bytes,
    extension: str
):
    """
    Search existing files of the same extension and compare
    their SHA-256 hash with the uploaded file.

    Returns
    -------
    Path | None
        Existing duplicate file path if found.
        Otherwise None.
    """

    folder_path = (
        UPLOAD_DIR
        / extension
    )

    if not folder_path.exists():

        return None

    uploaded_hash = calculate_file_hash(
        contents
    )

    # ------------------------------------------------------
    # Check existing files
    # ------------------------------------------------------

    for existing_file in folder_path.iterdir():

        if not existing_file.is_file():

            continue

        try:

            existing_contents = (
                existing_file.read_bytes()
            )

            existing_hash = (
                calculate_file_hash(
                    existing_contents
                )
            )

            if existing_hash == uploaded_hash:

                return existing_file

        except Exception as error:

            # --------------------------------------------------
            # One unreadable file should not prevent other
            # files from being checked.
            # --------------------------------------------------

            print(
                "Duplicate check skipped file "
                f"{existing_file}: {error}"
            )

    return None


# ==========================================================
# Upload Endpoint
# ==========================================================

@router.post("/")
async def upload_document(

    file: UploadFile = File(...),

    db: Session = Depends(
        get_db
    )

):

    # ======================================================
    # Validate Filename
    # ======================================================

    if not file.filename:

        raise HTTPException(
            status_code=400,
            detail="No filename received."
        )

    # ======================================================
    # Secure Filename
    # ======================================================

    filename = secure_filename(
        Path(
            file.filename
        ).name
    )

    # ======================================================
    # Validate Filename After Sanitization
    # ======================================================

    if not filename:

        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    # ======================================================
    # Determine Extension
    # ======================================================

    extension = (
        Path(
            filename
        ).suffix
        .lower()
        .replace(
            ".",
            ""
        )
    )

    # ======================================================
    # Validate File Type
    # ======================================================

    if extension not in ALLOWED_EXTENSIONS:

        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type: "
                f"{extension}"
            )
        )

    # ======================================================
    # Read Uploaded File
    # ======================================================

    contents = await file.read()

    if not contents:

        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    # ======================================================
    # Duplicate Detection
    # ======================================================
    #
    # IMPORTANT:
    #
    # This check is based on FILE CONTENT, not filename.
    #
    # Therefore:
    #
    # Purushotham SM.pdf
    # Purushotham_SM.pdf
    # AnotherName.pdf
    #
    # will all be recognized as duplicates if their actual
    # file contents are identical.
    # ======================================================

    duplicate_file = find_duplicate_file(
        contents=contents,
        extension=extension
    )

    if duplicate_file is not None:

        raise HTTPException(
            status_code=409,
            detail=(
                "Duplicate document detected. "
                f"The uploaded file has the same content as "
                f"the existing document "
                f"'{duplicate_file.name}'. "
                "The file was not uploaded again."
            )
        )

    # ======================================================
    # Create Type-specific Folder
    # ======================================================

    folder_path = (
        UPLOAD_DIR
        / extension
    )

    folder_path.mkdir(
        parents=True,
        exist_ok=True
    )

    # ======================================================
    # Final File Path
    # ======================================================

    file_path = (
        folder_path
        / filename
    )

    # ======================================================
    # Additional Filename Collision Protection
    # ======================================================
    #
    # This handles the separate case where a different file
    # has the same filename.
    #
    # We NEVER silently overwrite an existing document.
    # ======================================================

    if file_path.exists():

        raise HTTPException(
            status_code=409,
            detail=(
                f"A file named '{filename}' "
                "already exists. "
                "The existing file was not overwritten."
            )
        )

    # ======================================================
    # Save File
    # ======================================================

    with open(
        file_path,
        "wb"
    ) as buffer:

        buffer.write(contents)

    # ======================================================
    # Automatically Process Document
    # ======================================================

    processing_result = None

    processing_error = None

    try:

        processing_result = process_document_file(

            file_path=file_path,

            filename=filename,

            db=db

        )

    except Exception as error:

        processing_error = str(error)

        print(
            "Document processing failed: "
            f"{processing_error}"
        )

    # ======================================================
    # Prepare Final Response
    # ======================================================

    response = {

        "message":
            "File uploaded successfully.",

        "filename":
            filename,

        "extension":
            extension,

        "file_size_bytes":
            len(contents),

        "saved_to":
            str(
                file_path.resolve()
            ),

        "processing_completed":
            processing_result is not None,

        "total_chunks":
            (
                processing_result["total_chunks"]
                if processing_result is not None
                else 0
            )

    }

    # ======================================================
    # Include Processing Error If Any
    # ======================================================

    if processing_error is not None:

        response["processing_error"] = (
            processing_error
        )

    return response
