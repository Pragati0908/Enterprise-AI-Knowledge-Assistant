"""Week 5 Day 5 Structured Extraction End-to-End Quality Audit.

Verifies:
- Structured extraction status
- Field validation status
- Evidence quote matching
- Required source traceability identifiers
- Optional source traceability identifiers
- Missing evidence
- Validation errors
- Evidence warnings

Evidence is verified against canonical cleaned document text.

Command:
    python backend/scripts/verify_week5_day5.py

Alternatively, from the backend directory:
    python scripts/verify_week5_day5.py
"""

import json
import re
import sys
import unicodedata
from pathlib import Path


# ==================================================
# 1. BACKEND IMPORT PATH CONFIGURATION
# ==================================================

BACKEND_ROOT = Path(__file__).resolve().parents[1]

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


from app.services.document_processing_service import (
    extract_and_clean_text,
)


# ==================================================
# 2. PROJECT PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SAMPLE_DIR = PROJECT_ROOT / "sample_data"

RESULTS_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week5"
)


# ==================================================
# 3. SAMPLE DOCUMENT CONFIGURATION
# ==================================================

SAMPLES = {
    "invoice": {
        "source": (
            SAMPLE_DIR
            / "invoices"
            / "INV-1001.docx"
        ),
        "result": (
            RESULTS_DIR
            / "invoice_INV-1001_extraction.json"
        ),
    },

    "purchase_order": {
        "source": (
            SAMPLE_DIR
            / "purchase_orders"
            / "PO-1001.docx"
        ),
        "result": (
            RESULTS_DIR
            / "purchase_order_PO-1001_extraction.json"
        ),
    },

    "contract": {
        "source": (
            SAMPLE_DIR
            / "contracts"
            / "CT-1001.docx"
        ),
        "result": (
            RESULTS_DIR
            / "contract_CT-1001_extraction.json"
        ),
    },

    "compliance": {
        "source": (
            SAMPLE_DIR
            / "compliance"
            / "CP-1001.docx"
        ),
        "result": (
            RESULTS_DIR
            / "compliance_CP-1001_extraction.json"
        ),
    },
}


# ==================================================
# 4. EVIDENCE TEXT NORMALIZATION
# ==================================================

def normalize_evidence_text(value: str) -> str:
    """Normalize whitespace for evidence comparison.

    Preserve punctuation, numbers and meaningful
    source content.

    Unicode normalization ensures that equivalent
    Unicode representations can be compared.
    """

    if not isinstance(value, str):
        return ""

    value = unicodedata.normalize("NFC", value)

    value = re.sub(r"\s+", " ", value)

    return value.strip()


# ==================================================
# 5. EVIDENCE QUOTE VERIFICATION
# ==================================================

def verify_evidence_quote(
    source_quote: str,
    cleaned_document_text: str,
) -> bool:
    """Verify evidence against canonical cleaned text.

    Whitespace differences between cleaned document
    text and retrieval chunks are normalized.

    Unsupported or empty evidence quotes are rejected.
    """

    normalized_quote = normalize_evidence_text(
        source_quote
    )

    normalized_source = normalize_evidence_text(
        cleaned_document_text
    )

    if not normalized_quote:
        return False

    if not normalized_source:
        return False

    return normalized_quote in normalized_source


# ==================================================
# 6. TRACEABILITY IDENTIFIER VERIFICATION
# ==================================================

def verify_traceability_identifiers(
    evidence: dict,
) -> dict:
    """Distinguish required and optional identifiers.

    Required identifiers:
        - document_id
        - chunk_id
        - evidence_id

    Optional identifiers:
        - page_number
        - vector_id

    Optional identifiers may be unavailable for
    DOCX documents or chunks that have not been
    indexed in the vector database.
    """

    required_fields = (
        "document_id",
        "chunk_id",
        "evidence_id",
    )

    optional_fields = (
        "page_number",
        "vector_id",
    )

    def identifier_missing(value):
        return (
            value is None
            or (
                isinstance(value, str)
                and not value.strip()
            )
        )

    missing_required = [
        field
        for field in required_fields
        if identifier_missing(
            evidence.get(field)
        )
    ]

    unavailable_optional = [
        field
        for field in optional_fields
        if identifier_missing(
            evidence.get(field)
        )
    ]

    return {
        "valid": not missing_required,
        "missing_required": missing_required,
        "unavailable_optional": unavailable_optional,
    }


# ==================================================
# 7. DOCUMENT-LEVEL QUALITY AUDIT
# ==================================================

def inspect_document(document_type, paths):
    """Inspect one structured extraction result."""

    source_path = paths["source"]

    result_path = paths["result"]

    print("\n" + "=" * 75)
    print(f"DOCUMENT: {document_type.upper()}")
    print("=" * 75)


    # ==============================================
    # 7.1 VERIFY SOURCE DOCUMENT EXISTS
    # ==============================================

    if not source_path.is_file():

        print(
            f"ERROR: Source document not found: "
            f"{source_path}"
        )

        return {
            "document_type": document_type,
            "audit_status": "error",
            "errors": [
                "Source document not found"
            ],
        }


    # ==============================================
    # 7.2 VERIFY EXTRACTION RESULT EXISTS
    # ==============================================

    if not result_path.is_file():

        print(
            f"ERROR: Extraction result not found: "
            f"{result_path}"
        )

        return {
            "document_type": document_type,
            "audit_status": "error",
            "errors": [
                "Extraction result not found"
            ],
        }


    # ==============================================
    # 7.3 LOAD STRUCTURED EXTRACTION RESULT
    # ==============================================

    try:

        with result_path.open(
            "r",
            encoding="utf-8",
        ) as file:

            result = json.load(file)

        if not isinstance(result, dict):

            raise ValueError(
                "Extraction result must be a JSON object"
            )

    except (OSError, ValueError) as exc:

        print(
            f"ERROR: Unable to load extraction result: "
            f"{exc}"
        )

        return {
            "document_type": document_type,
            "source_document": source_path.name,
            "audit_status": "error",
            "errors": [str(exc)],
        }


    # ==============================================
    # 7.4 LOAD CANONICAL CLEANED DOCUMENT TEXT
    # ==============================================

    try:

        cleaned_document_text = extract_and_clean_text(
            file_path=source_path,
        )

        if (
            not isinstance(cleaned_document_text, str)
            or not cleaned_document_text.strip()
        ):

            raise ValueError(
                "Canonical cleaned document text "
                "is empty or invalid"
            )

    except Exception as exc:

        print(
            f"ERROR: Unable to extract cleaned text: "
            f"{exc}"
        )

        return {
            "document_type": document_type,
            "source_document": source_path.name,
            "audit_status": "error",
            "errors": [str(exc)],
        }


    # ==============================================
    # 7.5 READ EXTRACTION AND VALIDATION STATUS
    # ==============================================

    extraction_status = result.get(
        "extraction_status",
        "missing",
    )

    validation_status = result.get(
        "validation_status",
        "missing",
    )

    traceability_status = result.get(
        "traceability_status",
        "not_reported",
    )

    fields = result.get("fields") or {}

    field_status = result.get("field_status") or {}

    field_evidence = result.get("field_evidence") or {}

    validation_errors = (
        result.get("validation_errors") or []
    )

    evidence_warnings = (
        result.get("evidence_warnings") or []
    )

    invalid_sections = []

    for section_name, section_value in (
        ("fields", fields),
        ("field_status", field_status),
        ("field_evidence", field_evidence),
    ):

        if not isinstance(section_value, dict):

            invalid_sections.append(section_name)

    if invalid_sections:

        message = (
            "Invalid extraction result sections: "
            + ", ".join(invalid_sections)
        )

        print(f"ERROR: {message}")

        return {
            "document_type": document_type,
            "source_document": source_path.name,
            "audit_status": "error",
            "errors": [message],
        }


    # ==============================================
    # 7.6 PRINT DOCUMENT SUMMARY
    # ==============================================

    print(f"Source:               {source_path.name}")

    print(
        f"Extraction status:    "
        f"{extraction_status}"
    )

    print(
        f"Validation status:    "
        f"{validation_status}"
    )

    print(
        f"Traceability status:  "
        f"{traceability_status}"
    )

    print(
        f"Extracted fields:     "
        f"{len(fields)}"
    )

    print(
        f"Validation errors:    "
        f"{len(validation_errors)}"
    )

    print(
        f"Evidence warnings:    "
        f"{len(evidence_warnings)}"
    )

    print(
        f"Cleaned text length:  "
        f"{len(cleaned_document_text)}"
    )

    print(
        "Evidence source:       "
        "canonical_cleaned_document_text"
    )


    # ==============================================
    # 7.7 PRINT EXTRACTED FIELDS
    # ==============================================

    print("\nEXTRACTED FIELDS")

    for name, value in fields.items():

        print(f"  {name}: {value!r}")


    # ==============================================
    # 7.8 PRINT FIELD STATUS
    # ==============================================

    print("\nFIELD STATUS")

    for name, status in field_status.items():

        print(f"  {name}: {status}")


    # ==============================================
    # 7.9 INITIALIZE EVIDENCE AUDIT COUNTERS
    # ==============================================

    print("\nEVIDENCE AUDIT")

    total_evidence = 0

    valid_quotes = 0

    invalid_quotes = 0

    missing_quotes = 0

    traceability_records = 0

    records_without_traceability = 0

    invalid_evidence_records = 0

    invalid_evidence_collections = 0

    records_with_unavailable_optional = 0

    unavailable_optional_counts = {
        "page_number": 0,
        "vector_id": 0,
    }

    missing_required_identifier_counts = {
        "document_id": 0,
        "chunk_id": 0,
        "evidence_id": 0,
    }

    fields_without_evidence = []

    fields_without_valid_evidence = []

    fields_with_valid_evidence = set()

    informational_items = []


    # ==============================================
    # 7.10 AUDIT INDIVIDUAL EVIDENCE RECORDS
    # ==============================================

    for field_name, records in field_evidence.items():

        # ------------------------------------------
        # Validate evidence collection
        # ------------------------------------------

        if not isinstance(records, list):

            invalid_evidence_collections += 1

            print(
                f"  {field_name}: "
                "evidence is not a list"
            )

            continue

        if not records:

            print(
                f"  {field_name}: no evidence"
            )

            continue


        # ------------------------------------------
        # Inspect individual evidence records
        # ------------------------------------------

        for record in records:

            if not isinstance(record, dict):

                invalid_evidence_records += 1

                print(
                    f"  {field_name}: "
                    "invalid evidence record"
                )

                continue

            total_evidence += 1


            # --------------------------------------
            # A. Verify evidence quote
            # --------------------------------------

            quote = record.get(
                "source_quote",
                "",
            )

            if not normalize_evidence_text(quote):

                missing_quotes += 1

                quote_valid = False

            else:

                quote_valid = verify_evidence_quote(
                    source_quote=quote,
                    cleaned_document_text=(
                        cleaned_document_text
                    ),
                )

                if quote_valid:

                    valid_quotes += 1

                else:

                    invalid_quotes += 1


            # --------------------------------------
            # B. Verify required traceability
            # --------------------------------------

            traceability_check = (
                verify_traceability_identifiers(
                    record
                )
            )

            traceability_valid = (
                traceability_check["valid"]
            )

            missing_required = (
                traceability_check[
                    "missing_required"
                ]
            )

            unavailable_optional = (
                traceability_check[
                    "unavailable_optional"
                ]
            )

            if traceability_valid:

                traceability_records += 1

            else:

                records_without_traceability += 1

                for identifier in missing_required:

                    missing_required_identifier_counts[
                        identifier
                    ] += 1


            # --------------------------------------
            # C. Record unavailable optional IDs
            # --------------------------------------

            if unavailable_optional:

                records_with_unavailable_optional += 1

                for identifier in unavailable_optional:

                    unavailable_optional_counts[
                        identifier
                    ] += 1


            # --------------------------------------
            # D. Track fields with valid evidence
            # --------------------------------------

            if quote_valid and traceability_valid:

                fields_with_valid_evidence.add(
                    field_name
                )


            # --------------------------------------
            # E. Print evidence audit result
            # --------------------------------------

            print(
                f"  {field_name}: "
                f"quote_valid={quote_valid}, "
                f"traceability_valid="
                f"{traceability_valid}, "
                f"page={record.get('page_number')}, "
                f"chunk_id={record.get('chunk_id')}, "
                f"document_id="
                f"{record.get('document_id')}, "
                f"vector_id={record.get('vector_id')}, "
                f"evidence_id="
                f"{record.get('evidence_id')}"
            )

            if missing_required:

                print(
                    "    REVIEW: Missing required "
                    "identifiers: "
                    + ", ".join(missing_required)
                )

            if unavailable_optional:

                print(
                    "    INFO: Optional identifiers "
                    "unavailable: "
                    + ", ".join(unavailable_optional)
                )

            if not quote_valid:

                print(
                    f"    Source quote: {quote!r}"
                )


    # ==============================================
    # 7.11 CHECK POPULATED FIELDS WITHOUT EVIDENCE
    # ==============================================

    for field_name, value in fields.items():

        # Missing optional values should not require
        # evidence. False and zero remain valid values.

        if value is None:

            continue

        if (
            isinstance(value, str)
            and not value.strip()
        ):

            continue

        records = field_evidence.get(
            field_name,
            [],
        )

        if (
            not isinstance(records, list)
            or not records
        ):

            fields_without_evidence.append(
                field_name
            )

        elif (
            field_name
            not in fields_with_valid_evidence
        ):

            fields_without_valid_evidence.append(
                field_name
            )


    # ==============================================
    # 7.12 PRINT EVIDENCE AUDIT SUMMARY
    # ==============================================

    print("\nEVIDENCE AUDIT SUMMARY")

    print(
        f"  Total evidence records:       "
        f"{total_evidence}"
    )

    print(
        f"  Valid evidence quotes:        "
        f"{valid_quotes}"
    )

    print(
        f"  Invalid evidence quotes:      "
        f"{invalid_quotes}"
    )

    print(
        f"  Missing evidence quotes:      "
        f"{missing_quotes}"
    )

    print(
        f"  Complete required IDs:        "
        f"{traceability_records}"
    )

    print(
        f"  Incomplete required IDs:      "
        f"{records_without_traceability}"
    )

    print(
        f"  Invalid evidence records:     "
        f"{invalid_evidence_records}"
    )

    print(
        f"  Invalid evidence collections: "
        f"{invalid_evidence_collections}"
    )

    print(
        f"  Fields without evidence:      "
        f"{len(fields_without_evidence)}"
    )

    print(
        f"  Fields without valid evidence:"
        f" {len(fields_without_valid_evidence)}"
    )


    # ==============================================
    # 7.13 PRINT OPTIONAL IDENTIFIER INFORMATION
    # ==============================================

    print("\nOPTIONAL TRACEABILITY IDENTIFIERS")

    for identifier, count in (
        unavailable_optional_counts.items()
    ):

        print(
            f"  {identifier}: "
            f"unavailable in {count} record(s)"
        )

        if count:

            informational_items.append(
                f"{identifier} unavailable in "
                f"{count} evidence record(s); "
                "optional identifier"
            )

    if records_with_unavailable_optional:

        informational_items.append(
            f"{records_with_unavailable_optional} "
            "evidence record(s) contain unavailable "
            "optional traceability identifiers"
        )

    print(
        "  NOTE: Unavailable optional identifiers "
        "do not cause audit failure."
    )


    # ==============================================
    # 7.14 PRINT VALIDATION ERRORS
    # ==============================================

    print("\nVALIDATION ERRORS")

    if validation_errors:

        for error in validation_errors:

            print(f"  - {error}")

    else:

        print("  None")


    # ==============================================
    # 7.15 PRINT EVIDENCE WARNINGS
    # ==============================================

    print("\nEVIDENCE WARNINGS")

    if evidence_warnings:

        for warning in evidence_warnings:

            print(f"  - {warning}")

    else:

        print("  None")


    # ==============================================
    # 7.16 DETERMINE AUDIT REVIEW ITEMS
    # ==============================================

    errors = []


    # ----------------------------------------------
    # A. Validation status check
    # ----------------------------------------------

    if validation_status != "success":

        errors.append(
            "Expected validation_status='success', "
            f"got {validation_status!r}"
        )


    # ----------------------------------------------
    # B. Extraction status check
    # ----------------------------------------------

    if extraction_status not in (
        "success",
        "partial",
    ):

        errors.append(
            f"Unexpected extraction_status: "
            f"{extraction_status!r}"
        )


    # ----------------------------------------------
    # C. Extracted fields availability
    # ----------------------------------------------

    if not fields:

        errors.append(
            "No extracted fields were returned"
        )

    elif not any(
        value is not None
        and not (
            isinstance(value, str)
            and not value.strip()
        )
        for value in fields.values()
    ):

        errors.append(
            "No populated extracted fields "
            "were returned"
        )


    # ----------------------------------------------
    # D. Unsupported evidence quotes
    # ----------------------------------------------

    if invalid_quotes:

        errors.append(
            f"{invalid_quotes} evidence quote(s) "
            "not found in canonical cleaned "
            "document text"
        )


    # ----------------------------------------------
    # E. Missing evidence quotes
    # ----------------------------------------------

    if missing_quotes:

        errors.append(
            f"{missing_quotes} evidence record(s) "
            "have no valid source quote"
        )


    # ----------------------------------------------
    # F. Missing required traceability identifiers
    # ----------------------------------------------

    if records_without_traceability:

        errors.append(
            f"{records_without_traceability} "
            "evidence record(s) are missing one "
            "or more required traceability "
            "identifiers"
        )


    # ----------------------------------------------
    # G. Invalid evidence records
    # ----------------------------------------------

    if invalid_evidence_records:

        errors.append(
            f"{invalid_evidence_records} invalid "
            "evidence record(s) found"
        )


    # ----------------------------------------------
    # H. Invalid evidence collections
    # ----------------------------------------------

    if invalid_evidence_collections:

        errors.append(
            f"{invalid_evidence_collections} "
            "invalid evidence collection(s) found"
        )


    # ----------------------------------------------
    # I. Populated fields without evidence
    # ----------------------------------------------

    if fields_without_evidence:

        errors.append(
            "Populated fields without evidence: "
            + ", ".join(fields_without_evidence)
        )


    # ----------------------------------------------
    # J. Fields without valid evidence
    # ----------------------------------------------

    if fields_without_valid_evidence:

        errors.append(
            "Populated fields without valid "
            "traceable evidence: "
            + ", ".join(
                fields_without_valid_evidence
            )
        )


    # ----------------------------------------------
    # K. Explicit validation errors
    # ----------------------------------------------

    if validation_errors:

        errors.append(
            f"{len(validation_errors)} field "
            "validation error(s) reported"
        )


    # ----------------------------------------------
    # L. Evidence warnings
    # ----------------------------------------------

    if evidence_warnings:

        errors.append(
            f"{len(evidence_warnings)} evidence "
            "warning(s) require review"
        )


    # ==============================================
    # 7.17 DETERMINE FINAL DOCUMENT AUDIT STATUS
    # ==============================================

    audit_status = (
        "passed"
        if not errors
        else "review_required"
    )

    print(
        f"\nAUDIT STATUS: "
        f"{audit_status.upper()}"
    )

    for error in errors:

        print(f"  REVIEW: {error}")

    for item in informational_items:

        print(f"  INFO: {item}")


    # ==============================================
    # 7.18 RETURN DOCUMENT AUDIT RESULT
    # ==============================================

    return {
        "document_type": document_type,

        "source_document": source_path.name,

        "result_file": str(result_path),

        "extraction_status": extraction_status,

        "validation_status": validation_status,

        "traceability_status": traceability_status,

        "evidence_text_basis": (
            "canonical_cleaned_document_text"
        ),

        "cleaned_document_text_length": (
            len(cleaned_document_text)
        ),

        "extracted_field_count": len(fields),

        "evidence_record_count": total_evidence,

        "valid_evidence_quote_count": valid_quotes,

        "invalid_evidence_quote_count": invalid_quotes,

        "missing_evidence_quote_count": missing_quotes,

        "traceability_complete_record_count": (
            traceability_records
        ),

        "traceability_incomplete_record_count": (
            records_without_traceability
        ),

        "required_traceability_identifiers": [
            "document_id",
            "chunk_id",
            "evidence_id",
        ],

        "optional_traceability_identifiers": [
            "page_number",
            "vector_id",
        ],

        "missing_required_identifier_counts": (
            missing_required_identifier_counts
        ),

        "records_with_unavailable_optional_identifiers": (
            records_with_unavailable_optional
        ),

        "unavailable_optional_identifier_counts": (
            unavailable_optional_counts
        ),

        "invalid_evidence_record_count": (
            invalid_evidence_records
        ),

        "invalid_evidence_collection_count": (
            invalid_evidence_collections
        ),

        "fields_without_evidence": (
            fields_without_evidence
        ),

        "fields_without_valid_evidence": (
            fields_without_valid_evidence
        ),

        "validation_errors": validation_errors,

        "evidence_warnings": evidence_warnings,

        "audit_status": audit_status,

        "review_items": errors,

        "informational_items": informational_items,
    }


# ==================================================
# 8. MAIN QUALITY AUDIT EXECUTION
# ==================================================

def main():
    """Run the Week 5 Day 5 quality audit."""

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    audit_results = []


    # ==============================================
    # 8.1 AUDIT ALL SAMPLE DOCUMENTS
    # ==============================================

    for document_type, paths in SAMPLES.items():

        audit_results.append(
            inspect_document(
                document_type,
                paths,
            )
        )


    # ==============================================
    # 8.2 CALCULATE DOCUMENT AUDIT COUNTS
    # ==============================================

    passed = sum(
        item["audit_status"] == "passed"
        for item in audit_results
    )

    review_required = sum(
        item["audit_status"] == "review_required"
        for item in audit_results
    )

    errors = sum(
        item["audit_status"] == "error"
        for item in audit_results
    )


    # ==============================================
    # 8.3 CALCULATE AGGREGATE EVIDENCE METRICS
    # ==============================================

    total_evidence_records = sum(
        item.get("evidence_record_count", 0)
        for item in audit_results
    )

    total_valid_quotes = sum(
        item.get("valid_evidence_quote_count", 0)
        for item in audit_results
    )

    total_invalid_quotes = sum(
        item.get("invalid_evidence_quote_count", 0)
        for item in audit_results
    )

    total_missing_quotes = sum(
        item.get("missing_evidence_quote_count", 0)
        for item in audit_results
    )

    total_complete_traceability = sum(
        item.get(
            "traceability_complete_record_count",
            0,
        )
        for item in audit_results
    )

    total_incomplete_traceability = sum(
        item.get(
            "traceability_incomplete_record_count",
            0,
        )
        for item in audit_results
    )

    total_optional_unavailable_records = sum(
        item.get(
            "records_with_unavailable_optional_identifiers",
            0,
        )
        for item in audit_results
    )


    # ==============================================
    # 8.4 BUILD FINAL AUDIT SUMMARY
    # ==============================================

    summary = {
        "week": 5,

        "day": 5,

        "audit_name": (
            "Structured Extraction End-to-End "
            "Quality Audit"
        ),

        "evidence_text_basis": (
            "canonical_cleaned_document_text"
        ),

        "documents_checked": len(audit_results),

        "passed": passed,

        "review_required": review_required,

        "errors": errors,

        "evidence_summary": {
            "total_evidence_records": (
                total_evidence_records
            ),

            "valid_evidence_quotes": (
                total_valid_quotes
            ),

            "invalid_evidence_quotes": (
                total_invalid_quotes
            ),

            "missing_evidence_quotes": (
                total_missing_quotes
            ),

            "complete_required_traceability_records": (
                total_complete_traceability
            ),

            "incomplete_required_traceability_records": (
                total_incomplete_traceability
            ),

            "records_with_unavailable_optional_identifiers": (
                total_optional_unavailable_records
            ),
        },

        "overall_status": (
            "passed"
            if passed == len(audit_results)
            else "review_required"
        ),

        "documents": audit_results,
    }


    # ==============================================
    # 8.5 SAVE AUDIT REPORT
    # ==============================================

    output_path = (
        RESULTS_DIR
        / "week5_day5_quality_audit.json"
    )

    with output_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            ensure_ascii=False,
        )


    # ==============================================
    # 8.6 PRINT FINAL QUALITY AUDIT SUMMARY
    # ==============================================

    print("\n" + "=" * 75)

    print(
        "WEEK 5 DAY 5 QUALITY AUDIT SUMMARY"
    )

    print("=" * 75)

    print(
        f"Documents checked:          "
        f"{len(audit_results)}"
    )

    print(
        f"Passed:                     "
        f"{passed}"
    )

    print(
        f"Review required:            "
        f"{review_required}"
    )

    print(
        f"Errors:                     "
        f"{errors}"
    )

    print(
        f"Total evidence records:     "
        f"{total_evidence_records}"
    )

    print(
        f"Valid evidence quotes:      "
        f"{total_valid_quotes}"
    )

    print(
        f"Invalid evidence quotes:    "
        f"{total_invalid_quotes}"
    )

    print(
        f"Missing evidence quotes:    "
        f"{total_missing_quotes}"
    )

    print(
        f"Complete required IDs:      "
        f"{total_complete_traceability}"
    )

    print(
        f"Incomplete required IDs:    "
        f"{total_incomplete_traceability}"
    )

    print(
        f"Optional IDs unavailable:   "
        f"{total_optional_unavailable_records}"
        " record(s)"
    )

    print(
        f"Overall status:             "
        f"{summary['overall_status']}"
    )

    print(
        f"Audit report:               "
        f"{output_path}"
    )

    print("=" * 75)


# ==================================================
# 9. SCRIPT ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()