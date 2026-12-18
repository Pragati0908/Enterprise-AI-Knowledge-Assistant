"""
Week 6 - Structured extraction for versioned documents.

Reuses the existing Week 5 extraction runner.

Original Week 5 files remain unchanged.
"""

from __future__ import annotations

import sys

from pathlib import Path


# ==========================================================
# Project Paths
# ==========================================================

BACKEND_ROOT = (
    Path(__file__)
    .resolve()
    .parents[1]
)

PROJECT_ROOT = BACKEND_ROOT.parent

SCRIPTS_DIR = BACKEND_ROOT / "scripts"

for path in [
    BACKEND_ROOT,
    SCRIPTS_DIR,
]:

    if str(path) not in sys.path:

        sys.path.insert(
            0,
            str(path),
        )


# ==========================================================
# Reuse Existing Week 5 Runner
# ==========================================================

import run_week5_sample_extractions as week5_runner


# ==========================================================
# Output Directory
# ==========================================================

OUTPUT_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week6"
    / "extractions"
)


# ==========================================================
# Versioned Document Definitions
# ==========================================================

VERSIONED_DOCUMENTS = [

    {
        "folder": "purchase_orders",
        "filename": "PO-1001-V1.docx",
        "document_type": "purchase_order",
    },

    {
        "folder": "purchase_orders",
        "filename": "PO-1001-V2.docx",
        "document_type": "purchase_order",
    },

    {
        "folder": "purchase_orders",
        "filename": "PO-1001-V3.docx",
        "document_type": "purchase_order",
    },

    {
        "folder": "contracts",
        "filename": "CT-1001-V1.docx",
        "document_type": "contract",
    },

    {
        "folder": "contracts",
        "filename": "CT-1001-V2.docx",
        "document_type": "contract",
    },
]


# ==========================================================
# Build Week 6 Sample Configuration
# ==========================================================

def build_samples():

    samples = []

    for document in VERSIONED_DOCUMENTS:

        file_path = (
            PROJECT_ROOT
            / "sample_data"
            / "versions"
            / document["folder"]
            / document["filename"]
        )

        if not file_path.is_file():

            raise FileNotFoundError(
                f"Missing versioned document: "
                f"{file_path}"
            )

        document_type = document[
            "document_type"
        ]

        output_filename = (
            f"{document_type}_"
            f"{file_path.stem}_"
            "extraction.json"
        )

        samples.append(
            {
                "path": file_path,
                "expected_type": document_type,
                "output": output_filename,
            }
        )

    return samples


# ==========================================================
# Main Runner
# ==========================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    samples = build_samples()

    # Preserve original runner configuration.

    original_samples = (
        week5_runner.SAMPLES
    )

    original_output_dir = (
        week5_runner.OUTPUT_DIR
    )

    try:

        # Override configuration only for this process.

        week5_runner.SAMPLES = samples

        week5_runner.OUTPUT_DIR = OUTPUT_DIR

        week5_runner.main()

    finally:

        week5_runner.SAMPLES = (
            original_samples
        )

        week5_runner.OUTPUT_DIR = (
            original_output_dir
        )

    print("\n" + "=" * 60)

    print(
        "WEEK 6 VERSION EXTRACTION COMPLETED"
    )

    print("=" * 60)

    print(
        f"Documents processed: {len(samples)}"
    )

    print(
        f"Output directory: {OUTPUT_DIR}"
    )


if __name__ == "__main__":

    main()