# ==============================================================
# MODULE: DOCUMENT RETRIEVER
# PURPOSE: Retrieve relevant chunks and suppress unrelated documents
# ==============================================================


# ==============================================================
# SECTION 01 - IMPORTS
# ==============================================================

from collections import defaultdict

from app.services.embedding_service import EmbeddingService
from app.services.vector_store import VectorStore
from app.services.metadata_store import MetadataStore


# ==============================================================
# SECTION 02 - RETRIEVER CLASS
# ==============================================================
# Retrieval stages:
# 1. Embed the query.
# 2. Retrieve a larger candidate set from FAISS.
# 3. Match each vector with its metadata.
# 4. Establish a relevance cutoff relative to the best match.
# 5. Return only chunks within that cutoff.
# ==============================================================

class Retriever:
    """
    Retrieve relevant chunks and suppress unrelated documents.

    Retrieval stages:
    1. Embed the query.
    2. Retrieve a larger candidate set from FAISS.
    3. Match each vector with its metadata.
    4. Establish a relevance cutoff relative to the best match.
    5. Return only chunks within that cutoff.
    """

    # ==========================================================
    # SECTION 03 - RETRIEVAL CONFIGURATION
    # ==============================================================

    CANDIDATE_MULTIPLIER = 8

    # A chunk must be within this distance of the best match.
    # This is an initial value to validate against real queries.
    RELATIVE_DISTANCE_MARGIN = 0.45

    # ==========================================================
    # SECTION 04 - INITIALIZE RETRIEVER
    # ==============================================================

    def __init__(
        self,
        vector_store: VectorStore | None = None,
        metadata_store: MetadataStore | None = None,
    ):

        # ------------------------------------------------------
        # Initialize Vector Store
        # ------------------------------------------------------

        self.vector_store = (
            vector_store
            if vector_store is not None
            else VectorStore()
        )

        # ------------------------------------------------------
        # Initialize Metadata Store
        # ------------------------------------------------------

        self.metadata_store = (
            metadata_store
            if metadata_store is not None
            else MetadataStore()
        )

    # ==========================================================
    # SECTION 05 - RETRIEVE RELEVANT DOCUMENT CHUNKS
    # ==============================================================

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[dict]:

        # ------------------------------------------------------
        # STEP 1 - VALIDATE QUERY AND RESULT LIMIT
        # ------------------------------------------------------

        if not query or not query.strip() or top_k <= 0:
            return []

        # ------------------------------------------------------
        # STEP 2 - CHECK VECTOR STORE
        # ------------------------------------------------------

        total_vectors = self.vector_store.total_vectors()

        if total_vectors == 0:
            return []

        # ------------------------------------------------------
        # STEP 3 - GENERATE QUERY EMBEDDING
        # ------------------------------------------------------

        query_embedding = EmbeddingService.generate_embedding(
            query.strip()
        )

        # ------------------------------------------------------
        # STEP 4 - DETERMINE CANDIDATE COUNT
        # ------------------------------------------------------

        candidate_k = min(
            total_vectors,
            max(
                top_k * self.CANDIDATE_MULTIPLIER,
                top_k,
            ),
        )

        # ------------------------------------------------------
        # STEP 5 - SEARCH FAISS VECTOR STORE
        # ------------------------------------------------------

        results = self.vector_store.search(
            query_embedding,
            candidate_k,
        )

        # ------------------------------------------------------
        # STEP 6 - INITIALIZE CANDIDATE COLLECTIONS
        # ------------------------------------------------------

        candidates = []

        document_best_distance = defaultdict(
            lambda: float("inf")
        )

        # ======================================================
        # SECTION 06 - PROCESS SEARCH RESULTS AND MATCH METADATA
        # ==============================================================

        for result in results:

            # --------------------------------------------------
            # STEP 6.1 - EXTRACT VECTOR ID AND DISTANCE
            # --------------------------------------------------

            vector_id = result.get("vector_id")
            distance = result.get("distance")

            if vector_id is None or distance is None:
                continue

            # --------------------------------------------------
            # STEP 6.2 - RETRIEVE VECTOR METADATA
            # --------------------------------------------------

            metadata = self.metadata_store.get(vector_id)

            if not metadata:
                continue

            # --------------------------------------------------
            # STEP 6.3 - VALIDATE CHUNK TEXT
            # --------------------------------------------------

            text = str(
                metadata.get("text", "")
            ).strip()

            if not text:
                continue

            # --------------------------------------------------
            # STEP 6.4 - IDENTIFY SOURCE DOCUMENT
            # --------------------------------------------------

            document = (
                metadata.get("document")
                or metadata.get("source")
                or "Unknown document"
            )

            distance = float(distance)

            # --------------------------------------------------
            # STEP 6.5 - BUILD CANDIDATE CHUNK
            # --------------------------------------------------

            candidate = {
                "vector_id": vector_id,
                "chunk_id": metadata.get("chunk_id"),
                "document": document,
                "source": metadata.get("source", document),
                "page": metadata.get("page", 1),
                "text": text,
                "distance": distance,
                "start_index": metadata.get("start_index"),
                "end_index": metadata.get("end_index"),
                "chunk_length": metadata.get(
                    "chunk_length",
                    len(text),
                ),
            }

            candidates.append(candidate)

            # --------------------------------------------------
            # STEP 6.6 - TRACK BEST DISTANCE PER DOCUMENT
            # --------------------------------------------------

            document_best_distance[document] = min(
                document_best_distance[document],
                distance,
            )

        # ======================================================
        # SECTION 07 - HANDLE EMPTY CANDIDATE RESULTS
        # ==============================================================

        if not candidates:
            return []

        # ======================================================
        # SECTION 08 - CALCULATE RELEVANCE CUTOFF
        # ==============================================================

        # Find the strongest match across all candidate chunks.

        best_distance = min(
            candidate["distance"]
            for candidate in candidates
        )

        # Keep candidates within the configured distance margin.

        cutoff = (
            best_distance
            + self.RELATIVE_DISTANCE_MARGIN
        )

        # ======================================================
        # SECTION 09 - FILTER IRRELEVANT CHUNKS AND DOCUMENTS
        # ==============================================================

        filtered = [
            candidate
            for candidate in candidates
            if (
                candidate["distance"] <= cutoff
                and document_best_distance[
                    candidate["document"]
                ] <= cutoff
            )
        ]

        # ======================================================
        # SECTION 10 - SORT RESULTS BY RELEVANCE
        # ==============================================================

        filtered.sort(
            key=lambda candidate: candidate["distance"]
        )

        # ======================================================
        # SECTION 11 - RETURN TOP-K RELEVANT CHUNKS
        # ==============================================================

        return filtered[:top_k]