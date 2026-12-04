# Week 4 – Advanced RAG: Evaluation & Optimisation

## 1. Objective

Measure whether hybrid retrieval and cross-encoder reranking improve
evidence retrieval over the existing semantic retrieval pipeline.

The evaluation compares:
- Existing semantic retrieval
- Hybrid dense and lexical retrieval using Reciprocal Rank Fusion
- Hybrid RRF followed by cross-encoder reranking

The evaluation uses the reviewed Week 4 questions and passage-level
relevance judgements.

## 2. Evaluation Dataset

| Dataset item | Result |
|---|---|
| Original baseline questions | [ACTUAL COUNT] |
| Additional Week 4 questions | [ACTUAL COUNT] |
| Total evaluation questions | [ACTUAL COUNT] |
| Reviewed judgement records | [ACTUAL COUNT] |
| Pending judgement records | [ACTUAL COUNT] |
| Judged passage references | [ACTUAL COUNT] |

Dataset structural validation: [PASS / FAIL]

Dataset readiness validation: [READY / NOT READY]

## 3. Retrieval Configurations

### 3.1 Existing Semantic Retrieval

Existing FAISS-based semantic retrieval using the project's
existing embedding and vector-store implementation.

### 3.2 Hybrid RRF

Dense semantic retrieval and lexical BM25 retrieval are combined
using Reciprocal Rank Fusion.

### 3.3 Hybrid RRF + Cross-Encoder

The RRF-fused candidate passages are passed to the cross-encoder
reranking service. The final passages are selected from the
reranked candidates.

## 4. Evaluation Metrics

The following metrics are used:

- Precision@5
- Recall@5
- Mean Reciprocal Rank (MRR)
- nDCG@5
- Graded context relevance@5
- Source accuracy@5
- Retrieval latency
- Reranking latency
- Reranking fallback rate

Metric definitions and denominator conventions follow the
Week 4 evaluation metric implementation.

## 5. Quantitative Results

Insert the actual aggregate results from:

evaluation/results/week4_metrics.json

| Metric | Existing Semantic | Hybrid RRF | Hybrid RRF + Reranking |
|---|---:|---:|---:|
| Precision@5 | [ACTUAL] | [ACTUAL] | [ACTUAL] |
| Recall@5 | [ACTUAL] | [ACTUAL] | [ACTUAL] |
| MRR | [ACTUAL] | [ACTUAL] | [ACTUAL] |
| nDCG@5 | [ACTUAL] | [ACTUAL] | [ACTUAL] |
| Graded context relevance@5 | [ACTUAL] | [ACTUAL] | [ACTUAL] |
| Source accuracy@5 | [ACTUAL] | [ACTUAL] | [ACTUAL] |
| Retrieval latency | [ACTUAL] | [ACTUAL] | [ACTUAL] |
| Reranking latency | [N/A OR ACTUAL] | [N/A OR ACTUAL] | [ACTUAL] |
| Reranking fallback rate | [N/A] | [N/A] | [ACTUAL] |

### 5.1 Interpretation

[Explain which metrics improved, which remained unchanged,
and which declined. Distinguish retrieval quality from latency.]

## 6. Optimisation Experiments

Source:

evaluation/results/week4_optimisation.json

| Experiment | Configuration | Measured result | Decision |
|---|---|---|---|
| EXP-01 | Baseline configuration | [ACTUAL] | [DECISION] |
| EXP-02 | Increased candidate limits | [ACTUAL] | [DECISION] |
| EXP-03 | Reduced candidate limits | [ACTUAL] | [DECISION] |
| EXP-04 | RRF k = 80 | [ACTUAL] | [DECISION] |
| EXP-05 | RRF k = 40 | [ACTUAL] | [DECISION] |

Selected experiment: [ACTUAL SELECTION OR NOT CONCLUSIVE]

Recommended configuration: [ACTUAL CONFIGURATION OR NOT SELECTED]

Selection rationale:

[Explain the measured quality, latency, and fallback trade-offs.]

## 7. Technical Validation

| Validation area | Result |
|---|---|
| Week 4 dataset structural validation | [PASS / FAIL] |
| Week 4 dataset readiness check | [PASS / FAIL] |
| Week 4 metric unit tests | [PASS / FAIL] |
| Week 3 retrieval regression tests | [PASS / FAIL] |
| Week 4 hybrid retrieval tests | [PASS / FAIL] |
| Reranking failure and fallback tests | [PASS / FAIL] |
| Metadata and source preservation | [PASS / FAIL] |
| Citation regression tests | [PASS / FAIL / NOT PRESENT] |

## 8. Limitations

Document the limitations observed during this evaluation:

- The evaluation dataset contains a limited number of questions.
- Passage-level relevance judgements cover only the reviewed passages.
- Source accuracy depends on the quality and consistency of source metadata.
- Cross-encoder model loading may affect first-run latency.
- Fallback events, if any, can affect the measured reranking behaviour.
- Evaluation results apply to the questions and documents in this dataset;
  they do not establish universal retrieval performance.

Additional observed limitations:

[RECORD ACTUAL OBSERVATIONS]

## 9. Conclusion

[State whether hybrid retrieval improved retrieval quality compared
with existing semantic retrieval.]

[State whether cross-encoder reranking improved ranking quality
compared with hybrid RRF without reranking.]

[Discuss latency and fallback trade-offs.]

If the evidence does not establish a consistent improvement,
explicitly state that the results are inconclusive.

## 10. Week 5 Readiness

Week 4 establishes an evaluated retrieval pipeline and preserves
the evidence needed to support subsequent document analysis.

Week 5 – Schema-Based Structured Information Extraction can proceed
when:

- The Week 4 evaluation dataset is validated and ready.
- Retrieval and reranking regression tests pass.
- Evaluation outputs are preserved.
- The selected retrieval configuration is documented, or the
  absence of a conclusive selection is explicitly recorded.
- Existing document metadata and source traceability are preserved.

Week 5 readiness: [READY / BLOCKED]

Outstanding items:

[RECORD ACTUAL BLOCKERS OR WRITE NONE]
