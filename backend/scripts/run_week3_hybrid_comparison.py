
import sys
import json
from pathlib import Path
from datetime import date

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent

if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.metadata_store import MetadataStore
from app.services.retriever import Retriever
from app.services.hybrid_retriever import HybridRetriever

from app.services.advanced_rag.retrieval_adapter import (
    SemanticRetrievalAdapter
)

from app.services.advanced_rag.retrieval_metrics import (
    RetrievalMetrics
)


BASELINE_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week3_baseline.json"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "evaluation"
    / "results"
    / "week3_hybrid_comparison.json"
)

TOP_K = 5


def load_baseline():

    if not BASELINE_PATH.exists():
        raise FileNotFoundError(
            f"Semantic baseline not found: {BASELINE_PATH}. "
            "Run the Day 1 baseline first."
        )

    with BASELINE_PATH.open(
        "r",
        encoding="utf-8-sig"
    ) as file:

        baseline = json.load(file)

    if baseline.get("total_questions") != 8:
        raise ValueError(
            "Expected eight questions in the semantic baseline."
        )

    if len(baseline.get("queries", [])) != 8:
        raise ValueError(
            "Semantic baseline does not contain eight query records."
        )

    return baseline


def run_retriever(retriever, query):

    # Support the existing public interface without requiring
    # a duplicate search/retrieve implementation.
    if callable(getattr(retriever, "search", None)):
        return retriever.search(
            query=query,
            top_k=TOP_K
        )

    if callable(getattr(retriever, "retrieve", None)):
        return retriever.retrieve(
            query=query,
            top_k=TOP_K
        )

    raise TypeError(
        "Retriever must expose search() or retrieve()."
    )


def calculate_metrics(results, expected_chunk_ids):

    return {
        "precision_at_5": RetrievalMetrics.precision_at_k(
            results,
            expected_chunk_ids,
            k=TOP_K
        ),

        "recall_at_5": RetrievalMetrics.recall_at_k(
            results,
            expected_chunk_ids,
            k=TOP_K
        ),

        "mrr": RetrievalMetrics.mrr(
            results,
            expected_chunk_ids
        )
    }


def result_chunk_ids(results):

    return [
        str(result["chunk_id"])
        for result in results
        if result.get("chunk_id") is not None
    ]


def run_comparison():

    print("=" * 65)
    print("WEEK 3 - DENSE VS HYBRID RETRIEVAL")
    print("=" * 65)

    baseline = load_baseline()

    metadata_store = MetadataStore()

    dense_retriever = Retriever(
        metadata_store=metadata_store
    )

    dense_adapter = SemanticRetrievalAdapter(
        search_function=dense_retriever.retrieve
    )

    hybrid_retriever = HybridRetriever(
        metadata_store=metadata_store
    )

    comparison_records = []

    dense_precision = []
    dense_recall = []
    dense_mrr = []

    hybrid_precision = []
    hybrid_recall = []
    hybrid_mrr = []

    for baseline_query in baseline["queries"]:

        question_id = baseline_query["id"]
        query = baseline_query["question"]

        expected_chunk_ids = baseline_query[
            "expected_chunk_ids"
        ]

        print("\n" + "-" * 65)
        print("Question:", question_id)
        print("Query:", query)

        # ------------------------------------------
        # Dense retrieval
        # ------------------------------------------

        dense_results = dense_adapter.search(
            query=query,
            top_k=TOP_K
        )

        # ------------------------------------------
        # Hybrid retrieval
        # ------------------------------------------

        hybrid_results = run_retriever(
            hybrid_retriever,
            query
        )

        # ------------------------------------------
        # Metrics
        # ------------------------------------------

        dense_metrics = calculate_metrics(
            dense_results,
            expected_chunk_ids
        )

        hybrid_metrics = calculate_metrics(
            hybrid_results,
            expected_chunk_ids
        )

        dense_precision.append(
            dense_metrics["precision_at_5"]
        )

        dense_recall.append(
            dense_metrics["recall_at_5"]
        )

        dense_mrr.append(
            dense_metrics["mrr"]
        )

        hybrid_precision.append(
            hybrid_metrics["precision_at_5"]
        )

        hybrid_recall.append(
            hybrid_metrics["recall_at_5"]
        )

        hybrid_mrr.append(
            hybrid_metrics["mrr"]
        )

        record = {
            "id": question_id,
            "category": baseline_query.get("category"),
            "question": query,
            "source_documents": baseline_query.get(
                "source_documents",
                []
            ),

            "expected_chunk_ids": expected_chunk_ids,

            "dense_retrieved_chunks": result_chunk_ids(
                dense_results
            ),

            "hybrid_retrieved_chunks": result_chunk_ids(
                hybrid_results
            ),

            "dense_metrics": dense_metrics,

            "hybrid_metrics": hybrid_metrics,

            "recall_at_5_change": (
                hybrid_metrics["recall_at_5"]
                - dense_metrics["recall_at_5"]
            ),

            "dense_results": [
                {
                    "chunk_id": str(result["chunk_id"]),
                    "document": result.get("document"),
                    "page": result.get("page")
                }
                for result in dense_results
                if result.get("chunk_id") is not None
            ],

            "hybrid_results": [
                {
                    "chunk_id": str(result["chunk_id"]),
                    "document": result.get("document"),
                    "page": result.get("page"),
                    "dense_rank": result.get("dense_rank"),
                    "lexical_rank": result.get("lexical_rank"),
                    "bm25_score": result.get("bm25_score"),
                    "rrf_score": result.get("rrf_score")
                }
                for result in hybrid_results
                if result.get("chunk_id") is not None
            ]
        }

        comparison_records.append(record)

        print(
            "Dense Recall@5:",
            f"{dense_metrics['recall_at_5']:.4f}"
        )

        print(
            "Hybrid Recall@5:",
            f"{hybrid_metrics['recall_at_5']:.4f}"
        )

        print(
            "Recall change:",
            f"{record['recall_at_5_change']:+.4f}"
        )

    # ----------------------------------------------
    # Aggregate metrics
    # ----------------------------------------------

    total = len(comparison_records)

    def average(values):
        return sum(values) / total if total else 0.0

    aggregate_metrics = {
        "dense": {
            "precision_at_5": average(dense_precision),
            "recall_at_5": average(dense_recall),
            "mrr": average(dense_mrr)
        },

        "hybrid": {
            "precision_at_5": average(hybrid_precision),
            "recall_at_5": average(hybrid_recall),
            "mrr": average(hybrid_mrr)
        },

        "change": {
            "precision_at_5": (
                average(hybrid_precision)
                - average(dense_precision)
            ),

            "recall_at_5": (
                average(hybrid_recall)
                - average(dense_recall)
            ),

            "mrr": (
                average(hybrid_mrr)
                - average(dense_mrr)
            )
        }
    }

    output = {
        "week": 3,
        "evaluation_date": date.today().isoformat(),
        "top_k": TOP_K,
        "total_questions": total,

        "relevance_granularity": (
            "document_level_chunk_approximation"
        ),

        "retrieval_methods": [
            "existing_semantic",
            "hybrid_dense_bm25_rrf"
        ],

        "aggregate_metrics": aggregate_metrics,

        "queries": comparison_records,

        "notes": (
            "Dense and hybrid retrieval are evaluated using "
            "the same questions and expected chunk IDs from "
            "the semantic baseline. Relevance is approximated "
            "using source document membership, not manually "
            "verified passage-level labels."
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

    print("\n" + "=" * 65)
    print("HYBRID COMPARISON COMPLETED")
    print("=" * 65)

    print("\nDENSE METRICS")
    for name, value in aggregate_metrics["dense"].items():
        print(f"{name}: {value:.4f}")

    print("\nHYBRID METRICS")
    for name, value in aggregate_metrics["hybrid"].items():
        print(f"{name}: {value:.4f}")

    print("\nCHANGE: HYBRID MINUS DENSE")
    for name, value in aggregate_metrics["change"].items():
        print(f"{name}: {value:+.4f}")

    print(f"\nSaved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    run_comparison()
