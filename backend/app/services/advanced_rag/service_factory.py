"""
Creates the Week 3 Advanced RAG service.

The cross-encoder is shared and loaded lazily.
The hybrid retriever is constructed for the current
metadata/vector-store state.
"""

from functools import lru_cache

from app.services.retriever import Retriever
from app.services.metadata_store import MetadataStore
from app.services.hybrid_retriever import HybridRetriever

from app.services.advanced_rag.reranking_service import (
    RerankingService,
)

from app.services.advanced_rag.advanced_rag_service import (
    AdvancedRAGService,
)


@lru_cache(maxsize=1)
def get_reranking_service():

    return RerankingService(
        model_name=(
            "cross-encoder/ms-marco-MiniLM-L-6-v2"
        ),
        max_candidates=30,
        enabled=True,
    )


def create_advanced_rag_service():

    metadata_store = MetadataStore()

    dense_retriever = Retriever()

    hybrid_retriever = HybridRetriever(
        dense_retriever=dense_retriever,
        metadata_store=metadata_store,
        rrf_k=60,
    )

    return AdvancedRAGService(
        hybrid_retriever=hybrid_retriever,
        reranker=get_reranking_service(),
    )