@'
# Project 2 - Specialised AI Agent Design

## 1. Objective

Design six specialised AI components that cooperate in a
controlled document decision-intelligence workflow.

The agents will reuse suitable Project 1 capabilities and introduce
new Project 2 analysis, risk, verification and reporting functionality.

This document describes the design only. It does not implement
or execute the agents.

## 2. Agent Architecture

1. Document Agent
2. Retrieval Agent
3. Analysis Agent
4. Risk Agent
5. Verification Agent
6. Report Agent

A workflow controller coordinates the six agents.
The controller is not a seventh agent.

## 3. Document Agent

Objective:
Understand documents and organise their extracted information.

Input:
- Task ID
- Document identifiers
- Document types, if known
- Available document metadata

Processing:
- Reuse existing document parsing and OCR.
- Identify document type.
- Extract entities and key business fields.
- Identify missing and ambiguous fields.
- Preserve document and passage references.

Output:
- Document identifier
- Document type
- Summary
- Extracted entities
- Key fields
- Missing fields
- Source references
- Processing status

Reuse from Project 1:
- Upload
- Parsing
- OCR
- Metadata
- Chunking
- Structured extraction

Limitations:
- Must not invent missing values.
- Must not make final risk decisions.
- Must preserve source traceability.

## 4. Retrieval Agent

Objective:
Retrieve source passages relevant to a query or finding.

Input:
- Task ID
- Query or evidence requirement
- Document identifiers
- Retrieval parameters

Processing:
- Reuse existing embedding and FAISS functionality.
- Apply document and metadata filters.
- Retrieve relevant passages.
- Support future hybrid retrieval and reranking.
- Preserve source references.

Output:
- Evidence identifiers
- Document identifiers
- Page and chunk references
- Source text
- Retrieval scores
- Retrieval status

Reuse from Project 1:
- Embeddings
- FAISS
- Chunk metadata
- RAG retrieval

Limitations:
- Must not invent source passages.
- Must respect document permissions.
- Must report insufficient evidence.

## 5. Analysis Agent

Objective:
Identify facts, discrepancies, changes, missing information
and contradictions across documents.

Input:
- Task ID
- Structured document information
- Retrieved evidence
- Applicable comparison fields

Processing:
- Match corresponding fields.
- Compare values.
- Identify additions, removals and modifications.
- Identify contradictions.
- Calculate numerical differences using application logic.
- Associate findings with evidence.

Output:
- Finding identifier
- Finding type
- Field name
- Compared values
- Difference
- Evidence references
- Analysis status

Reuse from Project 1:
- Structured extraction
- LLM integration
- Retrieved document content

New functionality:
- Cross-document comparison
- Structured findings

Limitations:
- Must not invent values.
- Must not treat missing values as zero.
- Must not make final risk decisions.

## 6. Risk Agent

Objective:
Assess findings against applicable business and compliance rules.

Input:
- Task ID
- Structured findings
- Applicable policies
- Business rules

Processing:
- Identify risk category.
- Evaluate applicable rules.
- Calculate or determine severity using defined rules.
- Identify financial or operational impact.
- Recommend an action.
- Flag findings requiring human review.

Output:
- Risk category
- Severity
- Risk description
- Financial impact, where applicable
- Recommended action
- Review requirement
- Rule references

Reuse from Project 1:
- Document access
- Retrieval
- Authentication and permissions

New functionality:
- Risk detection
- Risk classification
- Rule-based assessment

Limitations:
- Must not invent policy requirements.
- Must not make unsupported severity decisions.
- Must not approve payments or business transactions.

## 7. Verification Agent

Objective:
Independently verify whether findings are supported by source evidence.

Input:
- Task ID
- Finding identifier
- Claim
- Source evidence
- Expected values, where applicable

Processing:
- Access original source passages.
- Check the claim against the evidence.
- Identify conflicting or missing evidence.
- Validate numerical calculations.
- Assign a verification status.
- Explain the verification outcome.

Output:
- Verification status
- Confidence estimate
- Explanation
- Evidence references
- Verification status details

Allowed statuses:
- supported
- partially_supported
- unsupported
- inconclusive

Reuse from Project 1:
- RAG retrieval
- Document content
- Source metadata
- LLM service

New functionality:
- Independent claim verification
- Evidence-grounding assessment

Limitations:
- Must not blindly accept another agent's conclusions.
- Must not treat confidence as proof.
- Must flag unsupported claims.

## 8. Report Agent

Objective:
Generate a structured decision-support report from verified findings.

Input:
- Task ID
- Analysed documents
- Findings
- Risk assessments
- Verification results
- Evidence references

Processing:
- Summarise analysed documents.
- Present verified findings.
- Present risk severity and financial impact.
- Include source evidence references.
- Separate facts from AI interpretation.
- Provide recommendations.
- Flag findings requiring human review.

Output:
- Report title
- Documents analysed
- Findings summary
- Risk summary
- Financial impact
- Evidence references
- Recommendations
- Human review requirement

Reuse from Project 1:
- Existing frontend and reporting capabilities where suitable.

New functionality:
- Evidence-backed decision reporting.

Limitations:
- Must not introduce unsupported claims.
- Must not present unverified findings as verified.
- Must not claim human approval before review.

## 9. Workflow Controller

Responsibilities:
1. Create and track task IDs.
2. Start agents in the defined order.
3. Validate agent outputs.
4. Pass outputs to the next agent.
5. Record agent inputs and outputs.
6. Track execution time and errors.
7. Handle missing or insufficient evidence.
8. Control retries and failure handling.
9. Send verified results to the Report Agent.
10. Make the report available for human review.

## 10. Agent Communication

Document Agent -> Retrieval Agent:
Document information and extracted fields.

Retrieval Agent -> Analysis Agent:
Relevant passages and evidence references.

Analysis Agent -> Risk Agent:
Structured findings and evidence references.

Risk Agent -> Verification Agent:
Risk assessments and original findings.

Verification Agent -> Report Agent:
Verified findings and verification explanations.

Report Agent -> Human Review:
Decision-support report.

## 11. Common Execution Statuses

- queued
- running
- completed
- failed
- awaiting_review

## 12. Failure Handling

- Parsing failure: record the document failure.
- Missing field: preserve it as missing.
- Insufficient retrieval: flag insufficient evidence.
- Analysis failure: do not invent findings.
- Missing policy: do not invent risk rules.
- Verification failure: do not mark a finding verified.
- Report failure: preserve completed agent results.

## 13. Traceability Requirements

Every finding should retain:
- Task identifier
- Agent identifier
- Source document identifier
- Evidence or passage reference
- Processing status
- Relevant output
- Error information, if any

## 14. Human Decision Boundary

AI agents provide findings, evidence and recommendations.

Human reviewers make the final approval, rejection or modification
for findings requiring human review.

Human decisions must be recorded separately from AI outputs.

## 15. Implementation Principles

- Reuse Project 1 services where suitable.
- Do not duplicate existing parsing or embedding functionality.
- Use structured inputs and outputs.
- Validate agent responses.
- Preserve evidence traceability.
- Apply business rules deterministically where possible.
- Keep agents independently testable.
- Do not trust LLM outputs without verification.
- Implement only after inspecting the existing project structure.
'@ | Set-Content -Path ".\project_docs\agent_design.md" -Encoding utf8