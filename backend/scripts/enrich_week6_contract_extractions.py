from __future__ import annotations

import hashlib
import json
import sys

from pathlib import Path


# ==========================================================
# 1. PROJECT PATHS
# ==========================================================

BACKEND_ROOT = Path(
    __file__
).resolve().parents[1]

PROJECT_ROOT = BACKEND_ROOT.parent

if str(BACKEND_ROOT) not in sys.path:

    sys.path.insert(
        0,
        str(BACKEND_ROOT),
    )


# ==========================================================
# 2. APPLICATION IMPORTS
# ==========================================================

from app.services.document_processing_service import (
    extract_and_clean_text,
)

from app.services.document_comparison.contract_enrichment import (
    ContractEnrichmentService,
)


# ==========================================================
# 3. CONFIGURATION
# ==========================================================

SOURCE_DIR = (
    PROJECT_ROOT
    / "sample_data"
    / "versions"
    / "contracts"
)

EXTRACTION_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week6"
    / "extractions"
)

OUTPUT_DIR = (
    EXTRACTION_DIR
    / "enriched"
)


DOCUMENTS = [
    {
        "document_id": "CT-1001-V1",

        # The supplied diagnostic contains the
        # complete fixture text and confirms that
        # V1 has no audit clause.

        "confirmed_absent_fields": {
            "audit_clause",
        },
    },
    {
        "document_id": "CT-1001-V2",

        "confirmed_absent_fields": set(),
    },
]


# ==========================================================
# 4. PROCESS CONTRACT
# ==========================================================

def process_contract(record):

    document_id = record["document_id"]

    source_path = (
        SOURCE_DIR
        / f"{document_id}.docx"
    )

    extraction_path = (
        EXTRACTION_DIR
        / f"contract_{document_id}_extraction.json"
    )

    output_path = (
        OUTPUT_DIR
        / f"contract_{document_id}_extraction.json"
    )

    if not source_path.is_file():

        raise FileNotFoundError(
            source_path
        )

    if not extraction_path.is_file():

        raise FileNotFoundError(
            extraction_path
        )

    extraction = json.loads(
        extraction_path.read_text(
            encoding="utf-8"
        )
    )

    if extraction.get(
        "source_document"
    ) != source_path.name:

        raise ValueError(
            "Extraction source does not match "
            "the selected contract."
        )

    source_text = extract_and_clean_text(
        file_path=source_path,
    )

    enriched = ContractEnrichmentService.enrich(
        extraction=extraction,
        document_text=source_text,
        confirmed_absent_fields=record[
            "confirmed_absent_fields"
        ],
    )

    enriched["comparison_enrichment"][
        "source_sha256"
    ] = hashlib.sha256(
        source_path.read_bytes()
    ).hexdigest()

    enriched["comparison_enrichment"][
        "original_extraction_file"
    ] = str(
        extraction_path.relative_to(
            PROJECT_ROOT
        )
    )

    enriched["comparison_enrichment"][
        "absence_review_basis"
    ] = (
        "Reviewed controlled Week 6 fixture text"
        if record["confirmed_absent_fields"]
        else None
    )

    # ------------------------------------------------------
    # Verify required enrichment fields
    # ------------------------------------------------------

    required_fields = [
        "payment_terms",
        "maximum_unit_price",
        "currency",
        "confidentiality_clause",
    ]

    for field_name in required_fields:

        if enriched["fields"].get(
            field_name
        ) is None:

            raise ValueError(
                f"{document_id}: "
                f"Required enrichment failed for "
                f"{field_name}"
            )

    audit_status = enriched[
        "field_status"
    ].get("audit_clause")

    if document_id == "CT-1001-V1":

        if audit_status != "confirmed_absent":

            raise ValueError(
                "V1 audit clause absence "
                "was not established."
            )

    elif document_id == "CT-1001-V2":

        if audit_status != "extracted":

            raise ValueError(
                "V2 audit clause extraction failed."
            )

    # ------------------------------------------------------
    # Save enriched result
    # ------------------------------------------------------

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path.write_text(
        json.dumps(
            enriched,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # ------------------------------------------------------
    # Print result
    # ------------------------------------------------------

    print(
        f"\n========== {document_id} =========="
    )

    for field_name in [
        "contract_number",
        "renewal_date",
        "payment_terms",
        "maximum_unit_price",
        "currency",
        "confidentiality_clause",
        "audit_clause",
    ]:

        value = enriched["fields"].get(
            field_name
        )

        status = enriched["field_status"].get(
            field_name
        )

        print(
            f"{field_name}: {value} "
            f"[{status}]"
        )

    print(
        f"Saved: {output_path}"
    )

    return output_path


# ==========================================================
# 5. MAIN
# ==========================================================

def main():

    print(
        "WEEK 6 CONTRACT EXTRACTION ENRICHMENT"
    )

    completed = []

    for record in DOCUMENTS:

        completed.append(
            process_contract(record)
        )

    print(
        f"\nSuccessfully enriched "
        f"{len(completed)} contracts."
    )


if __name__ == "__main__":

    main()