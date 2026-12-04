
import math
from pathlib import PurePosixPath
from typing import Dict, List, Set, Any


# =========================================================
# 1. VALIDATION HELPERS
# =========================================================

def validate_k(k: int) -> None:
    """
    Validate the cutoff value used by ranking metrics.
    """

    if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
        raise ValueError("k must be a positive integer.")


def validate_maximum_grade(maximum_grade: int) -> None:
    """
    Validate the maximum relevance grade.
    """

    if (
        isinstance(maximum_grade, bool)
        or not isinstance(maximum_grade, int)
        or maximum_grade <= 0
    ):
        raise ValueError(
            "maximum_grade must be a positive integer."
        )


# =========================================================
# 2. PASSAGE IDENTITY
# =========================================================

def normalize_source(source: str) -> str:
    """
    Normalize source paths consistently.

    Examples:
        PO-1001.docx -> po-1001.docx
        folder\\PO-1001.docx -> folder/po-1001.docx

    The full normalized path is retained to distinguish
    files with the same filename in different folders.
    """

    if not isinstance(source, str) or not source.strip():
        raise ValueError("source must be a non-empty string.")

    return source.strip().replace("\\", "/").casefold()


def make_passage_id(source: str, chunk_id: Any) -> str:
    """
    Create a document-scoped passage identity.

    A chunk ID alone is not globally unique.

    Example:
        INV-1001.docx + 1
        PO-1001.docx + 1

    These must represent two different passages.
    """

    if chunk_id is None or not str(chunk_id).strip():
        raise ValueError("chunk_id must not be empty.")

    normalized_source = normalize_source(source)
    normalized_chunk_id = str(chunk_id).strip()

    return f"{normalized_source}::{normalized_chunk_id}"


# =========================================================
# 3. PRECISION@K
# =========================================================

def precision_at_k(
    retrieved: List[str],
    relevant: Set[str],
    k: int = 5,
) -> float:
    """
    Calculate Precision@K.

    Precision@K =
        Relevant retrieved passages in top K / K

    The denominator is always K, even if fewer than K
    results are returned.
    """

    validate_k(k)

    if not relevant:
        return 0.0

    top_results = retrieved[:k]

    relevant_count = sum(
        1 for item in top_results
        if item in relevant
    )

    return relevant_count / k


# =========================================================
# 4. RECALL@K
# =========================================================

def recall_at_k(
    retrieved: List[str],
    relevant: Set[str],
    k: int = 5,
) -> float:
    """
    Calculate Recall@K.

    Recall@K =
        Relevant retrieved passages in top K /
        Total known relevant passages
    """

    validate_k(k)

    if not relevant:
        return 0.0

    top_results = retrieved[:k]

    relevant_count = sum(
        1 for item in top_results
        if item in relevant
    )

    return relevant_count / len(relevant)


# =========================================================
# 5. RECIPROCAL RANK / MRR
# =========================================================

def reciprocal_rank(
    retrieved: List[str],
    relevant: Set[str],
) -> float:
    """
    Calculate reciprocal rank for one query.

    RR = 1 / rank of first relevant passage.

    Returns 0.0 when no relevant passage is retrieved.
    """

    if not relevant:
        return 0.0

    for rank, item in enumerate(retrieved, start=1):

        if item in relevant:
            return 1.0 / rank

    return 0.0


def mean_reciprocal_rank(
    query_results: List[List[str]],
    query_relevants: List[Set[str]],
) -> float:
    """
    Calculate MRR across multiple queries.

    Each query must have its own retrieved results
    and relevant passage set.
    """

    if len(query_results) != len(query_relevants):
        raise ValueError(
            "query_results and query_relevants "
            "must have the same length."
        )

    if not query_results:
        return 0.0

    reciprocal_ranks = [
        reciprocal_rank(retrieved, relevant)
        for retrieved, relevant
        in zip(query_results, query_relevants)
    ]

    return sum(reciprocal_ranks) / len(reciprocal_ranks)


# =========================================================
# 6. DCG@K AND NDCG@K
# =========================================================

def dcg_at_k(
    retrieved: List[str],
    relevance_grades: Dict[str, int],
    k: int = 5,
) -> float:
    """
    Calculate Discounted Cumulative Gain.

    DCG@K =
        sum((2^relevance - 1) / log2(rank + 1))
    """

    validate_k(k)

    dcg = 0.0

    for rank, passage_id in enumerate(retrieved[:k], start=1):

        grade = relevance_grades.get(passage_id, 0)

        if (
            isinstance(grade, bool)
            or not isinstance(grade, int)
            or grade < 0
        ):
            raise ValueError(
                f"Invalid relevance grade for {passage_id}: {grade}"
            )

        gain = (2 ** grade) - 1

        discount = math.log2(rank + 1)

        dcg += gain / discount

    return dcg


def ndcg_at_k(
    retrieved: List[str],
    relevance_grades: Dict[str, int],
    k: int = 5,
) -> float:
    """
    Calculate Normalized Discounted Cumulative Gain.

    IDCG is calculated by sorting all known relevance
    grades in descending order.

    Returns 0.0 when no positive relevance grades exist.
    """

    validate_k(k)

    actual_dcg = dcg_at_k(
        retrieved,
        relevance_grades,
        k,
    )

    ideal_grades = sorted(
        relevance_grades.values(),
        reverse=True,
    )[:k]

    ideal_dcg = 0.0

    for rank, grade in enumerate(ideal_grades, start=1):

        if (
            isinstance(grade, bool)
            or not isinstance(grade, int)
            or grade < 0
        ):
            raise ValueError(
                f"Invalid ideal relevance grade: {grade}"
            )

        gain = (2 ** grade) - 1

        discount = math.log2(rank + 1)

        ideal_dcg += gain / discount

    if ideal_dcg == 0.0:
        return 0.0

    return actual_dcg / ideal_dcg


# =========================================================
# 7. GRADED CONTEXT RELEVANCE@K
# =========================================================

def graded_context_relevance_at_k(
    retrieved: List[str],
    relevance_grades: Dict[str, int],
    k: int = 5,
    maximum_grade: int = 3,
) -> float:
    """
    Calculate graded context relevance.

    Formula:

        Sum of relevance grades in top K /
        (K * maximum_grade)

    Missing relevance judgements receive grade zero.

    The denominator remains K * maximum_grade.
    """

    validate_k(k)
    validate_maximum_grade(maximum_grade)

    grades = []

    for passage_id in retrieved[:k]:

        grade = relevance_grades.get(passage_id, 0)

        if (
            isinstance(grade, bool)
            or not isinstance(grade, int)
            or grade < 0
            or grade > maximum_grade
        ):
            raise ValueError(
                f"Invalid relevance grade for {passage_id}: {grade}"
            )

        grades.append(grade)

    return sum(grades) / (k * maximum_grade)


# =========================================================
# 8. DOCUMENT IDENTIFIER NORMALIZATION
# =========================================================

def normalize_document_identifier(value: str) -> str:
    """
    Normalize document identifiers for source accuracy.

    Examples:
        PO-1001       -> po-1001
        PO-1001.docx  -> po-1001
        folder/PO-1001.docx -> po-1001

    The expected_documents field can therefore contain
    either document IDs or filenames.
    """

    if not isinstance(value, str) or not value.strip():
        return ""

    normalized = value.strip().replace("\\", "/")

    filename = PurePosixPath(normalized).name

    return PurePosixPath(filename).stem.casefold()


# =========================================================
# 9. SOURCE ACCURACY@K
# =========================================================

def source_accuracy_at_k(
    retrieved_results: List[dict],
    expected_documents: Set[str],
    k: int = 5,
) -> float:
    """
    Calculate source accuracy for the top K results.

    A result is correct when its source filename
    matches one of the expected document identifiers.

    Missing or invalid source metadata is NOT correct.

    Denominator:
        Actual number of retrieved results in top K.
    """

    validate_k(k)

    if not expected_documents:
        return 0.0

    top_results = retrieved_results[:k]

    if not top_results:
        return 0.0

    expected_sources = {
        normalize_document_identifier(document)
        for document in expected_documents
    }

    expected_sources.discard("")

    if not expected_sources:
        return 0.0

    correct = 0

    for result in top_results:

        if not isinstance(result, dict):
            continue

        source = result.get("source")

        if not isinstance(source, str) or not source.strip():
            continue

        actual_source = normalize_document_identifier(source)

        if actual_source in expected_sources:
            correct += 1

    return correct / len(top_results)


# =========================================================
# 10. METRICS SUMMARY FOR ONE QUERY
# =========================================================

def evaluate_query(
    retrieved_results: List[dict],
    relevant_passages: Set[str],
    relevance_grades: Dict[str, int],
    expected_documents: Set[str],
    k: int = 5,
) -> Dict[str, float]:
    """
    Calculate all six metrics for one query.

    Each retrieved result must contain:
        source
        chunk_id

    Additional metadata fields are permitted.

    Passage identity is document-scoped:
        normalized_source::chunk_id

    This prevents collisions when different documents
    contain the same chunk ID.
    """

    validate_k(k)

    retrieved_passage_ids = []

    for result in retrieved_results:

        if not isinstance(result, dict):
            raise ValueError(
                "Every retrieved result must be a dictionary."
            )

        source = result.get("source")

        chunk_id = result.get("chunk_id")

        passage_id = make_passage_id(
            source,
            chunk_id,
        )

        retrieved_passage_ids.append(passage_id)

    retrieved_passage_ids = retrieved_passage_ids[:k]

    return {
        "precision_at_k": precision_at_k(
            retrieved_passage_ids,
            relevant_passages,
            k,
        ),

        "recall_at_k": recall_at_k(
            retrieved_passage_ids,
            relevant_passages,
            k,
        ),

        "reciprocal_rank": reciprocal_rank(
            retrieved_passage_ids,
            relevant_passages,
        ),

        "ndcg_at_k": ndcg_at_k(
            retrieved_passage_ids,
            relevance_grades,
            k,
        ),

        "graded_context_relevance_at_k": (
            graded_context_relevance_at_k(
                retrieved_passage_ids,
                relevance_grades,
                k,
            )
        ),

        "source_accuracy_at_k": source_accuracy_at_k(
            retrieved_results,
            expected_documents,
            k,
        ),
    }


# =========================================================
# 11. MEAN METRICS ACROSS QUERIES
# =========================================================

def mean_metrics(
    query_metrics: List[Dict[str, float]],
) -> Dict[str, float]:
    """
    Calculate the arithmetic mean of each metric
    across all evaluated queries.

    Example:
        Query 1 precision = 0.4
        Query 2 precision = 0.6
        Query 3 precision = 0.8

        Mean precision = (0.4 + 0.6 + 0.8) / 3
                       = 0.6

    All query metric records must contain the same keys.

    Returns an empty dictionary when no query metrics
    are provided.
    """

    if not query_metrics:
        return {}

    keys = set(query_metrics[0].keys())

    for index, item in enumerate(query_metrics):

        if not isinstance(item, dict):
            raise ValueError(
                f"Query metrics at position {index} must be a dictionary."
            )

        if set(item.keys()) != keys:
            raise ValueError(
                "All query metric records must contain "
                "the same metric keys."
            )

    return {
        key: sum(
            item[key]
            for item in query_metrics
        ) / len(query_metrics)
        for key in query_metrics[0].keys()
    }
