@'
# Project 2 - FastAPI Endpoint Design

## 1. Purpose

This document defines proposed API endpoints for the Enterprise AI
Decision Intelligence and Agentic Document Analysis Platform.

These endpoints extend the existing FastAPI application.

They are design targets and must be checked against existing routes
before implementation. Existing endpoints must not be duplicated
or renamed.

## 2. API conventions

- Request and response format: JSON
- Authentication: existing application authentication
- Authorization: role and document permission checks
- Validation: Pydantic request and response models
- Error format: consistent JSON error responses
- Sensitive actions: audit logging
- Long-running workflows: task ID and status tracking

## 3. Proposed endpoints

### 3.1 Document comparison

Method: POST
Path: /analysis/compare

Purpose:
Compare two authorised documents.

Request:
{
  "document_a": "PO-1001",
  "document_b": "INV-1001",
  "comparison_type": "financial"
}

Response:
{
  "comparison_id": 1,
  "status": "completed",
  "findings": []
}

Permissions:
User must have access to both documents.

Possible errors:
- 400: Invalid comparison request
- 401: Unauthenticated
- 403: Document access denied
- 404: Document not found
- 422: Invalid input fields
- 500: Comparison processing failure

### 3.2 Retrieve comparison

Method: GET
Path: /analysis/comparisons/{id}

Purpose:
Retrieve a saved comparison and its findings.

Permissions:
User must be authorised to access the comparison and its documents.

Possible errors:
- 401: Unauthenticated
- 403: Access denied
- 404: Comparison not found

### 3.3 Schema-based extraction

Method: POST
Path: /analysis/extract

Purpose:
Extract structured fields using a supplied schema.

Request:
{
  "document_id": "INV-1001",
  "schema": {
    "invoice_number": "string",
    "total_amount": "number"
  }
}

Response:
{
  "document_id": "INV-1001",
  "extracted_data": {},
  "validation_status": "valid",
  "missing_fields": [],
  "ambiguous_fields": []
}

Permissions:
User must have access to the document.

Possible errors:
- 400: Invalid schema
- 401: Unauthenticated
- 403: Access denied
- 404: Document not found
- 422: Invalid extraction request

### 3.4 Risk detection

Method: POST
Path: /risks/detect

Purpose:
Identify financial, contractual, compliance and other business risks.

Request:
{
  "document_id": "INV-1001",
  "risk_categories": ["financial", "compliance"]
}

Response:
{
  "document_id": "INV-1001",
  "risks": []
}

Permissions:
User must have access to the document.

Possible errors:
- 401: Unauthenticated
- 403: Access denied
- 404: Document not found
- 422: Invalid request

### 3.5 Retrieve risks

Method: GET
Path: /risks/

Purpose:
Retrieve risk findings with filtering and pagination.

Possible query parameters:
- severity
- risk_category
- status
- document_id
- page
- page_size

Permissions:
User must be authorised to access the requested records.

### 3.6 Verification

Method: POST
Path: /verification/verify

Purpose:
Check whether a claim is supported by source evidence.

Request:
{
  "finding_id": 1,
  "claim": "Invoice price exceeds approved price",
  "evidence_references": ["PO-1001:page-1"]
}

Response:
{
  "finding_id": 1,
  "verification_status": "supported",
  "confidence": 0.97,
  "explanation": "Evidence supports the claim."
}

Possible verification statuses:
- supported
- partially_supported
- unsupported
- inconclusive

Permissions:
User must have access to the finding and its source documents.

### 3.7 Execute agent workflow

Method: POST
Path: /agents/execute

Purpose:
Start a controlled multi-agent workflow.

Request:
{
  "task_type": "document_decision_analysis",
  "document_ids": ["PO-1001", "INV-1001"]
}

Response:
{
  "task_id": "TASK-1001",
  "status": "queued"
}

Possible errors:
- 400: Unsupported task type
- 401: Unauthenticated
- 403: Access denied
- 404: Document not found
- 422: Invalid workflow input

### 3.8 Track agent workflow

Method: GET
Path: /agents/{task_id}

Purpose:
Retrieve task status, agent execution details and available results.

Possible statuses:
- queued
- running
- completed
- failed
- awaiting_review

### 3.9 Submit human review

Method: POST
Path: /reviews/

Purpose:
Approve, reject or modify a finding.

Request:
{
  "finding_id": 1,
  "decision": "approved",
  "comments": "Finding confirmed."
}

Allowed decisions:
- approved
- rejected
- modified

The reviewer identity must come from authenticated backend context.

Possible errors:
- 400: Invalid decision
- 401: Unauthenticated
- 403: Review permission denied
- 404: Finding not found
- 409: Finding is no longer awaiting review

### 3.10 Pending reviews

Method: GET
Path: /reviews/pending

Purpose:
Retrieve findings waiting for human review.

Permissions:
Reviewer or administrator role.

### 3.11 Audit history

Method: GET
Path: /audit/

Purpose:
Retrieve decision and review history.

Possible filters:
- finding_id
- user_id
- action
- date range

Permissions:
Audit access must be restricted to authorised roles.

### 3.12 Run evaluation

Method: POST
Path: /evaluation/run

Purpose:
Execute the evaluation dataset against the application.

Request:
{
  "dataset": "baseline_questions",
  "evaluation_type": "rag_and_decision_intelligence"
}

Response:
{
  "evaluation_id": 1,
  "status": "queued"
}

### 3.13 Retrieve evaluation results

Method: GET
Path: /evaluation/results

Purpose:
Retrieve benchmark metrics and evaluation history.

Metrics may include:
- retrieval relevance
- answer correctness
- citation accuracy
- faithfulness
- extraction accuracy
- comparison accuracy
- risk detection accuracy
- latency

## 4. Common error response format

Example:

{
  "detail": {
    "code": "DOCUMENT_NOT_FOUND",
    "message": "The requested document was not found."
  }
}

## 5. Security requirements

1. Reuse existing authentication mechanisms where appropriate.
2. Verify document-level permissions.
3. Validate every request.
4. Do not expose internal file paths or secrets.
5. Restrict audit and review endpoints by role.
6. Record important user and system actions.
7. Do not accept reviewer identity from untrusted client input.
8. Do not treat unverified AI findings as approved decisions.

## 6. Implementation notes

- Inspect existing routers before creating new ones.
- Reuse existing services where possible.
- Avoid duplicate endpoint paths and route functionality.
- Use database migrations for new tables.
- Keep long-running agent tasks traceable.
- Preserve source document and passage references.
'@ | Set-Content -Path ".\project_docs\api_design.md" -Encoding utf8