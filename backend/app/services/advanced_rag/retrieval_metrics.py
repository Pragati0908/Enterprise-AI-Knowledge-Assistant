
from typing import Any, Dict, Iterable, List, Set


class RetrievalMetrics:
    """
    Evaluation metrics for document passage retrieval.

    Each retrieved passage is identified using chunk_id.
    """

    @staticmethod
    def _extract_chunk_id(item: Any) -> str:
        if not isinstance(item, dict):
            raise TypeError(
                "Each retrieval result must be a dictionary."
            )

        chunk_id = item.get("chunk_id")

        if chunk_id is None:
            raise ValueError(
                "Retrieved result is missing chunk_id."
            )

        return str(chunk_id)

    @staticmethod
    def precision_at_k(
        results: List[Dict[str, Any]],
        expected_chunk_ids: Iterable[str],
        k: int = 5
    ) -> float:

        if k <= 0:
            raise ValueError("k must be greater than zero.")

        expected: Set[str] = {
            str(chunk_id) for chunk_id in expected_chunk_ids
        }

        if not expected:
            return 0.0

        retrieved = [
            RetrievalMetrics._extract_chunk_id(item)
            for item in results[:k]
        ]

        relevant = sum(
            1 for chunk_id in retrieved
            if chunk_id in expected
        )

        return relevant / k

    @staticmethod
    def recall_at_k(
        results: List[Dict[str, Any]],
        expected_chunk_ids: Iterable[str],
        k: int = 5
    ) -> float:

        if k <= 0:
            raise ValueError("k must be greater than zero.")

        expected: Set[str] = {
            str(chunk_id) for chunk_id in expected_chunk_ids
        }

        if not expected:
            return 0.0

        retrieved = {
            RetrievalMetrics._extract_chunk_id(item)
            for item in results[:k]
        }

        relevant = len(retrieved.intersection(expected))

        return relevant / len(expected)

    @staticmethod
    def mrr(
        results: List[Dict[str, Any]],
        expected_chunk_ids: Iterable[str]
    ) -> float:

        expected: Set[str] = {
            str(chunk_id) for chunk_id in expected_chunk_ids
        }

        if not expected:
            return 0.0

        for rank, item in enumerate(results, start=1):
            chunk_id = RetrievalMetrics._extract_chunk_id(item)

            if chunk_id in expected:
                return 1.0 / rank

        return 0.0
