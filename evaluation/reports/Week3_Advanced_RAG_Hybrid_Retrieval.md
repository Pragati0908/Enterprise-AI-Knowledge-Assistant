# Enterprise AI Decision Intelligence & Agentic Document Analysis Platform

## Weekly Progress Report – Week 3

**Project:** Enterprise AI Decision Intelligence & Agentic Document Analysis Platform  
**Reporting Period:** Week 3  
**Focus Area:** Advanced RAG – Hybrid Retrieval, Bounded Reranking and Pipeline Integration  
**Project branch:** `project-2-decision-intelligence`

---

## 1. Week 3 Objective

The objective of Week 3 is to extend the existing Enterprise AI Knowledge Assistant retrieval pipeline so that it can retrieve both semantically relevant passages and exact keyword/identifier matches, combine these candidates, rerank them for query relevance, and preserve the original document and passage references.

The implementation is incremental. It reuses the existing FastAPI backend, Streamlit frontend, embedding service, FAISS index, metadata store, RAG answer-generation implementation and citation mechanism. It does not replace the existing vector database or create a second LLM provider.

## 2. Existing Architecture and Implementation Boundaries

The existing retrieval foundation includes:

- FastAPI backend and Streamlit frontend.
- Existing `Retriever.retrieve(query, top_k)` implementation.
- Sentence Transformer embedding model `all-MiniLM-L6-v2` with 384-dimensional embeddings.
- Existing FAISS `IndexFlatL2` vector index.
- Existing `MetadataStore` and positional vector-to-metadata mapping.
- Existing `CitationService`.
- Existing search endpoint `POST /search`.
- Existing API client and Streamlit search/chat components.

The Week 3 implementation preserves the following metadata wherever available:

- `vector_id`
- `chunk_id`
- `document`
- `source`
- `page`
- `text`
- Existing source offsets and other metadata fields

The production retriever interfaces are:

| Component | Actual interface |
|---|---|
| `Retriever` | `retrieve(query, top_k)` |
| `LexicalRetriever` | `retrieve(query, top_k)` |
| `HybridRetriever` | `retrieve(query, top_k=5, candidate_k=None)` |

The lexical and hybrid retrievers are located in `backend/app/services/`. They are not duplicated under `advanced_rag`.

**Data protection:** Week 3 does not require rebuilding FAISS, reordering metadata, resetting the vector store, changing embedding dimensions, or modifying the existing SQLite schema.

## 3. Activities Completed – Days 1 to 3

The following Day 1–3 work is treated as completed for this report, subject to the project's recorded test and comparison outputs.

### 3.1 Day 1 – Existing Retrieval Assessment and Baseline

- Reviewed the existing semantic retrieval path and its relationship with FAISS and the metadata store.
- Added the advanced retrieval metrics and semantic retrieval adapter under `backend/app/services/advanced_rag/`.
- Prepared the fixed evaluation question set in `evaluation/datasets/baseline_questions.jsonl`.
- Prepared the semantic baseline execution script.
- Kept the existing dense retrieval implementation intact.
- Added focused tests for retrieval metrics and the semantic adapter.

### 3.2 Day 2 – BM25 Lexical Retrieval

- Used the existing `backend/app/services/lexical_retriever.py` implementation.
- Implemented dependency-free BM25 scoring using the existing metadata records.
- Preserved original source metadata and added `bm25_score` to matching results.
- Retained identifiers, numbers, dates, monetary amounts and business terms in tokenisation.
- Added tests for invoice and purchase-order identifiers, vendor names, financial amounts, payment terms, empty queries, top-k limits, score values and metadata preservation.

The actual public method is `LexicalRetriever.retrieve(query, top_k)`. Tests and diagnostic scripts must call `retrieve()`, not `search()`.

### 3.3 Day 3 – Hybrid Retrieval and Reciprocal Rank Fusion

- Reused the existing dense `Retriever`.
- Combined dense and BM25 candidates through the existing `HybridRetriever`.
- Used Reciprocal Rank Fusion (RRF), with an initial RRF constant of 60.
- Deduplicated candidates using stable passage identity.
- Retained original source metadata and retrieval ranking information.
- Kept the existing lightweight heuristic reranking stage.
- Prepared the dense-versus-hybrid comparison workflow.

The RRF score is calculated from ranks rather than directly adding raw dense and BM25 scores:

\[
RRF(d) = \sum_{r \in R} \frac{1}{k + rank_r(d)}
\]

The initial value `k = 60` is an engineering default and is not claimed to be optimal.

## 4. Day 4 – Bounded Cross-Encoder Reranking

### 4.1 Objective

Improve the ordering of the bounded candidate set returned by hybrid retrieval. The cross-encoder evaluates the query and each passage together and assigns a relevance score.

### 4.2 Initial configuration

| Parameter | Initial value |
|---|---:|
| Dense candidates | 20 |
| Lexical candidates | 20 |
| Maximum fused candidates | 30 |
| Maximum reranked candidates | 30 |
| Final passages | 5 |
| RRF constant | 60 |
| Cross-encoder | `cross-encoder/ms-marco-MiniLM-L-6-v2` |

These are initial engineering settings. Week 4 will measure and tune them.

### 4.3 Reranking service

Create `backend/app/services/advanced_rag/reranking_service.py`.

The service provides:

- Lazy cross-encoder loading.
- Candidate bounding.
- Query–passage pair scoring.
- Score-count and finite-score validation.
- Original metadata preservation.
- Safe fallback to the original hybrid order.
- Explicit statuses: `success`, `fallback`, `disabled`, and `not_run`.
- Logging of model loading and inference failures.

The service exposes:

- `rerank(query, candidates, top_k)` – backward-friendly list result.
- `rerank_with_status(query, candidates, top_k)` – result list and status.

The cross-encoder is optional. Failure to load or execute it must not make the hybrid retriever unavailable.

### 4.4 Reranking tests

Create `backend/tests/advanced_rag/test_reranking.py`.

Test coverage:

- Correct ordering from mocked cross-encoder scores.
- Candidate limit enforcement.
- Source metadata preservation.
- Model loading/inference failure fallback.
- Unexpected score count fallback.
- Invalid candidate text fallback.
- Disabled reranking.
- Empty candidate handling.
- No model call for an empty query.

The tests use a mocked model and do not require a network download.

## 5. Day 5 – Hybrid Retrieval Orchestration and Reliability

### 5.1 Independent dense and lexical failure handling

Extend `backend/app/services/hybrid_retriever.py` with `retrieve_with_status()` while retaining the original `retrieve()` method and its list return type.

The new method attempts dense and lexical retrieval independently.

| Situation | Expected behaviour |
|---|---|
| Dense retrieval fails | Continue with BM25 |
| BM25 fails | Continue with dense retrieval |
| Both fail | Return no candidates and report both failures |
| One method returns no matches | Use candidates from the other method |
| Both return no matches | Report an empty result, not a service exception |
| Same passage occurs in both lists | Fuse it once |
| Candidate has no stable identity | Exclude it from fusion and log the issue |

The status-aware method returns:

- `results`
- `dense_status`
- `lexical_status`
- `retrieval_status`

The existing `retrieve()` interface continues returning only the results list so existing callers remain compatible.

### 5.2 Advanced RAG orchestration

Create `backend/app/services/advanced_rag/advanced_rag_service.py`.

The orchestration service coordinates:

1. Hybrid retrieval.
2. Independent dense and lexical statuses.
3. Cross-encoder reranking.
4. Final evidence selection.
5. Observable execution status.

The orchestration response contains:

```json
{
  "results": [],
  "retrieval_status": "success",
  "dense_status": "success",
  "lexical_status": "success",
  "reranking_status": "success"
}
```

The statuses distinguish a successful empty search from an actual retrieval failure.

### 5.3 Service lifecycle

Create `backend/app/services/advanced_rag/service_factory.py`.

- Construct the hybrid retriever using the existing `Retriever` and `MetadataStore`.
- Share the `RerankingService` through a cached factory.
- Load the cross-encoder lazily.
- Avoid repeatedly loading the cross-encoder for each request.
- Preserve the existing behaviour that reloads current retrieval data where required.

The metadata store is working-directory-sensitive in the existing project. Run backend commands from the `backend` directory unless the relevant path is explicitly configured.

## 6. Backend and Frontend Integration

### 6.1 Backend

Integrate the new service at the existing retrieval call site. Preserve:

- Existing FastAPI routes and request models.
- Existing response models and field names.
- Authentication.
- Existing analytics.
- Existing citation creation and formatting.
- Existing LLM provider and answer-generation function.

The existing `/search` endpoint remains `POST /search`. Replace only the retrieval construction/call at the appropriate point; do not replace the entire endpoint or create a duplicate route.

The existing chat workflow should pass the final evidence from `AdvancedRAGService` to its existing answer-generation function. Do not create a second LLM provider or a duplicate chat endpoint.

Lexical-only results may not contain a dense `distance` score. Do not fabricate a distance from BM25 or RRF. Preserve the API's declared response contract and map an absent distance only if the response model permits it.

### 6.2 Citation and evidence integrity

Reranking changes order only. It must not rewrite:

- Original passage text.
- `vector_id`.
- `chunk_id`.
- Document/source fields.
- Page references.
- Source offsets or evidence references.

The LLM must not generate document IDs, chunk IDs or page numbers. The existing Week 2 citation mechanism remains responsible for resolving source references.

### 6.3 Streamlit frontend

The existing frontend structure includes `frontend/app.py`, `frontend/api_client.py` and components for chat and search.

- Keep retrieval and cross-encoder inference in the backend.
- Keep the existing `search_embeddings(query, top_k)` API client usage.
- Preserve the existing frontend request/response contract.
- Continue displaying document, page, source, chunk, citation and passage information.
- Display retrieval/reranking status only if the backend deliberately exposes those fields through the existing response model.

No Sentence Transformers dependency is required in the Streamlit frontend.

## 7. Testing and Validation Plan

Run targeted Week 3 tests from the `backend` directory:

```powershell
python -m pytest `
    .\tests\advanced_rag\test_retrieval_metrics.py `
    .\tests\advanced_rag\test_retrieval_adapter.py `
    .\tests\advanced_rag\test_reranking.py `
    .\tests\advanced_rag\test_advanced_rag.py `
    .\tests\advanced_rag\test_hybrid_failure_handling.py `
    .\tests\test_lexical_retriever.py `
    .\tests\test_hybrid_retriever.py `
    -v
```

Run relevant Week 2 regression tests for:

- Metadata extraction.
- Entity extraction.
- Document-level traceability.
- Passage-level traceability.
- Citation resolution.

Do not run the full backend suite when unrelated sample-file collection errors are known. Do not rebuild the FAISS index for Week 3.

### Business validation scenario

Query:

> Compare the invoice unit price against the corresponding purchase order unit price. Identify the exact difference and provide supporting document references.

Expected sample-document facts:

| Source | Unit price |
|---|---:|
| `INV-1001.docx` | INR 1,200 |
| `PO-1001.docx` | INR 1,000 |
| Difference | INR 200 per unit |
| Quantity | 100 units |
| Total difference | INR 20,000 |

The compliance document specifies a maximum approved unit price of INR 1,000. The invoice exceeds that stated limit. The supplied documents do not establish whether separate approval was obtained; the system must not claim that approval definitely did not occur.

The final answer must cite the invoice, purchase order and compliance evidence separately.

## 8. Evaluation and Comparison

Create or update `evaluation/results/week3_hybrid_comparison.json`.

Compare:

1. Existing semantic retrieval.
2. Hybrid RRF.
3. Hybrid RRF plus cross-encoder reranking.

Use the same fixed questions and reviewed relevance labels for all configurations.

Measure, where valid labels exist:

- Precision@5.
- Recall@5.
- Mean Reciprocal Rank (MRR).
- nDCG@5.

The current dataset's source-document labels must not be presented as verified passage-level relevance judgements. Until exact relevant chunk IDs are reviewed, report any source-document-based measurement as a document-level relevance approximation. Do not invent metric values or claim improvement without measured evidence.

## 9. Week 3 Deliverables

| Deliverable | Location |
|---|---|
| Retrieval metrics | `backend/app/services/advanced_rag/retrieval_metrics.py` |
| Semantic adapter | `backend/app/services/advanced_rag/retrieval_adapter.py` |
| BM25 lexical retrieval | `backend/app/services/lexical_retriever.py` |
| Hybrid retrieval | `backend/app/services/hybrid_retriever.py` |
| Cross-encoder reranking | `backend/app/services/advanced_rag/reranking_service.py` |
| Advanced RAG orchestration | `backend/app/services/advanced_rag/advanced_rag_service.py` |
| Service factory | `backend/app/services/advanced_rag/service_factory.py` |
| Focused tests | `backend/tests/advanced_rag/` and existing retriever test files |
| Evaluation dataset | `evaluation/datasets/baseline_questions.jsonl` |
| Baseline results | `evaluation/results/week3_baseline.json` |
| Hybrid comparison | `evaluation/results/week3_hybrid_comparison.json` |

## 10. Acceptance Criteria

Week 3 can be marked complete after verification that:

- Existing FAISS and metadata alignment remain intact.
- Dense and lexical retrieval work independently.
- Hybrid fusion deduplicates passages and preserves source mapping.
- Cross-encoder reranking is bounded.
- Cross-encoder failures preserve the original hybrid ranking.
- Dense or lexical failure does not unnecessarily disable the other retrieval method.
- Reranking and retrieval statuses are observable.
- Existing citations and API contracts remain functional.
- Focused Week 3 tests and relevant Week 2 regression tests pass.
- The invoice-versus-purchase-order scenario returns traceable evidence.
- The three retrieval configurations are compared using actual results and reviewed relevance labels.
- Changes are committed on `project-2-decision-intelligence`.

## 11. Git Review and Commit

Verify the active branch:

```powershell
git branch --show-current
```

Review changes:

```powershell
git status
git diff --stat
git diff
```

Stage only reviewed Week 3 files. Do not stage unrelated changes.

After all acceptance criteria pass:

```powershell
git commit -m "Complete Week 3 hybrid retrieval and bounded reranking"
git push origin project-2-decision-intelligence
```

## 12. Overall Assessment and Next Week

Week 3 extends the existing semantic retrieval foundation with lexical matching, rank fusion, bounded cross-encoder reranking and independent failure handling. It establishes a more reliable evidence-retrieval layer for downstream comparison, risk detection and verification agents.

Implementation status must be reported from actual test and integration results. Planned Day 4/Day 5 work must not be described as completed until the corresponding code, tests and application validation have succeeded.

### Plan for Week 4 – Advanced RAG Evaluation and Optimisation

The next phase will focus on systematic retrieval evaluation and optimisation:

1. Review and validate query-level relevance judgements.
2. Establish reliable passage-level ground truth.
3. Compare semantic, lexical, hybrid and reranked retrieval.
4. Measure Precision@K, Recall@K, MRR and nDCG.
5. Evaluate candidate limits, RRF constant and reranking impact.
6. Analyse latency, model loading, memory use and failure rates.
7. Tune retrieval configuration using measured evidence.
8. Document limitations and establish a repeatable evaluation process.

**Roadmap position:** Week 1 – Planning and Architecture; Week 2 – Advanced Document Intelligence and Traceability; Week 3 – Advanced RAG and Hybrid Retrieval; Week 4 – Retrieval Evaluation and Optimisation; subsequent weeks continue with structured extraction, comparison, risk detection, verification, agentic workflows, governance, Power BI and final integration.
