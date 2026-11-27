
import sys
import json
from pathlib import Path
from datetime import date

import faiss


# --------------------------------------------------
# 1. PYTHON IMPORT PATH
# --------------------------------------------------

# File location:
# backend/scripts/run_week3_semantic_baseline.py

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


from app.services.retriever import Retriever
from app.services.metadata_store import MetadataStore

from app.services.advanced_rag.retrieval_adapter import (
    SemanticRetrievalAdapter,
)

from app.services.advanced_rag.retrieval_metrics import (
    RetrievalMetrics,
)


# --------------------------------------------------
# 2. PROJECT PATHS AND CONFIGURATION
# --------------------------------------------------

DATASET_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "baseline_questions.jsonl"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week3_baseline.json"
)

FAISS_PATH = (
    BACKEND_ROOT
    / "vector_db"
    / "faiss.index"
)

TOP_K = 5

EXPECTED_DIMENSION = 384


# --------------------------------------------------
# 3. LOAD AND VALIDATE DATASET
# --------------------------------------------------

def load_dataset():

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {DATASET_PATH}"
        )

    questions = []

    # utf-8-sig automatically handles a UTF-8 BOM.
    with DATASET_PATH.open(
        "r",
        encoding="utf-8-sig"
    ) as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            try:
                question = json.loads(line)

            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON at dataset line {line_number}: {exc}"
                ) from exc

            if not isinstance(question, dict):
                raise ValueError(
                    f"Dataset line {line_number} must contain a JSON object."
                )

            required_fields = [
                "id",
                "question",
                "source_documents"
            ]

            missing_fields = [
                field
                for field in required_fields
                if field not in question
            ]

            if missing_fields:
                raise ValueError(
                    f"Dataset line {line_number} is missing fields: "
                    + ", ".join(missing_fields)
                )

            if not isinstance(question["source_documents"], list):
                raise ValueError(
                    f"source_documents must be a list at line {line_number}."
                )

            questions.append(question)

    if not questions:
        raise ValueError(
            "Evaluation dataset is empty."
        )

    question_ids = [
        question["id"]
        for question in questions
    ]

    if len(question_ids) != len(set(question_ids)):
        raise ValueError(
            "Duplicate question IDs found in evaluation dataset."
        )

    print(f"Dataset loaded successfully: {len(questions)} questions")

    return questions


# --------------------------------------------------
# 4. VALIDATE ACTIVE VECTOR DATABASE
# --------------------------------------------------

def validate_vector_database(metadata_store):

    if not FAISS_PATH.exists():
        raise FileNotFoundError(
            f"FAISS index not found: {FAISS_PATH}"
        )

    # Read-only validation of the existing index.
    index = faiss.read_index(str(FAISS_PATH))

    metadata = metadata_store.get_all()

    if index.d != EXPECTED_DIMENSION:
        raise ValueError(
            f"Unexpected FAISS dimension: {index.d}. "
            f"Expected: {EXPECTED_DIMENSION}"
        )

    if index.ntotal != len(metadata):
        raise ValueError(
            f"FAISS and metadata counts do not match. "
            f"FAISS: {index.ntotal}, Metadata: {len(metadata)}"
        )

    if not all(
        record.get("vector_id") == i
        for i, record in enumerate(metadata)
    ):
        raise ValueError(
            "Metadata vector IDs are not sequential."
        )

    print("\nVector database validation successful.")
    print(f"FAISS vectors : {index.ntotal}")
    print(f"Metadata      : {len(metadata)}")
    print(f"Dimensions    : {index.d}")

    return metadata


# --------------------------------------------------
# 5. RESOLVE EXPECTED RELEVANT CHUNKS
# --------------------------------------------------

def get_expected_chunk_ids(
    metadata,
    source_documents
):

    source_documents = set(source_documents)

    matching_records = [
        record
        for record in metadata
        if record.get("document") in source_documents
    ]

    found_documents = {
        record.get("document")
        for record in matching_records
    }

    missing_documents = (
        source_documents - found_documents
    )

    if missing_documents:
        raise ValueError(
            "Source documents are not indexed: "
            + ", ".join(sorted(missing_documents))
        )

    chunk_ids = list(
        dict.fromkeys(
            str(record["chunk_id"])
            for record in matching_records
            if record.get("chunk_id") is not None
        )
    )

    if not chunk_ids:
        raise ValueError(
            "No expected chunk IDs found."
        )

    return chunk_ids


# --------------------------------------------------
# 6. RUN SEMANTIC BASELINE
# --------------------------------------------------

def run_baseline():

    print("=" * 65)
    print("WEEK 3 - SEMANTIC RETRIEVAL BASELINE")
    print("=" * 65)

    print(f"\nProject root: {PROJECT_ROOT}")
    print(f"Dataset     : {DATASET_PATH}")
    print(f"Top K       : {TOP_K}")

    questions = load_dataset()

    # MetadataStore uses the existing metadata file.
    # Run this script from the backend directory.
    metadata_store = MetadataStore()

    metadata = validate_vector_database(
        metadata_store
    )

    # Use the existing semantic Retriever.
    # No new FAISS index or embedding model is created here.

    existing_retriever = Retriever(
        metadata_store=metadata_store
    )

    adapter = SemanticRetrievalAdapter(
        search_function=existing_retriever.retrieve
    )

    query_results = []

    precision_scores = []
    recall_scores = []
    mrr_scores = []

    # --------------------------------------------------
    # 7. EVALUATE EACH QUESTION
    # --------------------------------------------------

    for question in questions:

        question_id = question["id"]

        query = question["question"]

        source_documents = question["source_documents"]

        if not isinstance(query, str) or not query.strip():
            raise ValueError(
                f"Question {question_id} has an empty question."
            )

        print("\n" + "-" * 65)
        print(f"Evaluating: {question_id}")
        print(f"Question: {query}")

        expected_chunk_ids = get_expected_chunk_ids(
            metadata,
            source_documents
        )

        retrieved_results = adapter.search(
            query=query,
            top_k=TOP_K
        )

        retrieved_chunk_ids = [
            str(result["chunk_id"])
            for result in retrieved_results
            if result.get("chunk_id") is not None
        ]

        precision = RetrievalMetrics.precision_at_k(
            retrieved_results,
            expected_chunk_ids,
            k=TOP_K
        )

        recall = RetrievalMetrics.recall_at_k(
            retrieved_results,
            expected_chunk_ids,
            k=TOP_K
        )

        mrr = RetrievalMetrics.mrr(
            retrieved_results,
            expected_chunk_ids
        )

        precision_scores.append(precision)
        recall_scores.append(recall)
        mrr_scores.append(mrr)

        query_record = {
            "id": question_id,
            "category": question.get("category"),
            "question": query,
            "source_documents": source_documents,
            "expected_chunk_ids": expected_chunk_ids,
            "retrieved_chunk_ids": retrieved_chunk_ids,

            "retrieved_results": [
                {
                    "chunk_id": str(result["chunk_id"]),
                    "document": result.get("document"),
                    "page": result.get("page"),
                    "distance": result.get("distance")
                }
                for result in retrieved_results
                if result.get("chunk_id") is not None
            ],

            "precision_at_5": precision,
            "recall_at_5": recall,
            "mrr": mrr
        }

        query_results.append(query_record)

        print(
            f"Expected chunks : {len(expected_chunk_ids)}"
        )

        print(
            f"Retrieved chunks: {len(retrieved_results)}"
        )

        print(
            f"Precision@5     : {precision:.4f}"
        )

        print(
            f"Recall@5        : {recall:.4f}"
        )

        print(
            f"MRR             : {mrr:.4f}"
        )

    # --------------------------------------------------
    # 8. AGGREGATE METRICS
    # --------------------------------------------------

    total_questions = len(query_results)

    if total_questions == 0:
        raise ValueError(
            "No questions were evaluated."
        )

    average_precision = (
        sum(precision_scores) / total_questions
    )

    average_recall = (
        sum(recall_scores) / total_questions
    )

    average_mrr = (
        sum(mrr_scores) / total_questions
    )

    # --------------------------------------------------
    # 9. SAVE BASELINE RESULTS
    # --------------------------------------------------

    output = {
        "week": 3,

        "retrieval_method": "existing_semantic",

        "evaluation_date": date.today().isoformat(),

        "top_k": TOP_K,

        "relevance_granularity": (
            "document_level_chunk_approximation"
        ),

        "total_questions": total_questions,

        "vector_database": {
            "faiss_vectors": len(metadata),
            "embedding_dimension": EXPECTED_DIMENSION
        },

        "metrics": {
            "precision_at_5": average_precision,
            "recall_at_5": average_recall,
            "mrr": average_mrr
        },

        "queries": query_results,

        "notes": (
            "Measured using existing FAISS semantic retrieval. "
            "Relevant passages are approximated using source "
            "document membership. These are document-level "
            "chunk relevance metrics, not manually verified "
            "passage-level relevance metrics."
        )
    }

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_PATH.write_text(
        json.dumps(
            output,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    # --------------------------------------------------
    # 10. DISPLAY FINAL RESULTS
    # --------------------------------------------------

    print("\n" + "=" * 65)
    print("SEMANTIC BASELINE COMPLETED")
    print("=" * 65)

    print(f"Total questions        : {total_questions}")

    print(
        f"Average Precision@5   : {average_precision:.4f}"
    )

    print(
        f"Average Recall@5      : {average_recall:.4f}"
    )

    print(
        f"Mean Reciprocal Rank   : {average_mrr:.4f}"
    )

    print(f"\nResults saved to:\n{OUTPUT_PATH}")

    print("\nExisting FAISS index and metadata were not modified.")


# --------------------------------------------------
# 11. EXECUTION
# --------------------------------------------------

if __name__ == "__main__":
    run_baseline()
