
import json
import logging
import sys

from datetime import datetime, timezone
from pathlib import Path

# ============================================================
# 1. PROJECT PATHS AND IMPORTS
# ============================================================

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.retriever import Retriever
from app.services.hybrid_retriever import HybridRetriever

from app.services.advanced_rag.reranking_service import (
    RerankingService,
)

from app.services.advanced_rag.evaluation_metrics import (
    make_passage_id,
    evaluate_query,
)


# ============================================================
# 2. LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ============================================================
# 3. INPUT AND OUTPUT PATHS
# ============================================================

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

RESULTS_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
)

RUNS_PATH = (
    RESULTS_DIR
    / "week4_retrieval_runs.jsonl"
)

METRICS_PATH = (
    RESULTS_DIR
    / "week4_metrics.json"
)


# ============================================================
# 4. EVALUATION CONFIGURATION
# ============================================================

TOP_K = 5

DENSE_CANDIDATES = 20
LEXICAL_CANDIDATES = 20

MAX_FUSED_CANDIDATES = 30
MAX_RERANKED_CANDIDATES = 30

RRF_K = 60

RERANK_MODEL = (
    "cross-encoder/ms-marco-MiniLM-L-6-v2"
)


# ============================================================
# 5. FILE READING AND WRITING
# ============================================================

def read_jsonl(path):
    """
    Read JSON Lines file.

    UTF-8-SIG supports files with or without a BOM.
    """

    if not path.exists():
        raise FileNotFoundError(
            f"Required input file not found: {path}"
        )

    records = []

    with path.open(
        "r",
        encoding="utf-8-sig",
    ) as file:

        for line_number, line in enumerate(
            file,
            start=1,
        ):

            if not line.strip():
                continue

            try:
                records.append(json.loads(line))

            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON in {path}, "
                    f"line {line_number}: {exc}"
                ) from exc

    return records


def write_jsonl(path, records):
    """
    Write one JSON object per line.
    """

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        encoding="utf-8",
    ) as file:

        for record in records:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                    default=str,
                )
                + "\n"
            )


def write_json(path, data):
    """
    Write formatted JSON output.
    """

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )


# ============================================================
# 6. VALIDATE QUESTIONS AND REVIEWED JUDGEMENTS
# ============================================================

def load_and_validate_dataset():

    questions = read_jsonl(QUESTIONS_PATH)
    judgements = read_jsonl(JUDGEMENTS_PATH)

    if not questions:
        raise ValueError(
            "The evaluation question dataset is empty."
        )

    question_map = {}

    for question in questions:

        query_id = question.get("query_id")
        query_text = question.get("query")

        if not query_id or not query_text:
            raise ValueError(
                "Every question must contain query_id and query."
            )

        if query_id in question_map:
            raise ValueError(
                f"Duplicate question ID: {query_id}"
            )

        question_map[query_id] = question

    judgement_map = {}

    for judgement in judgements:

        query_id = judgement.get("query_id")

        if not query_id:
            raise ValueError(
                "A judgement record is missing query_id."
            )

        if query_id in judgement_map:
            raise ValueError(
                f"Duplicate judgement record: {query_id}"
            )

        if judgement.get("review_status") != "reviewed":
            raise ValueError(
                f"Unreviewed judgement found: {query_id}"
            )

        if not isinstance(
            judgement.get("relevant_passages"),
            list,
        ):
            raise ValueError(
                f"Invalid relevant_passages for {query_id}"
            )

        judgement_map[query_id] = judgement

    missing_judgements = (
        set(question_map) - set(judgement_map)
    )

    unknown_judgements = (
        set(judgement_map) - set(question_map)
    )

    if missing_judgements:
        raise ValueError(
            "Questions missing judgement records: "
            f"{sorted(missing_judgements)}"
        )

    if unknown_judgements:
        raise ValueError(
            "Judgements refer to unknown questions: "
            f"{sorted(unknown_judgements)}"
        )

    # Validate passage-level ground truth.
    for query_id, judgement in judgement_map.items():

        for passage in judgement["relevant_passages"]:

            source = passage.get("source")
            chunk_id = passage.get("chunk_id")
            grade = passage.get("relevance_grade")

            if not source or chunk_id is None:
                raise ValueError(
                    f"Missing source/chunk_id in {query_id}"
                )

            if (
                isinstance(grade, bool)
                or not isinstance(grade, int)
                or grade < 1
                or grade > 3
            ):
                raise ValueError(
                    f"Invalid relevance grade in {query_id}: "
                    f"{grade}"
                )

    logger.info(
        "Dataset validation successful: %d questions, "
        "%d reviewed judgement records.",
        len(question_map),
        len(judgement_map),
    )

    return question_map, judgement_map


# ============================================================
# 7. PREPARE RELEVANCE INFORMATION FOR ONE QUESTION
# ============================================================

def prepare_ground_truth(judgement):

    relevant_passages = set()
    relevance_grades = {}

    for passage in judgement["relevant_passages"]:

        passage_id = make_passage_id(
            source=passage["source"],
            chunk_id=passage["chunk_id"],
        )

        relevant_passages.add(passage_id)

        relevance_grades[passage_id] = (
            passage["relevance_grade"]
        )

    return relevant_passages, relevance_grades


# ============================================================
# 8. NORMALIZE RETRIEVAL RESULT METADATA
# ============================================================

def normalize_results(results):
    """
    Ensure the fields needed by evaluation_metrics.py
    are present.

    Preserve all original metadata.
    """

    normalized = []

    if not isinstance(results, list):
        raise TypeError(
            "Retriever output must be a list."
        )

    for result in results:

        if not isinstance(result, dict):
            raise ValueError(
                "Retriever returned a non-dictionary result."
            )

        item = dict(result)

        # Source is required by make_passage_id()
        # and source_accuracy_at_k().
        source = (
            item.get("source")
            or item.get("document")
        )

        if not isinstance(source, str) or not source.strip():
            raise ValueError(
                "Retrieved passage has no usable source metadata. "
                f"Result: {item}"
            )

        item["source"] = source

        if item.get("chunk_id") is None:
            raise ValueError(
                "Retrieved passage has no chunk_id. "
                f"Result: {item}"
            )

        normalized.append(item)

    return normalized


# ============================================================
# 9. CONVERT RETRIEVED RESULTS INTO OUTPUT RECORDS
# ============================================================

def serialize_results(results):

    serialized = []

    for rank, result in enumerate(
        results,
        start=1,
    ):

        serialized.append(
            {
                "rank": rank,
                "vector_id": result.get("vector_id"),
                "chunk_id": result.get("chunk_id"),
                "document": result.get("document"),
                "source": result.get("source"),
                "page": result.get("page"),
                "text": result.get("text"),
                "distance": result.get("distance"),
                "rrf_score": result.get("rrf_score"),
                "dense_rank": result.get("dense_rank"),
                "lexical_rank": result.get("lexical_rank"),
                "bm25_score": result.get("bm25_score"),
                "rerank_score": result.get("rerank_score"),
                "cross_encoder_score": result.get(
                    "cross_encoder_score"
                ),
                "retrieval_methods": result.get(
                    "retrieval_methods"
                ),
                "start_index": result.get("start_index"),
                "end_index": result.get("end_index"),
                "chunk_length": result.get("chunk_length"),
                "citation": result.get("citation"),
            }
        )

    return serialized


# ============================================================
# 10. CALCULATE METRICS FOR ONE METHOD AND ONE QUESTION
# ============================================================

def calculate_query_metrics(
    results,
    judgement,
    expected_documents,
):

    relevant_passages, relevance_grades = (
        prepare_ground_truth(judgement)
    )

    return evaluate_query(
        retrieved_results=results,
        relevant_passages=relevant_passages,
        relevance_grades=relevance_grades,
        expected_documents=set(expected_documents),
        k=TOP_K,
    )


# ============================================================
# 11. AGGREGATE METRICS ACROSS QUERIES
# ============================================================

def calculate_aggregate_metrics(query_records):

    metric_names = [
        "precision_at_k",
        "recall_at_k",
        "reciprocal_rank",
        "ndcg_at_k",
        "graded_context_relevance_at_k",
        "source_accuracy_at_k",
    ]

    if not query_records:
        return {
            metric: 0.0
            for metric in metric_names
        }

    aggregate = {}

    for metric in metric_names:

        values = [
            record["metrics"][metric]
            for record in query_records
        ]

        aggregate[metric] = (
            sum(values) / len(values)
        )

    # Give MRR an explicit name in the report.
    aggregate["mrr"] = aggregate.pop(
        "reciprocal_rank"
    )

    return aggregate


# ============================================================
# 12. BUILD ONE EVALUATION RECORD
# ============================================================

def build_evaluation_record(
    query_id,
    query_text,
    category,
    method,
    results,
    retrieval_status,
    dense_status,
    lexical_status,
    rerank_status,
    metrics,
):

    return {
        "query_id": query_id,
        "query": query_text,
        "category": category,
        "method": method,
        "retrieval_status": retrieval_status,
        "dense_status": dense_status,
        "lexical_status": lexical_status,
        "rerank_status": rerank_status,
        "candidate_count": len(results),
        "evaluation_top_k": TOP_K,
        "retrieved_results": serialize_results(results),
        "metrics": metrics,
    }


# ============================================================
# 13. MAIN EVALUATION
# ============================================================

def main():

    logger.info("Starting Week 4 Day 3 evaluation.")

    # --------------------------------------------------------
    # 13.1 Load and validate dataset
    # --------------------------------------------------------

    question_map, judgement_map = (
        load_and_validate_dataset()
    )

    # --------------------------------------------------------
    # 13.2 Initialize existing retrievers
    # --------------------------------------------------------

    # Run this script from the backend directory.
    # This preserves the existing relative MetadataStore path.

    semantic_retriever = Retriever()

    hybrid_retriever = HybridRetriever(
        dense_retriever=semantic_retriever,
        metadata_store=semantic_retriever.metadata_store,
        rrf_k=RRF_K,
    )

    reranking_service = RerankingService(
        model_name=RERANK_MODEL,
        max_candidates=MAX_RERANKED_CANDIDATES,
        enabled=True,
    )

    logger.info("Retrievers initialized.")

    # --------------------------------------------------------
    # 13.3 Prepare output collections
    # --------------------------------------------------------

    run_records = []

    query_metrics = {
        "existing_semantic": [],
        "hybrid_rrf": [],
        "hybrid_rrf_reranked": [],
    }

    # --------------------------------------------------------
    # 13.4 Process all evaluation questions
    # --------------------------------------------------------

    for query_id, question in question_map.items():

        query_text = question["query"]
        category = question.get("category")
        expected_documents = question.get(
            "expected_documents",
            [],
        )

        judgement = judgement_map[query_id]

        logger.info(
            "Evaluating %s: %s",
            query_id,
            query_text,
        )

        # ====================================================
        # METHOD 1: EXISTING SEMANTIC RETRIEVAL
        # ====================================================

        semantic_results = semantic_retriever.retrieve(
            query=query_text,
            top_k=TOP_K,
        )

        semantic_results = normalize_results(
            semantic_results
        )

        semantic_metrics = calculate_query_metrics(
            results=semantic_results,
            judgement=judgement,
            expected_documents=expected_documents,
        )

        semantic_record = build_evaluation_record(
            query_id=query_id,
            query_text=query_text,
            category=category,
            method="existing_semantic",
            results=semantic_results,
            retrieval_status=(
                "success" if semantic_results else "empty"
            ),
            dense_status=(
                "success" if semantic_results else "empty"
            ),
            lexical_status="not_used",
            rerank_status="not_run",
            metrics=semantic_metrics,
        )

        run_records.append(semantic_record)

        query_metrics["existing_semantic"].append(
            {
                "query_id": query_id,
                "metrics": semantic_metrics,
            }
        )

        # ====================================================
        # METHOD 2: PURE HYBRID RRF
        # ====================================================

        fused_response = (
            hybrid_retriever.retrieve_fused_with_status(
                query=query_text,
                top_k=MAX_FUSED_CANDIDATES,
                candidate_k=max(
                    DENSE_CANDIDATES,
                    LEXICAL_CANDIDATES,
                ),
            )
        )

        fused_candidates = normalize_results(
            fused_response["results"]
        )

        hybrid_metrics = calculate_query_metrics(
            results=fused_candidates,
            judgement=judgement,
            expected_documents=expected_documents,
        )

        hybrid_record = build_evaluation_record(
            query_id=query_id,
            query_text=query_text,
            category=category,
            method="hybrid_rrf",
            results=fused_candidates,
            retrieval_status=fused_response[
                "retrieval_status"
            ],
            dense_status=fused_response["dense_status"],
            lexical_status=fused_response["lexical_status"],
            rerank_status="not_run",
            metrics=hybrid_metrics,
        )

        run_records.append(hybrid_record)

        query_metrics["hybrid_rrf"].append(
            {
                "query_id": query_id,
                "metrics": hybrid_metrics,
            }
        )

        # ====================================================
        # METHOD 3: HYBRID RRF + CROSS-ENCODER
        # ====================================================

        reranked_results, rerank_status = (
            reranking_service.rerank_with_status(
                query=query_text,
                candidates=fused_candidates,
                top_k=TOP_K,
            )
        )

        reranked_results = normalize_results(
            reranked_results
        )

        reranked_metrics = calculate_query_metrics(
            results=reranked_results,
            judgement=judgement,
            expected_documents=expected_documents,
        )

        reranked_record = build_evaluation_record(
            query_id=query_id,
            query_text=query_text,
            category=category,
            method="hybrid_rrf_reranked",
            results=reranked_results,
            retrieval_status=fused_response[
                "retrieval_status"
            ],
            dense_status=fused_response["dense_status"],
            lexical_status=fused_response["lexical_status"],
            rerank_status=rerank_status,
            metrics=reranked_metrics,
        )

        run_records.append(reranked_record)

        query_metrics["hybrid_rrf_reranked"].append(
            {
                "query_id": query_id,
                "metrics": reranked_metrics,
            }
        )

        logger.info(
            "%s completed | semantic=%d | "
            "hybrid=%d | reranked=%d | rerank_status=%s",
            query_id,
            len(semantic_results),
            len(fused_candidates),
            len(reranked_results),
            rerank_status,
        )

    # --------------------------------------------------------
    # 13.5 Aggregate metrics for all three methods
    # --------------------------------------------------------

    aggregate_metrics = {}

    for method, records in query_metrics.items():

        aggregate_metrics[method] = (
            calculate_aggregate_metrics(records)
        )

    # --------------------------------------------------------
    # 13.6 Record reranking execution status
    # --------------------------------------------------------

    rerank_status_counts = {}

    for record in run_records:

        if record["method"] != "hybrid_rrf_reranked":
            continue

        status = record["rerank_status"]

        rerank_status_counts[status] = (
            rerank_status_counts.get(status, 0) + 1
        )

    reranking_fully_successful = (
        rerank_status_counts.get("success", 0)
        == len(question_map)
    )

    # --------------------------------------------------------
    # 13.7 Build metrics report
    # --------------------------------------------------------

    report = {
        "evaluation": "Week 4 Day 3",
        "generated_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "dataset": {
            "questions_file": str(QUESTIONS_PATH),
            "judgements_file": str(JUDGEMENTS_PATH),
            "question_count": len(question_map),
            "reviewed_judgement_count": len(judgement_map),
        },

        "configuration": {
            "top_k": TOP_K,
            "dense_candidates": DENSE_CANDIDATES,
            "lexical_candidates": LEXICAL_CANDIDATES,
            "max_fused_candidates": MAX_FUSED_CANDIDATES,
            "max_reranked_candidates": MAX_RERANKED_CANDIDATES,
            "rrf_k": RRF_K,
            "rerank_model": RERANK_MODEL,
        },

        "method_count": 3,
        "evaluation_run_count": len(run_records),

        "methods": aggregate_metrics,

        "per_query_metrics": query_metrics,

        "reranking": {
            "status_counts": rerank_status_counts,
            "all_queries_successfully_reranked": (
                reranking_fully_successful
            ),
        },

        "notes": [
            "Metrics are calculated against reviewed passage-level judgements.",
            "Precision@5 and graded context relevance use their implemented denominators.",
            "Source accuracy measures expected document identity, not passage relevance.",
            "The existing semantic retriever is evaluated without changing its behaviour.",
            "Pure hybrid RRF is evaluated before heuristic reranking.",
            "Cross-encoder reranking receives the same RRF-fused candidates.",
            "A fallback reranking status does not count as successful cross-encoder execution.",
            "Aggregate values are macro averages across the evaluated questions.",
        ],
    }

    # --------------------------------------------------------
    # 13.8 Save outputs
    # --------------------------------------------------------

    write_jsonl(
        RUNS_PATH,
        run_records,
    )

    write_json(
        METRICS_PATH,
        report,
    )

    # --------------------------------------------------------
    # 13.9 Print final summary
    # --------------------------------------------------------

    logger.info("=" * 65)
    logger.info("WEEK 4 DAY 3 EVALUATION COMPLETED")
    logger.info("=" * 65)

    logger.info(
        "Questions evaluated: %d",
        len(question_map),
    )

    logger.info(
        "Methods evaluated: %d",
        3,
    )

    logger.info(
        "Total evaluation records: %d",
        len(run_records),
    )

    logger.info(
        "Reranking status counts: %s",
        rerank_status_counts,
    )

    logger.info("Aggregate metrics:")

    for method, metrics in aggregate_metrics.items():

        logger.info("%s", method)

        for metric, value in metrics.items():

            logger.info(
                "  %s = %.4f",
                metric,
                value,
            )

    logger.info("Saved raw runs: %s", RUNS_PATH)
    logger.info("Saved metrics: %s", METRICS_PATH)

    if not reranking_fully_successful:

        logger.warning(
            "Cross-encoder reranking did not succeed "
            "for every query. Inspect rerank_status before "
            "claiming a complete three-method comparison."
        )


# ============================================================
# 14. SCRIPT ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
