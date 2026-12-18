# Week 6 — Document Comparison and Version Change Detection

**Project:** Enterprise AI Decision Intelligence  
**Foundation:** Enterprise AI Knowledge Assistant  
**Author:** Pragati Agrawal  
**Branch:** `project-2-decision-intelligence`  
**Status:** Implementation operational; final evaluation and regression acceptance pending confirmation  
**Documentation date:** 18 December 2026

## 1. Objective

Develop a reusable, evidence-backed document comparison pipeline that identifies changes between document versions, compares related enterprise documents, calculates numerical discrepancies, preserves source traceability and explicitly communicates uncertainty. The module builds on Week 2 document intelligence, Weeks 3–4 retrieval and evaluation, and Week 5 structured extraction. It is a foundation for downstream decision agents, not an automated approval or legal determination system.

## 2. Scope and deliverables

- Version comparison: compare a baseline against one or more newer versions of the same logical document.
- Cross-document comparison: align purchase order and invoice fields; assess invoice price against contract or compliance limits where supported.
- Classify fields as added, removed, modified, unchanged, contradiction or uncertain.
- Calculate signed numerical deltas and percentage changes using Decimal.
- Attach source quotations, document identities and available passage metadata.
- Expose authenticated FastAPI endpoints and a Streamlit comparison interface with filters and exports.
- Evaluate controlled fixtures, record failures, correct extraction gaps and run targeted regressions.

## 3. Environment and repository

Windows PowerShell, Python virtual environment, FastAPI, Streamlit, Pydantic, pytest, python-docx and the existing document processing and structured extraction services. Week 6 comparison itself is deterministic; the existing LLM is used to generate structured extractions, not to decide numerical differences.

```powershell
cd C:\Projects\Enterprise-AI-Knowledge-Assistant
.\venv\Scripts\Activate.ps1
git branch --show-current
```

Expected branch: `project-2-decision-intelligence`. Do not create a separate Week 6 branch.

## 4. Architecture

```mermaid
flowchart TD
    A[Source enterprise documents] --> B[Week 5 structured extraction]
    B --> C[Saved extraction JSON]
    A --> D[Cleaned source text]
    C --> E[Optional contract enrichment]
    D --> E
    C --> F[Document catalog and extraction adapter]
    E --> F
    F --> G[Canonical field mapping and normalization]
    G --> H[Comparison engine]
    D --> I[Evidence verification]
    H --> I
    I --> J[Business implications and review status]
    J --> K[Comparison result]
    K --> L[Authenticated FastAPI]
    L --> M[Streamlit interface]
    K --> N[Evaluation runner and reports]
```

The catalog resolves registered source and extraction files. The adapter converts saved extraction envelopes into comparable fields. The engine performs deterministic comparisons; evidence verification and business implications are separate concerns. The evaluation runner calls the same comparison service directly. The frontend displays results rather than independently calculating business decisions.

## 5. File structure

The following is the implemented/planned Week 6 structure; confirm exact local filenames before final commit.

```text
backend/
  app/
    main.py
    api/endpoints/comparison.py
    services/document_comparison/
      __init__.py
      schemas.py
      field_mapping.py
      normalization.py
      extraction_adapter.py
      comparison_engine.py
      evidence_service.py
      business_implications.py
      comparison_service.py
      document_catalog.py
      contract_enrichment.py
  scripts/
    create_week6_version_fixtures.py
    run_week6_version_extractions.py
    enrich_week6_contract_extractions.py
    run_week6_comparisons.py
  tests/document_comparison/
    test_schemas.py
    test_normalization.py
    test_comparison_engine.py
    test_evidence_service.py
    test_business_implications.py
    test_extraction_adapter.py
    test_comparison_api.py
    test_contract_enrichment.py
frontend/
  app.py
  api_client.py
  components/sidebar.py
  components/comparison.py
  tests/test_comparison_view.py
sample_data/versions/
  purchase_orders/PO-1001-V1.docx
  purchase_orders/PO-1001-V2.docx
  purchase_orders/PO-1001-V3.docx
  contracts/CT-1001-V1.docx
  contracts/CT-1001-V2.docx
evaluation/
  datasets/week6/
    document_catalog.json
    expected_comparisons.json
  results/week6/
    extractions/
      enriched/
    W6C001.json ... W6C004.json
    week6_evaluation_summary.json
    week6_evaluation_log.txt
    W6C003_diagnostic.txt
    screenshots/
project_docs/week6/
  comparison_design.md
```

## 6. Day 1 — Comparison schemas and controlled fixtures

### 6.1 Data contracts

| Model | Responsibility |
|---|---|
| DocumentIdentity | Document ID, logical ID, type, source, version, extraction schema version |
| ComparableField | Value, state and evidence references |
| EvidenceReference | Source, quotation, document/chunk/vector IDs, evidence ID, page, offsets, offset scope and verification flag |
| ComparisonDocument | Identity and canonical field dictionary |
| ComparisonRequest | Mode, baseline and 1–20 distinct targets |
| FieldComparison | Old/new values and states, category, delta, percentage, evidence and review reasons |
| BusinessImplication | Code, description, amount, currency, related fields and review flag |
| PairwiseComparisonResult | Baseline, target, changes, category summary and implications |
| ComparisonResult | Schema version, mode, overall status and pairwise results |

Version mode requires matching logical document identity and document type, and a target version newer than the baseline. Cross-document mode uses configured field alignments. A present field must have a value; a confirmed absent field must have a null value. Duplicate target IDs and self-comparisons are rejected.

### 6.2 Field states and classifications

| Baseline | Target | Version classification |
|---|---|---|
| Present | Present, equivalent | unchanged |
| Present | Present, different | modified |
| Confirmed absent | Present | added |
| Present | Confirmed absent | removed |
| Confirmed absent | Confirmed absent | unchanged |
| Missing, invalid or uncertain | Any | uncertain |

In supported cross-document alignments, different reliable values are contradictions requiring review; absent or unreliable information is not treated as proof of a contradiction. Confirmed absence requires reliable review, not merely an empty LLM response.

### 6.3 Controlled purchase order fixtures

| Fixture | Quantity | Unit price (INR) | Total (INR) |
|---|---:|---:|---:|
| PO-1001-V1 | 100 | 1000 | 100000 |
| PO-1001-V2 | 100 | 1100 | 110000 |
| PO-1001-V3 | 100 | 1150 | 115000 |

These are synthetic versions, not revisions of the original PO-1001 source. Use V1 as the controlled baseline. Original PO-1001 and synthetic V1 share a logical ID and version number in the current catalog but are different documents.

### 6.4 Controlled contract fixtures

| Field | CT-1001-V1 | CT-1001-V2 |
|---|---|---|
| Contract number | CT-1001 | CT-1001 |
| Currency | INR | INR |
| Renewal date | 2027-01-01 | 2027-04-01 |
| Payment terms | 30 days | 45 days |
| Maximum unit price | 1000 | 1100 |
| Confidentiality | Both parties shall maintain confidentiality. | Same |
| Audit clause | Absent in reviewed fixture | Annual compliance audit required. |

Generate fixtures only if missing; avoid overwriting reviewed sources.

```powershell
python backend/scripts/create_week6_version_fixtures.py
```

## 7. Day 2 — Normalization and comparison engine

`field_mapping.py` canonicalizes field names and document-specific aliases. Invoice and PO alignment includes purchase_order_number, supplier_name, quantity, unit_price, total_amount and currency. Examples: vendor_name → supplier_name; unit_cost → unit_price; max_unit_price → maximum_unit_price. An actual unit price must not be conflated with a maximum permitted price.

`normalization.py` normalizes decimal fields, dates, currencies and text. Decimal avoids binary floating-point rounding. Text comparison normalizes whitespace and case. Monetary comparisons require compatible known currencies; no implicit FX conversion is performed.

`extraction_adapter.py` maps extracted/valid fields to present, missing to missing, invalid to invalid, uncertain to uncertain, and explicitly confirmed absent to confirmed_absent. It preserves field evidence and rejects ambiguous duplicate canonical fields.

`comparison_engine.py` compares the union of fields for version mode and supported aligned fields for cross-document mode. Every target is compared independently against the same baseline; it is not a sequential chain.

```python
from decimal import Decimal
old = Decimal('1000')
new = Decimal('1100')
delta = new - old
percentage_change = delta / abs(old) * Decimal('100') if old else None
```

Expected V1→V2 total increase: INR 10,000 (10%); V1→V3: INR 15,000 (15%). A zero baseline has no defined percentage change. Non-numeric changes have no numerical delta.

## 8. Day 3 — Evidence and business implications

### 8.1 Evidence integration

Week 5 evidence uses `source_quote`, `page_number`, `chunk_id`, `document_id`, `evidence_id`, `vector_id` and nested `source_location`. The adapter maps these into comparison evidence. Nested offsets represent chunk boundaries; direct quotation offsets represent exact quotation spans. Do not interpret a chunk range as a quotation range.

Verification requires matching source identity, nonempty quotation and actual cleaned source text. For chunk scope, check that the quotation occurs inside the valid chunk range. For quotation scope, check exact substring equality. Missing or invalid offsets must not be fabricated. A verified quotation establishes text presence, not semantic entailment or proof of absence.

### 8.2 Business implications

PO→invoice comparison can generate `UNIT_PRICE_DISCREPANCY` and `TOTAL_AMOUNT_DISCREPANCY`. The original PO specifies INR 1000 per unit and INR 100000 total; the invoice specifies INR 1200 and INR 120000. Both increases are 20%, with deltas INR 200 and INR 20000 respectively. These findings require review and do not establish wrongdoing or approval status.

Invoice→contract/compliance checks require reliable invoice price, maximum permitted price, compatible currencies and confirmed applicability. Unconfirmed applicability must produce uncertainty rather than a definitive violation. Unsupported document pairs produce `NO_COMPARABLE_FIELDS`. Version comparisons need not generate business implications in the current implementation.

## 9. Day 4 — API and frontend integration

### 9.1 Catalog and extraction generation

Nine catalog records: PO-1001, INV-1001, CT-1001, CP-1001, PO-1001-V1/V2/V3 and CT-1001-V1/V2. Each record links document identity, logical ID, version, extraction JSON and source document. Preserve the four original Week 5 extraction files.

The version extraction runner reuses the existing Week 5 orchestration and writes separate results under `evaluation/results/week6/extractions/`.

```powershell
cd C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
$env:WEEK5_LLM_CALLABLE = 'app.services.week5_llm_adapter:generate'
$env:PYTHONPATH = "$PWD"
python scripts/run_week6_version_extractions.py
```

Only run this if version extraction is needed. The callable is the previously used project configuration; verify it exists in the local environment. Deterministic enrichment and comparison do not require Ollama.

### 9.2 API contract

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/comparison/documents` | List registered comparison documents |
| POST | `/comparison` | Execute comparison against one or more targets |

Both endpoints use the existing `get_current_user` dependency. Register the router in `backend/app/main.py`. Resolve catalog paths within the project root. Load source text through `extract_and_clean_text(file_path=...)` before invoking `ComparisonService.compare`. Handle missing documents and invalid requests with appropriate 404/422 responses. Authentication protects the shared fixture catalog; per-user document authorization remains a production requirement.

Example request:

```json
{"mode":"cross_document","baseline_id":"PO-1001","target_ids":["INV-1001"]}
```

Baseline-to-many request:

```json
{"mode":"version","baseline_id":"PO-1001-V1","target_ids":["PO-1001-V2","PO-1001-V3"]}
```

Start backend from backend directory:

```powershell
python -m uvicorn app.main:app --reload
```

Swagger: http://127.0.0.1:8000/docs. Authorize with the existing JWT. Use Try it out and Execute; generated example values are not actual responses.

### 9.3 Frontend integration

`api_client.py` retains existing APIs and adds `get_comparison_api_base_url`, `get_comparison_auth_headers`, `get_comparison_documents`, and `compare_documents`. Reuse `BASE_URL`, the session access token and existing authentication. Comparison requests raise HTTP errors for the comparison component to handle.

`components/comparison.py` provides two modes, baseline selection, eligible target multiselect, pairwise results, summary counts, category filters, review-only filter, source evidence expanders, business implications, JSON/CSV exports and complete JSON view. `components/sidebar.py` adds Document Comparison; `app.py` routes that page to the component. Clear comparison session state on logout. Do not replace the existing application.

```powershell
cd C:\Projects\Enterprise-AI-Knowledge-Assistant\frontend
streamlit run app.py
```

Open http://localhost:8501. Only two comparison modes are needed; baseline-to-many is implemented by selecting multiple targets.

### 9.4 Manual acceptance scenarios

| Mode | Baseline | Target(s) | Expected |
|---|---|---|---|
| version | PO-1001-V1 | PO-1001-V2 | Unit +100, total +10000 |
| version | PO-1001-V1 | PO-1001-V2, PO-1001-V3 | Two independent comparisons |
| version | CT-1001-V1 | CT-1001-V2 | Renewal, payment and price changes; audit added |
| cross_document | PO-1001 | INV-1001 | Unit +200, total +20000 |
| cross_document | INV-1001 | CP-1001 | Constraint assessment or uncertainty |
| cross_document | INV-1001 | CT-1001 | Constraint assessment or uncertainty |

Observed: catalog returned nine documents; unsupported PO-to-PO cross-document pair returned NO_COMPARABLE_FIELDS; original PO-to-synthetic V2 version comparison executed with 11 fields (4 modified, 3 unchanged, 4 uncertain). Use the controlled V1 baseline for quantitative acceptance. The actual PO→invoice API response reported 11 verified evidence records, correct financial deltas, two discrepancy implications, an uncertain PO reference and a likely supplier-label false positive. HTTP status was not included in the pasted response.

## 10. Day 5 — Evaluation, failure analysis and correction

### 10.1 Initial evaluation

Run from project root:

```powershell
python backend/scripts/run_week6_comparisons.py
```

Observed initial results: W6C001 PASS, W6C002 PASS, W6C003 FAIL, W6C004 PASS. Scenario pass rate 3/4 = 75%. The original runner used an empty source-text dictionary and checked only expected categories/deltas, so those passes did not establish evidence verification.

### 10.2 Corrected evaluation runner

The revised runner loads actual cleaned source text, supports single and multiple targets, checks target order, validates expected categories/deltas/optional percentages, reports failed fields, rejects empty datasets and duplicate case IDs, and writes individual JSON and aggregate summary files. It reports evidence verification and significant-change quotation coverage separately from scenario pass rate. Execution-error cases must be reported; field accuracy computed over executed checks is not a substitute for scenario pass rate.

### 10.3 W6C003 diagnostic — confirmed failure

| Check | Expected | Observed before enrichment |
|---|---|---|
| renewal_date | modified | modified; 2027-01-01 → 2027-04-01 |
| payment_terms | modified | uncertain; both values missing |
| audit_clause | added | field absent from comparison |

Both contract extraction JSON files had only 2/10 fields populated (contract number and renewal date). Four returned evidence records were verified, but the expected field accuracy was only 1/3. The source documents explicitly contained payment terms, currency, maximum unit price and confidentiality; V2 contained the audit clause. This was an extraction/schema coverage gap rather than evidence that the comparison engine misclassified reliable inputs.

### 10.4 Contract enrichment solution

Create `contract_enrichment.py` and `enrich_week6_contract_extractions.py`. Recover explicitly labelled payment_terms, maximum_unit_price, currency, audit_clause and confidentiality_clause from cleaned source text. Preserve original extraction files and existing fields. Use exact quotation offsets and do not invent chunk IDs. Reject conflicting price currency and ambiguous duplicate labels. For reviewed V1 only, explicitly mark audit_clause as confirmed_absent; missing information elsewhere stays missing. Save enrichment method and source hash for provenance. The absence review is scoped to the reviewed synthetic fixture and must be repeated if the source changes; the current hash recording is not itself a pre-approved hash enforcement mechanism.

An initial parser error occurred: `CT-1001-V1: Required enrichment failed for confidentiality_clause`. The label matching was too permissive and could confuse the lowercase word inside the clause with a field label. The corrected method uses case-sensitive labels with mandatory colon/whitespace separators. This is a controlled-layout parser, not a general legal document parser.

```python
# Core corrected label matching pattern (inside find_labelled_value)
boundaries = '|'.join(re.escape(item) for item in sorted(cls.KNOWN_LABELS, key=len, reverse=True))
pattern = (rf'(?<!\w){re.escape(label)}(?:\s*:\s*|\s+)'
           rf'(?P<value>.*?)(?=\s+(?:{boundaries})(?:\s*:\s*|\s+)|\Z)')
matches = list(re.finditer(pattern, document_text, flags=re.DOTALL))
```

The full method rejects non-unique matches and empty values and returns value, quotation and exact start/end offsets. Existing extraction metadata is preserved; it describes the original extraction, not a fresh formal validation of enriched fields.

```powershell
python backend/scripts/enrich_week6_contract_extractions.py
```

Update only CT-1001-V1 and CT-1001-V2 catalog extraction_file paths:

```text
evaluation/results/week6/extractions/enriched/contract_CT-1001-V1_extraction.json
evaluation/results/week6/extractions/enriched/contract_CT-1001-V2_extraction.json
```

Do not overwrite original extractions, change field_mapping.py unnecessarily or weaken expected categories. Thirteen targeted enrichment tests were proposed (11 initial tests plus two confidentiality regressions); their actual pytest result has not been supplied.

### 10.5 Strengthened W6C003 expectation

After original checks pass, retain them and extend to seven checks:

```json
{
  "case_id": "W6C003",
  "mode": "version",
  "baseline": "CT-1001-V1",
  "target": "CT-1001-V2",
  "expected_changes": {
    "renewal_date": {"category": "modified"},
    "payment_terms": {"category": "modified"},
    "audit_clause": {"category": "added"},
    "maximum_unit_price": {"category": "modified", "delta": "100", "percentage_change": "10.00"},
    "currency": {"category": "unchanged"},
    "confidentiality_clause": {"category": "unchanged"},
    "contract_number": {"category": "unchanged"}
  }
}
```

### 10.6 Observed corrected Streamlit result (Step 5.4.10)

Baseline CT-1001-V1; target CT-1001-V2; version mode; catalog count 9.

| Metric | Expected | Actual |
|---|---:|---:|
| Document pairs | 1 | 1 |
| Fields evaluated | 14 | 14 |
| Added | 1 | 1 |
| Removed | 0 | 0 |
| Modified | 3 | 3 |
| Contradictions | 0 | 0 |
| Unchanged | 3 | 3 |
| Uncertain | 7 | 7 |
| Visible with unchanged excluded | 11 | 11 |
| Review findings | Not fixed in advance | 10 |

All expected classification counts matched. Overall status remains review_required. Seven uncertain fields are consistent with missing source information; the remaining review reasons require inspection of the actual field details. Expected significant changes are renewal date, payment terms, maximum unit price and audit addition. The pasted summary does not independently verify their individual values, deltas or quotations. Do not report 100% final dataset accuracy solely from this UI result.

## 11. Step 5.5 — Extend evaluation to ten scenarios (pending confirmation)

| Case | Scenario | Acceptance criteria |
|---|---|---|
| W6C001 | PO V1→V2 | Unit +100, total +10000, quantity unchanged |
| W6C002 | PO V1→V3 | Unit +150, total +15000 |
| W6C003 | Contract V1→V2 | Seven checks above |
| W6C004 | PO→invoice | Unit contradiction +200, total contradiction +20000 |
| W6C005 | Invoice→compliance | Correct constraint outcome and applicability review |
| W6C006 | Invoice→contract | Correct constraint outcome and applicability review |
| W6C007 | Baseline-to-many | Two ordered independent results |
| W6C008 | Missing field | Uncertain, not added or removed |
| W6C009 | Currency mismatch | No misleading monetary delta; uncertainty |
| W6C010 | Invalid evidence | Verification fails; appropriate review flag |

The existing runner supports field category/delta/percentage checks and target ordering. W6C005–006 require implication assertions; W6C008–010 may require controlled additional fixtures or in-memory regression cases and explicit review/evidence assertions. Extend the runner and dataset format accordingly before claiming ten-scenario coverage. Do not invent actual results or mutate original documents to force a pass.

## 12. Metrics and acceptance criteria

| Metric | Definition |
|---|---|
| Scenario pass rate | Passed scenarios / total scenarios |
| Category accuracy | Correct expected category checks / executed category checks |
| Delta accuracy | Correct configured delta checks / configured executed delta checks |
| Percentage accuracy | Correct configured percentage checks / configured executed percentage checks |
| Evidence verification rate | Verified returned records / returned evidence records |
| Verified quote coverage | Significant changes with required side quotation(s) verified / significant changes |
| Execution errors | Number of scenarios failing to execute |
| Pair ordering | Returned target sequence equals requested sequence |

Zero denominators should be reported as N/A. Added/removed quotation coverage does not prove absence on the opposite side. Evidence metrics count returned records, not unique passages or semantic accuracy. A correct uncertainty result may pass evaluation while requiring human review. Final acceptance requires actual logs, correct expected outcomes and explicit review of failures.

## 13. Targeted regression and final evaluation commands

```powershell
cd C:\Projects\Enterprise-AI-Knowledge-Assistant
python -m py_compile .\backend\scripts\run_week6_comparisons.py
python .\backend\scripts\run_week6_comparisons.py | Tee-Object -FilePath .\evaluation\results\week6\week6_evaluation_log.txt
$LASTEXITCODE
cd backend
python -m pytest .\tests\document_comparison -v | Tee-Object -FilePath ..\evaluation\results\week6\day5_backend_tests.txt
$LASTEXITCODE
cd ..
python -m pytest .\frontend\tests\test_comparison_view.py -v | Tee-Object -FilePath .\evaluation\results\week6\day5_frontend_tests.txt
$LASTEXITCODE
```

Run relevant Week 5 extraction and Week 2 traceability regressions only as needed, using their actual local test paths. Do not run the full repository suite unnecessarily. The final test totals and pass rate must come from actual execution, not planned test counts.

## 14. Screenshots and exports

Save actual screenshots under `evaluation/results/week6/screenshots/`: Swagger endpoints, PO/invoice result, version comparison, baseline-to-many, evidence expanders, corrected contract (`day5_corrected_contract_comparison.png`), and final regression output. Export JSON and CSV from Streamlit and verify their contents. Avoid capturing JWTs or credentials.

## 15. Limitations and future improvements

- Catalog is a shared fixture catalog, not a production multi-tenant document registry.
- Original and synthetic V1 records share logical version identities; enforce a clearer version lineage in production.
- Cross-document target selection may allow unsupported pairs; filter or warn appropriately.
- Supplier labels can cause false contradictions; PO reference aliases/extraction need review. Do not strip arbitrary supplier-name words globally.
- Currency prefixes and numeric grouping require robust validation; no automatic currency conversion.
- Contract enrichment is layout-specific and preserves existing extracted values; formal conflict reconciliation and a versioned contract schema are future work.
- Confirmed absence is based on reviewed fixture content, not a generic missing-label heuristic. Bind reviewed absence to approved source hashes in production.
- Quotation verification is not semantic entailment or validation of actual vector/chunk identity. Null page/vector/chunk identifiers must not be invented.
- Review counter may exclude implication-only review flags; clarify the metric or include implications.
- Duplicate Streamlit heading is cosmetic. Version-change business implications are not currently required.
- Price constraints require applicability, effective dates, parties and relevant terms before definitive conclusions.
- Final ten-scenario results, export verification and full targeted regression totals are not yet evidenced in the conversation.

## 16. Version control and completion checklist

```powershell
git branch --show-current
git status --short
git diff --check
```

Review and stage only intended source, tests, fixture, evaluation and documentation files; exclude secrets, virtual environments, caches and unintended database/index changes. After final acceptance:

```powershell
git commit -m "Week 6: implement evidence-backed document comparison and version change detection"
git push origin project-2-decision-intelligence
```

- [x] Comparison schemas, engine and API operational in demonstrated scenarios.
- [x] Nine-document catalog and Streamlit comparison interface operational.
- [x] Initial four-case evaluation executed; failure diagnosed.
- [x] Contract enrichment operational at frontend summary level.
- [x] Corrected contract summary matches expected counts.
- [ ] Verify individual contract values, delta, percentage and evidence.
- [ ] Confirm original and strengthened W6C003 runner results.
- [ ] Complete ten-scenario evaluation and aggregate metrics.
- [ ] Confirm targeted backend/frontend regression results.
- [ ] Save screenshots and verify JSON/CSV exports.
- [ ] Complete weekly progress report and reviewed Git commit/push.

## 17. Conclusion

Week 6 establishes a deterministic, traceable comparison layer for enterprise decision intelligence. The demonstrated PO/invoice discrepancy and corrected contract version comparison show that structured extraction, normalization, evidence verification and human review can operate together. The contract failure also demonstrates why extraction coverage and confirmed absence must be evaluated independently of quotation verification. The module is operational, but final quantitative acceptance remains dependent on the outstanding evaluation and regression evidence.

## 18. Documentation provenance

Based on the Week 6 implementation discussion, supplied W6C003 diagnostic (`Pasted text(7).txt`), initial evaluation terminal output and actual Streamlit summary supplied on 18 December 2026. This is technical documentation, not a verbatim archive of all Python source files. Commands and representative snippets are included; the repository remains the authoritative source for complete implementations. No local repository execution or final Git status was independently verified while generating this document.
