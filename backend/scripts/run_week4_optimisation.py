
import json
import math
import sys
from pathlib import Path
from statistics import mean
from time import perf_counter


# =========================================================
# 1. PROJECT PATHS
# =========================================================

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent

sys.path.insert(0, str(BACKEND_DIR))

from app.services.retriever import Retriever
from app.services.hybrid_retriever import HybridRetriever
from app.services.advanced_rag.reranking_service import RerankingService

from app.services.advanced_rag.evaluation_metrics import (
    make_passage_id,
)


QUESTIONS_FILE = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week4_evaluation_questions.jsonl"
)

JUDGEMENTS_FILE = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week4_relevance_judgements.jsonl"
)

CONFIG_FILE = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week4_optimisation.json"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week4_optimisation_runs.jsonl"
)

RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


# =========================================================
# 2. JSON AND JSONL HELPERS
# =========================================================

def read_jsonl(path):
    records = []

    with path.open("r", encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):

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
    with path.open(
        "w",
        encoding="utf-8",
        newline="\n",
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
    with path.open("w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )


# =========================================================
# 3. LOAD AND VALIDATE EXPERIMENT CONFIGURATIONS
# =========================================================

REQUIRED_CONFIGURATION_FIELDS = [
    "dense_candidates",
    "lexical_candidates",
    "maximum_fused_candidates",
    "maximum_reranked_candidates",
    "final_passages",
    "rrf_k",
]


def load_experiments():
    if not CONFIG_FILE.exists():
        raise FileNotFoundError(
            f"Optimisation configuration not found: {CONFIG_FILE}"
        )

    optimisation = json.loads(
        CONFIG_FILE.read_text(encoding="utf-8-sig")
    )

    experiments = optimisation.get("experiments", [])

    if len(experiments) != 5:
        raise ValueError(
            f"Expected 5 experiments; found {len(experiments)}."
        )

    experiment_ids = set()

    for experiment in experiments:

        experiment_id = experiment.get("experiment_id")

        if not experiment_id:
            raise ValueError(
                "An experiment is missing experiment_id."
            )

        if experiment_id in experiment_ids:
            raise ValueError(
                f"Duplicate experiment ID: {experiment_id}"
            )

        experiment_ids.add(experiment_id)

        configuration = experiment.get("configuration")

        if not isinstance(configuration, dict):
            raise ValueError(
                f"Missing configuration for {experiment_id}."
            )

        for field in REQUIRED_CONFIGURATION_FIELDS:

            if field not in configuration:
                raise ValueError(
                    f"{experiment_id} is missing configuration "
                    f"field: {field}"
                )

            value = configuration[field]

            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value <= 0
            ):
                raise ValueError(
                    f"{experiment_id}: {field} must be "
                    f"a positive integer."
                )

        # The current HybridRetriever interface accepts
        # one shared candidate_k for dense and lexical retrieval.
        if (
            configuration["dense_candidates"]
            != configuration["lexical_candidates"]
        ):
            raise ValueError(
                f"{experiment_id}: dense_candidates and "
                "lexical_candidates must be equal because "
                "the current HybridRetriever uses one candidate_k."
            )

        if (
            configuration["maximum_reranked_candidates"]
            > configuration["maximum_fused_candidates"]
        ):
            raise ValueError(
                f"{experiment_id}: reranked candidate limit "
                "cannot exceed the fused candidate limit."
            )

        if (
            configuration["final_passages"]
            > configuration["maximum_reranked_candidates"]
        ):
            raise ValueError(
                f"{experiment_id}: final_passages cannot exceed "
                "maximum_reranked_candidates."
            )

    return optimisation, experiments


# =========================================================
# 4. LOAD AND VALIDATE EVALUATION DATA
# =========================================================

def load_evaluation_data():

    if not QUESTIONS_FILE.exists():
        raise FileNotFoundError(QUESTIONS_FILE)

    if not JUDGEMENTS_FILE.exists():
        raise FileNotFoundError(JUDGEMENTS_FILE)

    questions = read_jsonl(QUESTIONS_FILE)
    judgements = read_jsonl(JUDGEMENTS_FILE)

    if len(questions) != 10:
        raise ValueError(
            f"Expected 10 evaluation questions; "
            f"found {len(questions)}."
        )

    question_ids = [
        question["query_id"]
        for question in questions
    ]

    judgement_ids = [
        judgement["query_id"]
        for judgement in judgements
    ]

    if len(question_ids) != len(set(question_ids)):
        raise ValueError(
            "Duplicate query_id found in evaluation questions."
        )

    if len(judgement_ids) != len(set(judgement_ids)):
        raise ValueError(
            "Duplicate query_id found in relevance judgements."
        )

    if set(question_ids) != set(judgement_ids):
        raise ValueError(
            "Evaluation question IDs and judgement IDs do not match."
        )

    judgement_map = {
        judgement["query_id"]: judgement
        for judgement in judgements
    }

    for judgement in judgements:

        query_id = judgement["query_id"]

        if judgement.get("review_status") != "reviewed":
            raise ValueError(
                f"Judgement is not reviewed: {query_id}"
            )

        relevant_passages = judgement.get(
            "relevant_passages"
        )

        if not isinstance(relevant_passages, list):
            raise ValueError(
                f"Invalid relevant_passages for {query_id}."
            )

        if not relevant_passages:
            raise ValueError(
                f"No relevant passages for {query_id}."
            )

        for passage in relevant_passages:

            if not passage.get("source"):
                raise ValueError(
                    f"Missing source in judgement {query_id}."
                )

            if passage.get("chunk_id") is None:
                raise ValueError(
                    f"Missing chunk_id in judgement {query_id}."
                )

            grade = passage.get("relevance_grade")

            if (
                not isinstance(grade, int)
                or isinstance(grade, bool)
                or grade not in (1, 2, 3)
            ):
                raise ValueError(
                    f"Invalid relevance_grade in {query_id}: {grade}"
                )

    return questions, judgement_map


# =========================================================
# 5. NORMALISE RETRIEVAL RESULTS
# =========================================================

def normalize_results(results):

    normalized = []

    for item in results or []:

        if not isinstance(item, dict):
            continue

        result = dict(item)

        source = (
            result.get("source")
            or result.get("document")
        )

        if source is not None:
            result["source"] = source

        if result.get("chunk_id") is None:
            continue

        normalized.append(result)

    return normalized


# =========================================================
# 6. UNPACK RETRIEVAL AND RERANKING RESPONSES
# =========================================================

def unpack_retrieval_response(response):

    # Supports:
    # (results, status)

    if isinstance(response, tuple) and len(response) == 2:

        results, status = response

        return (
            results or [],
            status,
        )

    # Supports dictionary responses:
    # {"results": [...], "status": {...}}
    # Also supports a status dictionary containing
    # retrieval_status and results.

    if isinstance(response, dict):

        results = response.get(
            "results",
            response.get("candidates", []),
        )

        status = response.get("status", response)

        return (
            results or [],
            status,
        )

    raise TypeError(
        "Unexpected retrieve_fused_with_status response. "
        "Check the return format against the working Day 3 runner."
    )


def unpack_reranking_response(response):

    if isinstance(response, tuple) and len(response) == 2:

        results, status = response

        return (
            results or [],
            status,
        )

    if isinstance(response, dict):

        results = response.get(
            "results",
            response.get("candidates", []),
        )

        status = response.get("status", response)

        return (
            results or [],
            status,
        )

    raise TypeError(
        "Unexpected rerank_with_status response. "
        "Check the existing RerankingService return format."
    )


# =========================================================
# 7. STATUS HANDLING
# =========================================================

def get_status_name(status, *keys):

    if isinstance(status, str):
        return status

    if isinstance(status, dict):

        for key in keys:

            value = status.get(key)

            if value:
                return str(value)

    return "unknown"


def get_status_count(status, *keys):

    if not isinstance(status, dict):
        return None

    for key in keys:

        value = status.get(key)

        if (
            isinstance(value, int)
            and not isinstance(value, bool)
        ):
            return value

    return None


# =========================================================
# 8. SOURCE NORMALISATION
# =========================================================

def normalise_source_name(source):

    if source is None:
        return None

    return (
        Path(
            str(source).replace("\\", "/")
        )
        .name
        .casefold()
    )


# =========================================================
# 9. CALCULATE PASSAGE-LEVEL EVALUATION METRICS
# =========================================================

def calculate_metrics(
    retrieved,
    judgement,
    expected_documents,
    k=5,
):

    relevant_passages = judgement["relevant_passages"]

    # Passage identity combines source and chunk_id.
    # Do not use chunk_id alone because it can repeat
    # across different documents.

    relevance_map = {}

    for passage in relevant_passages:

        passage_id = make_passage_id(
            passage["source"],
            passage["chunk_id"],
        )

        relevance_map[passage_id] = int(
            passage["relevance_grade"]
        )

    ranked = retrieved[:k]

    ranked_grades = []

    for item in ranked:

        source = (
            item.get("source")
            or item.get("document")
        )

        chunk_id = item.get("chunk_id")

        if source is None or chunk_id is None:
            ranked_grades.append(0)
            continue

        passage_id = make_passage_id(
            source,
            chunk_id,
        )

        ranked_grades.append(
            relevance_map.get(passage_id, 0)
        )

    # -----------------------------------------------------
    # Precision@k
    # Denominator remains k, even if fewer results exist.
    # -----------------------------------------------------

    relevant_retrieved = sum(
        grade > 0
        for grade in ranked_grades
    )

    total_relevant = len(relevance_map)

    precision = (
        relevant_retrieved / k
        if k
        else 0.0
    )

    # -----------------------------------------------------
    # Recall@k
    # -----------------------------------------------------

    recall = (
        relevant_retrieved / total_relevant
        if total_relevant
        else 0.0
    )

    # -----------------------------------------------------
    # Reciprocal Rank
    # -----------------------------------------------------

    reciprocal_rank = 0.0

    for rank, grade in enumerate(
        ranked_grades,
        start=1,
    ):

        if grade > 0:
            reciprocal_rank = 1.0 / rank
            break

    # -----------------------------------------------------
    # DCG and nDCG@k
    # Graded relevance: 1, 2, 3
    # Gain = 2^grade - 1
    # -----------------------------------------------------

    def dcg(grades):

        return sum(
            (2 ** grade - 1)
            / math.log2(rank + 1)

            for rank, grade in enumerate(
                grades,
                start=1,
            )

            if grade > 0
        )

    ideal_grades = sorted(
        relevance_map.values(),
        reverse=True,
    )[:k]

    actual_dcg = dcg(ranked_grades)
    ideal_dcg = dcg(ideal_grades)

    ndcg = (
        actual_dcg / ideal_dcg
        if ideal_dcg > 0
        else 0.0
    )

    # -----------------------------------------------------
    # Graded Context Relevance@k
    # Maximum relevance grade = 3
    # -----------------------------------------------------

    graded_context_relevance = (
        sum(ranked_grades) / (k * 3)
        if k
        else 0.0
    )

    # -----------------------------------------------------
    # Source Accuracy@k
    # -----------------------------------------------------

    expected_names = {
        normalise_source_name(source)

        for source in (expected_documents or [])

        if normalise_source_name(source) is not None
    }

    # Use judgement sources if expected_documents
    # is not provided in the question record.

    if not expected_names:

        expected_names = {
            normalise_source_name(passage["source"])

            for passage in relevant_passages

            if normalise_source_name(
                passage["source"]
            ) is not None
        }

    actual_sources = [
        item.get("source") or item.get("document")

        for item in ranked
    ]

    source_matches = sum(
        1

        for source in actual_sources

        if normalise_source_name(source) in expected_names
    )

    source_accuracy = (
        source_matches / len(actual_sources)
        if actual_sources
        else 0.0
    )

    return {
        "precision_at_5": round(precision, 6),
        "recall_at_5": round(recall, 6),
        "reciprocal_rank": round(reciprocal_rank, 6),
        "ndcg_at_5": round(ndcg, 6),

        "graded_context_relevance_at_5": round(
            graded_context_relevance,
            6,
        ),

        "source_accuracy_at_5": round(
            source_accuracy,
            6,
        ),

        "retrieved_relevant_passages": relevant_retrieved,
        "total_relevant_passages": total_relevant,
        "actual_result_count": len(retrieved),
    }


# =========================================================
# 10. CREATE ONE HYBRID RETRIEVER PER EXPERIMENT
# =========================================================

def create_hybrid_retriever(
    semantic_retriever,
    configuration,
):

    return HybridRetriever(
        dense_retriever=semantic_retriever,
        metadata_store=semantic_retriever.metadata_store,
        rrf_k=configuration["rrf_k"],
    )


# =========================================================
# 11. RUN ONE EXPERIMENT
# =========================================================

def run_experiment(
    experiment,
    questions,
    judgement_map,
    semantic_retriever,
    reranking_service,
):

    experiment_id = experiment["experiment_id"]

    configuration = experiment["configuration"]

    dense_limit = configuration["dense_candidates"]
    lexical_limit = configuration["lexical_candidates"]

    fused_limit = configuration["maximum_fused_candidates"]

    reranked_limit = configuration[
        "maximum_reranked_candidates"
    ]

    final_limit = configuration["final_passages"]

    print(
        f"\n========== {experiment_id} =========="
    )

    print(
        f"Dense={dense_limit}, "
        f"Lexical={lexical_limit}, "
        f"Fused={fused_limit}, "
        f"Reranked={reranked_limit}, "
        f"Final={final_limit}, "
        f"RRF k={configuration['rrf_k']}"
    )

    hybrid_retriever = create_hybrid_retriever(
        semantic_retriever,
        configuration,
    )

    query_records = []
    metric_rows = []

    rerank_status_counts = {}

    retrieval_failure_count = 0
    rerank_fallback_count = 0

    retrieval_latencies = []
    reranking_latencies = []
    total_pipeline_latencies = []

    # -----------------------------------------------------
    # PROCESS ALL 10 QUESTIONS
    # -----------------------------------------------------

    for question in questions:

        query_id = question["query_id"]
        query = question["query"]

        judgement = judgement_map[query_id]

        print(
            f"Running {experiment_id} / {query_id}"
        )

        # =================================================
        # A. HYBRID DENSE + LEXICAL + RRF RETRIEVAL
        # =================================================

        retrieval_start = perf_counter()

        response = (
            hybrid_retriever.retrieve_fused_with_status(
                query=query,
                top_k=fused_limit,
                candidate_k=dense_limit,
            )
        )

        retrieval_elapsed = (
            perf_counter() - retrieval_start
        )

        retrieval_latencies.append(
            retrieval_elapsed
        )

        fused_candidates, retrieval_status = (
            unpack_retrieval_response(response)
        )

        fused_candidates = normalize_results(
            fused_candidates
        )

        retrieval_status_name = get_status_name(
            retrieval_status,
            "retrieval_status",
            "status",
        )

        if retrieval_status_name != "success":
            retrieval_failure_count += 1

        # Actual pre-fusion candidate counts are recorded
        # only when the service exposes them.

        dense_candidates_returned = get_status_count(
            retrieval_status,
            "dense_candidate_count",
            "dense_count",
            "dense_candidates",
        )

        lexical_candidates_returned = get_status_count(
            retrieval_status,
            "lexical_candidate_count",
            "lexical_count",
            "lexical_candidates",
        )

        # =================================================
        # B. LIMIT THE RERANKING INPUT
        # =================================================

        rerank_input = fused_candidates[
            :reranked_limit
        ]

        # =================================================
        # C. CROSS-ENCODER RERANKING
        # =================================================

        rerank_start = perf_counter()

        rerank_response = (
            reranking_service.rerank_with_status(
                query=query,
                candidates=rerank_input,
                top_k=final_limit,
            )
        )

        rerank_elapsed = (
            perf_counter() - rerank_start
        )

        reranking_latencies.append(
            rerank_elapsed
        )

        reranked_candidates, rerank_status = (
            unpack_reranking_response(
                rerank_response
            )
        )

        reranked_candidates = normalize_results(
            reranked_candidates
        )

        rerank_status_name = get_status_name(
            rerank_status,
            "rerank_status",
            "status",
        )

        rerank_status_counts[rerank_status_name] = (
            rerank_status_counts.get(
                rerank_status_name,
                0,
            )
            + 1
        )

        if rerank_status_name != "success":
            rerank_fallback_count += 1

        # =================================================
        # D. TOTAL PIPELINE LATENCY
        # =================================================

        total_pipeline_elapsed = (
            retrieval_elapsed + rerank_elapsed
        )

        total_pipeline_latencies.append(
            total_pipeline_elapsed
        )

        # =================================================
        # E. EVALUATION METRICS
        # =================================================

        metrics = calculate_metrics(
            retrieved=reranked_candidates,
            judgement=judgement,
            expected_documents=question.get(
                "expected_documents",
                [],
            ),
            k=final_limit,
        )

        metric_rows.append(metrics)

        # =================================================
        # F. INDIVIDUAL QUERY RECORD
        # =================================================

        record = {
            "experiment_id": experiment_id,

            "query_id": query_id,
            "query": query,
            "category": question.get("category"),

            "configuration": configuration,

            # Retrieval status
            "retrieval_status": retrieval_status_name,

            # Reranking status
            "rerank_status": rerank_status_name,

            # Requested candidate limits
            "requested_dense_candidates": dense_limit,
            "requested_lexical_candidates": lexical_limit,

            "requested_fused_candidates": fused_limit,
            "requested_reranked_candidates": reranked_limit,

            "requested_final_passages": final_limit,

            # Actual pre-fusion counts, when exposed
            "dense_candidates_returned": (
                dense_candidates_returned
            ),

            "lexical_candidates_returned": (
                lexical_candidates_returned
            ),

            # Actual retrieval counts
            "actual_fused_candidate_count": len(
                fused_candidates
            ),

            "rerank_input_candidate_count": len(
                rerank_input
            ),

            "actual_final_passage_count": len(
                reranked_candidates
            ),

            # Latency measurements
            "retrieval_latency_seconds": round(
                retrieval_elapsed,
                6,
            ),

            "reranking_latency_seconds": round(
                rerank_elapsed,
                6,
            ),

            "total_pipeline_latency_seconds": round(
                total_pipeline_elapsed,
                6,
            ),

            # Preserve both ranked result stages
            "fused_candidates": fused_candidates,

            "retrieved_passages": reranked_candidates,

            # Query-level evaluation metrics
            "metrics": metrics,
        }

        query_records.append(record)

        print(
            f"  Retrieval: {retrieval_status_name} | "
            f"Reranking: {rerank_status_name} | "
            f"Fused: {len(fused_candidates)} | "
            f"Rerank input: {len(rerank_input)} | "
            f"Final: {len(reranked_candidates)} | "
            f"Total: {total_pipeline_elapsed:.4f}s"
        )

    # =====================================================
    # 12. AGGREGATE EXPERIMENT METRICS
    # =====================================================

    metric_names = [
        "precision_at_5",
        "recall_at_5",
        "reciprocal_rank",
        "ndcg_at_5",
        "graded_context_relevance_at_5",
        "source_accuracy_at_5",
    ]

    aggregate_metrics = {}

    for metric_name in metric_names:

        aggregate_metrics[metric_name] = round(
            mean(
                row[metric_name]
                for row in metric_rows
            ),
            6,
        )

    # Use MRR as the aggregate metric name.

    aggregate_metrics["mrr"] = (
        aggregate_metrics.pop("reciprocal_rank")
    )

    # =====================================================
    # 13. AGGREGATE LATENCY
    # =====================================================

    latency_summary = {
        "mean_retrieval_latency_seconds": round(
            mean(retrieval_latencies),
            6,
        ),

        "mean_reranking_latency_seconds": round(
            mean(reranking_latencies),
            6,
        ),

        "mean_total_pipeline_latency_seconds": round(
            mean(total_pipeline_latencies),
            6,
        ),

        "total_queries": len(questions),
    }

    # =====================================================
    # 14. EXPERIMENT SUMMARY
    # =====================================================

    experiment_summary = {
        "experiment_id": experiment_id,

        "configuration": configuration,

        "metrics": aggregate_metrics,

        "latency": latency_summary,

        "rerank_status_counts": rerank_status_counts,

        "retrieval_failure_count": (
            retrieval_failure_count
        ),

        "rerank_fallback_count": (
            rerank_fallback_count
        ),

        "query_count": len(query_records),

        "status": (
            "completed"
            if len(query_records) == len(questions)
            else "incomplete"
        ),
    }

    return query_records, experiment_summary


# =========================================================
# 15. MAIN EXECUTION
# =========================================================

def main():

    print("\n==========================================")
    print("WEEK 4 DAY 4 - RETRIEVAL OPTIMISATION")
    print("==========================================")

    # -----------------------------------------------------
    # A. Load experiment configuration
    # -----------------------------------------------------

    optimisation, experiments = load_experiments()

    # -----------------------------------------------------
    # B. Load questions and reviewed judgements
    # -----------------------------------------------------

    questions, judgement_map = load_evaluation_data()

    print(f"Questions loaded: {len(questions)}")
    print(f"Judgements loaded: {len(judgement_map)}")
    print(f"Experiments loaded: {len(experiments)}")

    # -----------------------------------------------------
    # C. Create one existing semantic retriever
    # -----------------------------------------------------

    semantic_retriever = Retriever()

    # -----------------------------------------------------
    # D. Create one shared reranking service
    #
    # Its internal maximum is set to the largest configured
    # experiment limit. Each experiment still enforces its
    # own rerank_input slice before calling the service.
    # -----------------------------------------------------

    maximum_rerank_limit = max(
        experiment["configuration"][
            "maximum_reranked_candidates"
        ]
        for experiment in experiments
    )

    reranking_service = RerankingService(
        model_name=RERANK_MODEL,
        max_candidates=maximum_rerank_limit,
        enabled=True,
    )

    # -----------------------------------------------------
    # E. Run all five experiments
    # -----------------------------------------------------

    all_query_records = []
    all_experiment_summaries = []

    for experiment in experiments:

        records, summary = run_experiment(
            experiment=experiment,

            questions=questions,

            judgement_map=judgement_map,

            semantic_retriever=semantic_retriever,

            reranking_service=reranking_service,
        )

        all_query_records.extend(records)

        all_experiment_summaries.append(
            summary
        )

        print(
            f"\n{experiment['experiment_id']} finished."
        )

    # -----------------------------------------------------
    # F. Save query-level results
    # -----------------------------------------------------

    write_jsonl(
        OUTPUT_FILE,
        all_query_records,
    )

    # -----------------------------------------------------
    # G. Update experiment configuration file
    # -----------------------------------------------------

    summary_map = {
        summary["experiment_id"]: summary

        for summary in all_experiment_summaries
    }

    for experiment in optimisation["experiments"]:

        experiment_id = experiment["experiment_id"]

        summary = summary_map[experiment_id]

        experiment["metrics"] = summary["metrics"]

        experiment["latency"] = summary["latency"]

        experiment["fallback_count"] = (
            summary["rerank_fallback_count"]
        )

        experiment["rerank_status_counts"] = (
            summary["rerank_status_counts"]
        )

        experiment["retrieval_failure_count"] = (
            summary["retrieval_failure_count"]
        )

        experiment["query_count"] = (
            summary["query_count"]
        )

        experiment["status"] = (
            summary["status"]
        )

    # -----------------------------------------------------
    # H. Save aggregate summaries
    # -----------------------------------------------------

    optimisation["experiment_summaries"] = (
        all_experiment_summaries
    )

    optimisation["total_query_runs"] = (
        len(all_query_records)
    )

    optimisation["selected_experiment"] = None

    optimisation["recommended_configuration"] = None

    write_json(
        CONFIG_FILE,
        optimisation,
    )

    # -----------------------------------------------------
    # I. Final execution summary
    # -----------------------------------------------------

    print("\n==========================================")
    print("WEEK 4 DAY 4 EXECUTION FINISHED")
    print("==========================================")

    print(f"Questions: {len(questions)}")

    print(f"Experiments: {len(experiments)}")

    print(f"Total query runs: {len(all_query_records)}")

    print(f"\nQuery-level output:\n{OUTPUT_FILE}")

    print(f"\nOptimisation report:\n{CONFIG_FILE}")

    print("\nExperiment statuses:")

    for summary in all_experiment_summaries:

        print(
            f"{summary['experiment_id']}: "
            f"{summary['status']} | "
            f"Queries: {summary['query_count']} | "
            f"Rerank fallbacks: "
            f"{summary['rerank_fallback_count']}"
        )


if __name__ == "__main__":
    main()
