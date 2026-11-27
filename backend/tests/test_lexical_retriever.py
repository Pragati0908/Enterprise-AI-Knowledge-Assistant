import pytest

from app.services.lexical_retriever import LexicalRetriever


class FakeMetadataStore:
    """
    Supplies existing-style metadata records to the lexical retriever.

    No real metadata file or FAISS index is modified.
    """

    def __init__(self, records):
        self.records = records

    def get_all(self):
        return self.records


@pytest.fixture
def sample_records():
    return [
        {
            "vector_id": 0,
            "document": "INV-1001.docx",
            "source": "INV-1001.docx",
            "chunk_id": "chunk-invoice-001",
            "page": 1,
            "text": (
                "Invoice INV-1001 from XYZ Supplies "
                "has a unit price of INR 1200."
            ),
            "start_index": 0,
            "end_index": 90,
        },
        {
            "vector_id": 1,
            "document": "PO-1001.docx",
            "source": "PO-1001.docx",
            "chunk_id": "chunk-po-001",
            "page": 1,
            "text": (
                "Purchase order PO-1001 from XYZ Supplies "
                "specifies a unit price of INR 1000."
            ),
            "start_index": 0,
            "end_index": 95,
        },
        {
            "vector_id": 2,
            "document": "CT-1001.docx",
            "source": "CT-1001.docx",
            "chunk_id": "chunk-contract-001",
            "page": 1,
            "text": (
                "The contract specifies payment terms "
                "of 30 days for XYZ Supplies."
            ),
            "start_index": 0,
            "end_index": 80,
        },
    ]


@pytest.fixture
def lexical_retriever(sample_records):
    metadata_store = FakeMetadataStore(sample_records)

    return LexicalRetriever(
        metadata_store=metadata_store
    )


def test_exact_invoice_identifier(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="INV-1001",
        top_k=5,
    )

    assert results
    assert results[0]["chunk_id"] == "chunk-invoice-001"
    assert results[0]["document"] == "INV-1001.docx"


def test_exact_purchase_order_identifier(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="PO-1001",
        top_k=5,
    )

    assert results
    assert results[0]["chunk_id"] == "chunk-po-001"


def test_vendor_name_retrieval(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="XYZ Supplies",
        top_k=5,
    )

    assert results

    returned_documents = {
        result["document"]
        for result in results
    }

    assert "INV-1001.docx" in returned_documents
    assert "PO-1001.docx" in returned_documents


def test_financial_amount_retrieval(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="INR 1200",
        top_k=5,
    )

    assert results
    assert results[0]["chunk_id"] == "chunk-invoice-001"


def test_payment_terms_retrieval(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="payment terms 30 days",
        top_k=5,
    )

    assert results
    assert results[0]["chunk_id"] == "chunk-contract-001"


def test_empty_query_returns_empty_results(lexical_retriever):
    assert lexical_retriever.retrieve("") == []
    assert lexical_retriever.retrieve("   ") == []


def test_top_k_limits_results(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="XYZ Supplies",
        top_k=1,
    )

    assert len(results) <= 1


def test_invalid_top_k_raises_value_error(lexical_retriever):
    with pytest.raises(ValueError, match="top_k must be greater than zero"):
        lexical_retriever.retrieve(
            query="XYZ Supplies",
            top_k=0,
        )


def test_original_source_metadata_is_preserved(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="INV-1001",
        top_k=5,
    )

    assert results

    result = results[0]

    assert result["vector_id"] == 0
    assert result["chunk_id"] == "chunk-invoice-001"
    assert result["document"] == "INV-1001.docx"
    assert result["source"] == "INV-1001.docx"
    assert result["page"] == 1
    assert "INV-1001" in result["text"]

    assert "bm25_score" in result


def test_lexical_scores_are_numeric(lexical_retriever):
    results = lexical_retriever.retrieve(
        query="INV-1001",
        top_k=5,
    )

    assert results

    for result in results:
        assert isinstance(result["bm25_score"], (int, float))
        assert result["bm25_score"] > 0


def test_missing_metadata_returns_empty_results():
    metadata_store = FakeMetadataStore([])

    retriever = LexicalRetriever(
        metadata_store=metadata_store
    )

    assert retriever.retrieve(
        query="INV-1001",
        top_k=5,
    ) == []
