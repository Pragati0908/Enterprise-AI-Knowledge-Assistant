"""
Week 3 - Advanced RAG orchestration.

Coordinates:
1. Hybrid retrieval.
2. Independent dense and lexical status.
3. Bounded cross-encoder reranking.
4. Final evidence selection.
5. Observable execution status.
"""

import logging


logger = logging.getLogger(__name__)


class AdvancedRAGService:

    def __init__(
        self,
        hybrid_retriever,
        reranker,
    ):

        self.hybrid_retriever = hybrid_retriever
        self.reranker = reranker

    def retrieve(
        self,
        query,
        candidate_k=20,
        final_k=5,
    ):

        if not isinstance(query, str) or not query.strip():

            return {
                "results": [],
                "retrieval_status": "empty_query",
                "dense_status": "not_run",
                "lexical_status": "not_run",
                "reranking_status": "not_run",
            }

        if candidate_k <= 0:
            raise ValueError(
                "candidate_k must be greater than zero."
            )

        if final_k <= 0:
            raise ValueError(
                "final_k must be greater than zero."
            )

        # --------------------------------------------------
        # 1. Hybrid retrieval
        # --------------------------------------------------

        try:

            retrieval = self.hybrid_retriever.retrieve_with_status(
                query=query,
                top_k=30,
                candidate_k=candidate_k,
            )

            candidates = retrieval["results"]

            dense_status = retrieval["dense_status"]
            lexical_status = retrieval["lexical_status"]
            retrieval_status = retrieval["retrieval_status"]

        except Exception:

            logger.exception(
                "Hybrid retrieval orchestration failed."
            )

            return {
                "results": [],
                "retrieval_status": "fallback",
                "dense_status": "fallback",
                "lexical_status": "fallback",
                "reranking_status": "not_run",
            }

        # --------------------------------------------------
        # 2. Handle empty retrieval
        # --------------------------------------------------

        if not candidates:

            return {
                "results": [],
                "retrieval_status": retrieval_status,
                "dense_status": dense_status,
                "lexical_status": lexical_status,
                "reranking_status": "not_run",
            }

        # --------------------------------------------------
        # 3. Cross-encoder reranking
        # --------------------------------------------------

        try:

            final_results, reranking_status = (
                self.reranker.rerank_with_status(
                    query=query,
                    candidates=candidates,
                    top_k=final_k,
                )
            )

        except Exception:

            logger.exception(
                "Advanced RAG reranking orchestration failed."
            )

            final_results = candidates[:final_k]
            reranking_status = "fallback"

        # --------------------------------------------------
        # 4. Return evidence and execution statuses
        # --------------------------------------------------

        return {
            "results": final_results,
            "retrieval_status": retrieval_status,
            "dense_status": dense_status,
            "lexical_status": lexical_status,
            "reranking_status": reranking_status,
        }