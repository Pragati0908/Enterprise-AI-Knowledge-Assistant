
import argparse
import json
import sys
from pathlib import Path


# =====================================================
# 1. PROJECT PATHS
# =====================================================

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


QUESTIONS_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week4_evaluation_questions.jsonl"
)

JUDGEMENTS_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week4_relevance_judgements.jsonl"
)


# =====================================================
# 2. READ JSONL FILES
# =====================================================

def read_jsonl(path):
    """
    Read a JSONL file and return a list of dictionaries.
    Supports UTF-8 files with or without BOM.
    """

    if not path.exists():
        raise FileNotFoundError(
            f"Required file not found: {path}"
        )

    records = []

    with path.open("r", encoding="utf-8-sig") as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            try:
                record = json.loads(line)

            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON in {path.name}, "
                    f"line {line_number}: {exc}"
                ) from exc

            if not isinstance(record, dict):
                raise ValueError(
                    f"{path.name}, line {line_number}: "
                    "Each JSONL record must be an object."
                )

            records.append(record)

    return records


# =====================================================
# 3. LOAD EXISTING METADATA
# =====================================================

def load_metadata():
    """
    Load existing metadata through MetadataStore.

    This operation is read-only.
    It does not modify FAISS or metadata.json.
    """

    from app.services.metadata_store import MetadataStore

    store = MetadataStore()
    records = store.get_all()

    if not isinstance(records, list):
        raise TypeError(
            "MetadataStore.get_all() did not return a list."
        )

    return records


# =====================================================
# 4. NORMALIZATION HELPERS
# =====================================================

def normalise(value):
    """
    Convert a value to a normalized string.
    """

    return str(value or "").strip().casefold()


def normalise_chunk_id(value):
    """
    Normalize numeric or string chunk IDs.

    Examples:
        1   -> "1"
        "1" -> "1"
    """

    if value is None:
        return ""

    return str(value).strip()


def normalise_source(value):
    """
    Normalize source paths for consistent comparison.
    """

    if value is None:
        return ""

    source = str(value).strip()

    source = source.replace("\\", "/")

    return source.casefold()


# =====================================================
# 5. DOCUMENT MATCHING
# =====================================================

def document_matches(expected, actual_record):
    """
    Check whether an expected document identifier
    appears in the actual document/source metadata.
    """

    actual = " ".join([
        str(actual_record.get("document") or ""),
        str(actual_record.get("source") or ""),
    ]).casefold()

    expected = normalise(expected)

    return bool(expected) and expected in actual


# =====================================================
# 6. COMPOSITE PASSAGE IDENTITY
# =====================================================

def get_metadata_passage_identity(record):
    """
    Generate a unique passage identity using:

        normalized source + chunk_id

    chunk_id alone is NOT globally unique because
    different documents can reuse the same chunk IDs.
    """

    source = (
        record.get("source")
        or record.get("document")
    )

    chunk_id = normalise_chunk_id(
        record.get("chunk_id")
    )

    source = normalise_source(source)

    if not source or not chunk_id:
        return None

    return source, chunk_id


def get_judgement_passage_identity(passage):
    """
    Generate passage identity from a judgement record.

    The judgement must contain:
        source
        chunk_id
    """

    source = normalise_source(
        passage.get("source")
    )

    chunk_id = normalise_chunk_id(
        passage.get("chunk_id")
    )

    if not source or not chunk_id:
        return None

    return source, chunk_id


# =====================================================
# 7. MAIN VALIDATION
# =====================================================

def validate(require_reviewed=False):

    questions = read_jsonl(QUESTIONS_PATH)

    judgements = read_jsonl(JUDGEMENTS_PATH)

    metadata_records = load_metadata()

    errors = []

    warnings = []

    # -------------------------------------------------
    # 7.1 VALIDATE QUESTION RECORDS
    # -------------------------------------------------

    question_ids = [
        item.get("query_id")
        for item in questions
    ]

    if not questions:
        errors.append(
            "The Week 4 question dataset is empty."
        )

    if not all(
        isinstance(item, str) and item.strip()
        for item in question_ids
    ):
        errors.append(
            "Every question must have a non-empty "
            "string query_id."
        )

    valid_question_ids = [
        item for item in question_ids
        if isinstance(item, str) and item.strip()
    ]

    if len(valid_question_ids) != len(set(valid_question_ids)):
        errors.append(
            "Duplicate query_id found in the question dataset."
        )

    for index, question in enumerate(questions, start=1):

        if (
            not isinstance(question.get("query"), str)
            or not question["query"].strip()
        ):
            errors.append(
                f"Question record {index} has an empty query."
            )

        expected = question.get("expected_documents")

        if (
            not isinstance(expected, list)
            or not expected
            or not all(
                isinstance(item, str) and item.strip()
                for item in expected
            )
        ):
            errors.append(
                f"Question {question.get('query_id')} "
                "must have a non-empty expected_documents "
                "list containing document identifiers."
            )

    # -------------------------------------------------
    # 7.2 VALIDATE JUDGEMENT RECORD IDENTIFIERS
    # -------------------------------------------------

    judgement_ids = [
        item.get("query_id")
        for item in judgements
    ]

    valid_judgement_ids = [
        item for item in judgement_ids
        if isinstance(item, str) and item.strip()
    ]

    if len(valid_judgement_ids) != len(set(valid_judgement_ids)):
        errors.append(
            "Duplicate query_id found in the judgement dataset."
        )

    question_id_set = set(valid_question_ids)

    judgement_id_set = set(valid_judgement_ids)

    missing_judgements = (
        question_id_set - judgement_id_set
    )

    unknown_judgements = (
        judgement_id_set - question_id_set
    )

    if missing_judgements:
        errors.append(
            "Questions without judgement records: "
            + ", ".join(sorted(missing_judgements))
        )

    if unknown_judgements:
        errors.append(
            "Judgements reference unknown questions: "
            + ", ".join(sorted(unknown_judgements))
        )

    # -------------------------------------------------
    # 7.3 BUILD COMPOSITE METADATA LOOKUP
    # -------------------------------------------------

    metadata_by_passage_id = {}

    metadata_chunk_ids = set()

    duplicate_passage_ids = []

    missing_metadata_identity = 0

    for record in metadata_records:

        if not isinstance(record, dict):
            errors.append(
                "Metadata contains a record that is not a dictionary."
            )
            continue

        chunk_id = normalise_chunk_id(
            record.get("chunk_id")
        )

        if chunk_id:
            metadata_chunk_ids.add(chunk_id)

        passage_id = get_metadata_passage_identity(record)

        if passage_id is None:

            missing_metadata_identity += 1

            errors.append(
                "Metadata record has missing source/document "
                "or chunk_id: "
                f"vector_id={record.get('vector_id')}"
            )

            continue

        if passage_id in metadata_by_passage_id:

            duplicate_passage_ids.append(passage_id)

            errors.append(
                "Duplicate passage identity in metadata: "
                f"source={passage_id[0]}, "
                f"chunk_id={passage_id[1]}"
            )

        else:

            metadata_by_passage_id[passage_id] = record

    # -------------------------------------------------
    # 7.4 PREPARE QUESTION LOOKUP
    # -------------------------------------------------

    questions_by_id = {
        item.get("query_id"): item
        for item in questions
        if isinstance(item.get("query_id"), str)
    }

    # -------------------------------------------------
    # 7.5 VALIDATE RELEVANCE JUDGEMENTS
    # -------------------------------------------------

    reviewed_count = 0

    pending_count = 0

    reviewed_passage_count = 0

    judged_passage_count = 0

    for judgement in judgements:

        query_id = judgement.get("query_id")

        status = judgement.get("review_status")

        passages = judgement.get("relevant_passages")

        # ---------------------------------------------
        # Validate review status
        # ---------------------------------------------

        if status not in ("pending", "reviewed"):

            errors.append(
                f"{query_id}: review_status must be "
                "'pending' or 'reviewed'."
            )

            continue

        # ---------------------------------------------
        # Validate passage list
        # ---------------------------------------------

        if not isinstance(passages, list):

            errors.append(
                f"{query_id}: relevant_passages must be a list."
            )

            continue

        # ---------------------------------------------
        # Count pending and reviewed questions
        # ---------------------------------------------

        if status == "pending":

            pending_count += 1

            if passages:

                warnings.append(
                    f"{query_id}: pending record contains passages. "
                    "Review them before changing status to reviewed."
                )

        elif status == "reviewed":

            reviewed_count += 1

            if not passages:

                errors.append(
                    f"{query_id}: reviewed record has no "
                    "relevant passages."
                )

        # ---------------------------------------------
        # Find corresponding question
        # ---------------------------------------------

        question = questions_by_id.get(query_id)

        if question is None:
            continue

        expected_documents = question.get(
            "expected_documents",
            []
        )

        if not isinstance(expected_documents, list):
            expected_documents = []

        seen_passage_ids = set()

        # ---------------------------------------------
        # Validate each judged passage
        # ---------------------------------------------

        for passage in passages:

            if not isinstance(passage, dict):

                errors.append(
                    f"{query_id}: each passage must be "
                    "a JSON object."
                )

                continue

            judged_passage_count += 1

            # -----------------------------------------
            # Validate chunk ID and source
            # -----------------------------------------

            chunk_id = normalise_chunk_id(
                passage.get("chunk_id")
            )

            source = passage.get("source")

            if not chunk_id:

                errors.append(
                    f"{query_id}: passage has no valid chunk_id."
                )

                continue

            if not isinstance(source, str) or not source.strip():

                errors.append(
                    f"{query_id}: passage {chunk_id} "
                    "has no valid source."
                )

                continue

            passage_id = get_judgement_passage_identity(
                passage
            )

            if passage_id is None:

                errors.append(
                    f"{query_id}: invalid passage identity "
                    f"for chunk {chunk_id}."
                )

                continue

            # -----------------------------------------
            # Check duplicate passage within question
            # -----------------------------------------

            if passage_id in seen_passage_ids:

                errors.append(
                    f"{query_id}: duplicate passage reference "
                    f"for source={source}, chunk_id={chunk_id}."
                )

                continue

            seen_passage_ids.add(passage_id)

            # -----------------------------------------
            # Validate relevance grade
            # -----------------------------------------

            grade = passage.get(
                "relevance_grade",
                passage.get("relevance")
            )

            if (
                isinstance(grade, bool)
                or not isinstance(grade, int)
                or grade not in (1, 2, 3)
            ):

                errors.append(
                    f"{query_id}: invalid relevance grade "
                    f"for chunk {chunk_id}. "
                    "Use relevance_grade 1, 2 or 3."
                )

            # -----------------------------------------
            # Find exact source + chunk ID
            # -----------------------------------------

            actual_record = metadata_by_passage_id.get(
                passage_id
            )

            if actual_record is None:

                errors.append(
                    f"{query_id}: passage not found in current "
                    f"metadata: source={source}, "
                    f"chunk_id={chunk_id}."
                )

                continue

            reviewed_passage_count += 1

            # -----------------------------------------
            # Validate optional declared document
            # -----------------------------------------

            declared_document = passage.get("document")

            if declared_document:

                if not document_matches(
                    declared_document,
                    actual_record
                ):

                    errors.append(
                        f"{query_id}: declared document "
                        f"'{declared_document}' does not match "
                        f"metadata for chunk {chunk_id}."
                    )

            # -----------------------------------------
            # Check expected documents
            # -----------------------------------------

            if expected_documents:

                matches_expected = any(
                    document_matches(
                        expected,
                        actual_record
                    )
                    for expected in expected_documents
                )

                if not matches_expected:

                    warnings.append(
                        f"{query_id}: chunk {chunk_id} from "
                        f"{source} is not listed in "
                        "expected_documents. Check whether "
                        "the expected sources or judgement "
                        "need correction."
                    )

    # -------------------------------------------------
    # 7.6 FINAL REPORT
    # -------------------------------------------------

    print(
        "\n========== WEEK 4 DATASET VALIDATION =========="
    )

    print("Questions:", len(questions))

    print("Judgement records:", len(judgements))

    print("Metadata records:", len(metadata_records))

    print(
        "Unique metadata chunk IDs:",
        len(metadata_chunk_ids)
    )

    print(
        "Unique metadata passage identities:",
        len(metadata_by_passage_id)
    )

    print(
        "Duplicate metadata passage identities:",
        len(duplicate_passage_ids)
    )

    print(
        "Metadata records missing passage identity:",
        missing_metadata_identity
    )

    print("Reviewed questions:", reviewed_count)

    print("Pending questions:", pending_count)

    print(
        "Judged passage references:",
        judged_passage_count
    )

    print(
        "Valid metadata passage references:",
        reviewed_passage_count
    )

    # ---------------------------------------------
    # Warnings
    # ---------------------------------------------

    if warnings:

        print("\nWARNINGS:")

        for warning in warnings:
            print("WARNING:", warning)

    # ---------------------------------------------
    # Require reviewed judgements
    # ---------------------------------------------

    if require_reviewed and pending_count:

        errors.append(
            f"{pending_count} judgement records "
            "are still pending."
        )

    # ---------------------------------------------
    # Errors
    # ---------------------------------------------

    if errors:

        print("\nERRORS:")

        for error in errors:
            print("ERROR:", error)

        print("\nDataset validation: FAILED")

        return 1

    # ---------------------------------------------
    # Final status
    # ---------------------------------------------

    if pending_count:

        print(
            "\nDataset structure: VALID"
            "\nPassage-level ground truth: NOT COMPLETE"
        )

    else:

        print(
            "\nDataset validation: PASSED"
            "\nAll judgement records are reviewed."
        )

    return 0


# =====================================================
# 8. COMMAND-LINE EXECUTION
# =====================================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description=(
            "Validate the Week 4 evaluation dataset "
            "using document-scoped passage identities."
        )
    )

    parser.add_argument(
        "--require-reviewed",
        action="store_true",
        help=(
            "Fail if any relevance judgement "
            "is still pending."
        ),
    )

    args = parser.parse_args()

    raise SystemExit(
        validate(
            require_reviewed=args.require_reviewed
        )
    )
