"""
Week 3 - Hybrid Retriever.

Combines:
1. Existing FAISS dense retrieval.
2. Existing BM25 lexical retrieval.
3. Reciprocal Rank Fusion.
4. Existing lightweight heuristic reranking.
5. Independent dense/lexical failure handling.
6. Observable retrieval status.

The original retrieve() interface remains backward compatible.
"""

import logging

from app.services.retriever import Retriever
from app.services.metadata_store import MetadataStore
from app.services.lexical_retriever import LexicalRetriever


logger = logging.getLogger(__name__)


class HybridRetriever:

    def __init__(
        self,
        dense_retriever=None,
        metadata_store=None,
        rrf_k=60,
    ):

        self.dense_retriever = (
            dense_retriever or Retriever()
        )

        if metadata_store is None:
            metadata_store = MetadataStore()

        self.metadata_store = metadata_store

        self.lexical_retriever = LexicalRetriever(
            metadata_store=self.metadata_store
        )

        self.rrf_k = rrf_k

    @staticmethod
    def tokenize(text):
        return set(
            LexicalRetriever.tokenize(text)
        )

    @staticmethod
    def _candidate_key(item):
        """
        Prefer the original vector ID.

        If it is missing, use document/source + chunk ID.
        Candidates without a stable identity are excluded
        because safe deduplication is not possible.
        """

        vector_id = item.get("vector_id")

        if vector_id is not None:
            return ("vector_id", str(vector_id))

        chunk_id = item.get("chunk_id")

        document = (
            item.get("document")
            or item.get("source")
        )

        if chunk_id is not None and document:
            return (
                "document_chunk",
                str(document),
                str(chunk_id),
            )

        return None

    def rerank(self, query, candidates):
        """
        Existing lightweight heuristic reranking.

        This is retained for compatibility. The separate
        cross-encoder reranker runs after hybrid retrieval.
        """

        try:

            query_tokens = self.tokenize(query)

            if not query_tokens:
                return candidates

            query_phrase = " ".join(
                query.casefold().split()
            )

            max_rrf = max(
                (
                    candidate.get("rrf_score", 0.0)
                    for candidate in candidates
                ),
                default=1.0,
            )

            for item in candidates:

                text = str(
                    item.get("text", "")
                ).casefold()

                document_tokens = self.tokenize(text)

                coverage = (
                    len(query_tokens & document_tokens)
                    / len(query_tokens)
                )

                phrase_bonus = (
                    1.0 if query_phrase in text else 0.0
                )

                normalized_rrf = (
                    item.get("rrf_score", 0.0)
                    / max(max_rrf, 1e-12)
                )

                item["rerank_score"] = (
                    0.75 * normalized_rrf
                    + 0.20 * coverage
                    + 0.05 * phrase_bonus
                )

            candidates.sort(
                key=lambda item: item["rerank_score"],
                reverse=True,
            )

            return candidates

        except Exception:

            logger.exception(
                "Hybrid heuristic reranking failed. "
                "Retaining RRF ranking."
            )

            return candidates

    
    def _retrieve_fused_with_status(
        self,
        query,
        top_k=30,
        candidate_k=20,
    ):
        """
        Retrieve dense and lexical candidates and combine them
        using Reciprocal Rank Fusion.

        IMPORTANT:
        This method returns the pure RRF ranking.
        It does NOT apply the existing heuristic reranking.
        """

        if not isinstance(query, str) or not query.strip():
            return {
                "results": [],
                "dense_status": "not_run",
                "lexical_status": "not_run",
                "retrieval_status": "empty_query",
            }

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        if candidate_k is None or candidate_k <= 0:
            raise ValueError("candidate_k must be greater than zero.")

        dense_results = []
        lexical_results = []

        dense_status = "success"
        lexical_status = "success"

        # --------------------------------------------------
        # 1. Dense retrieval
        # --------------------------------------------------

        try:
            dense_results = self.dense_retriever.retrieve(
                query=query,
                top_k=candidate_k,
            )

            if dense_results is None:
                dense_results = []

            if not isinstance(dense_results, list):
                raise TypeError(
                    "Dense retriever must return a list."
                )

            if not dense_results:
                dense_status = "empty"

        except Exception:
            dense_status = "fallback"

            logger.exception(
                "Dense retrieval failed. "
                "Continuing with lexical retrieval."
            )

        # --------------------------------------------------
        # 2. Lexical retrieval
        # --------------------------------------------------

        try:
            lexical_results = self.lexical_retriever.retrieve(
                query=query,
                top_k=candidate_k,
            )

            if lexical_results is None:
                lexical_results = []

            if not isinstance(lexical_results, list):
                raise TypeError(
                    "Lexical retriever must return a list."
                )

            if not lexical_results:
                lexical_status = "empty"

        except Exception:
            lexical_status = "fallback"

            logger.exception(
                "Lexical retrieval failed. "
                "Continuing with dense retrieval."
            )

        # --------------------------------------------------
        # 3. Determine retrieval status
        # --------------------------------------------------

        if (
            dense_status == "fallback"
            and lexical_status == "fallback"
        ):
            retrieval_status = "fallback"

        elif (
            dense_status == "fallback"
            or lexical_status == "fallback"
        ):
            retrieval_status = "partial"

        elif not dense_results and not lexical_results:
            retrieval_status = "empty"

        else:
            retrieval_status = "success"

        if not dense_results and not lexical_results:
            return {
                "results": [],
                "dense_status": dense_status,
                "lexical_status": lexical_status,
                "retrieval_status": retrieval_status,
            }

        # --------------------------------------------------
        # 4. Reciprocal Rank Fusion
        # --------------------------------------------------

        fused = {}

        # Dense candidates
        for rank, result in enumerate(
            dense_results,
            start=1,
        ):
            if not isinstance(result, dict):
                logger.warning(
                    "Skipping invalid dense candidate."
                )
                continue

            key = self._candidate_key(result)

            if key is None:
                logger.warning(
                    "Skipping dense candidate without "
                    "a stable source identity."
                )
                continue

            if key not in fused:
                fused[key] = dict(result)

                fused[key]["rrf_score"] = 0.0
                fused[key]["dense_rank"] = None
                fused[key]["lexical_rank"] = None
                fused[key]["retrieval_methods"] = []

            fused[key]["rrf_score"] += (
                1.0 / (self.rrf_k + rank)
            )

            fused[key]["dense_rank"] = rank

            if "dense" not in fused[key]["retrieval_methods"]:
                fused[key]["retrieval_methods"].append("dense")

        # Lexical candidates
        for rank, result in enumerate(
            lexical_results,
            start=1,
        ):
            if not isinstance(result, dict):
                logger.warning(
                    "Skipping invalid lexical candidate."
                )
                continue

            key = self._candidate_key(result)

            if key is None:
                logger.warning(
                    "Skipping lexical candidate without "
                    "a stable source identity."
                )
                continue

            if key not in fused:
                fused[key] = dict(result)

                fused[key]["rrf_score"] = 0.0
                fused[key]["dense_rank"] = None
                fused[key]["lexical_rank"] = None
                fused[key]["retrieval_methods"] = []

            fused[key]["rrf_score"] += (
                1.0 / (self.rrf_k + rank)
            )

            fused[key]["lexical_rank"] = rank

            fused[key]["bm25_score"] = result.get(
                "bm25_score"
            )

            if "lexical" not in fused[key]["retrieval_methods"]:
                fused[key]["retrieval_methods"].append("lexical")

        # --------------------------------------------------
        # 5. Sort by RRF score
        # --------------------------------------------------

        candidates = list(fused.values())

        candidates.sort(
            key=lambda item: item["rrf_score"],
            reverse=True,
        )

        # Return bounded RRF candidates WITHOUT heuristic reranking.
        candidates = candidates[:top_k]

        return {
            "results": candidates,
            "dense_status": dense_status,
            "lexical_status": lexical_status,
            "retrieval_status": retrieval_status,
        }

    # ======================================================
    # PUBLIC METHOD 1: PURE RRF RETRIEVAL
    # ======================================================

    def retrieve_fused_with_status(
        self,
        query,
        top_k=30,
        candidate_k=20,
    ):
        """
        Return pure RRF candidates and retrieval status.

        No heuristic reranking is applied.
        """

        return self._retrieve_fused_with_status(
            query=query,
            top_k=top_k,
            candidate_k=candidate_k,
        )

    def retrieve_fused(
        self,
        query,
        top_k=30,
        candidate_k=20,
    ):
        """
        Backward-independent list interface for pure RRF.
        """

        result = self.retrieve_fused_with_status(
            query=query,
            top_k=top_k,
            candidate_k=candidate_k,
        )

        return result["results"]

    # ======================================================
    # PUBLIC METHOD 2: EXISTING HYBRID WITH HEURISTIC RERANK
    # ======================================================

    def retrieve_with_status(
        self,
        query,
        top_k=5,
        candidate_k=None,
    ):
        """
        Backward-compatible hybrid retrieval.

        Performs:
        1. Dense retrieval
        2. Lexical retrieval
        3. RRF fusion
        4. Existing heuristic reranking

        Existing callers retain the same result structure.
        """

        if candidate_k is None:
            candidate_k = max(top_k * 4, 20)

        result = self._retrieve_fused_with_status(
            query=query,
            top_k=top_k,
            candidate_k=candidate_k,
        )

        candidates = result["results"]

        if not candidates:
            return result

        # Retain the existing heuristic reranking behaviour.
        candidates = self.rerank(
            query=query,
            candidates=candidates,
        )

        result["results"] = candidates[:top_k]

        return result

    def retrieve(
        self,
        query,
        top_k=5,
        candidate_k=None,
    ):
        """
        Backward-compatible list interface.

        Existing application callers still receive a list.
        """

        result = self.retrieve_with_status(
            query=query,
            top_k=top_k,
            candidate_k=candidate_k,
        )

        return result["results"]
