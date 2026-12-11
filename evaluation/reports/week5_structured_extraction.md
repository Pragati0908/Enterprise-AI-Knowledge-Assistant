# Enterprise AI Decision Intelligence — Week 5
## Schema-Based Structured Extraction: Five-Day Guide

Repository: `C:\\Projects\\Enterprise-AI-Knowledge-Assistant`  
Branch: `project-2-decision-intelligence`

**Objective:** reusable document-specific schemas and a structured extraction pipeline that converts source text to validated JSON, traceable evidence, and explicit uncertainty.

> Integration note: schema registry lookup, validation method, evidence resolution, LLM callable, DB session factory, and output-service APIs were not all supplied. Keep these seams matched to actual local interfaces; do not invent signatures or claim unrun tests passed.

# Day 1 — Schemas and registry
- Define common field types and document schemas for invoice, purchase order, contract, compliance.
- Register canonical types and aliases (`PO` → `purchase_order`).
- Generate/inspect JSON Schema.
- Test aliases, valid data, invalid data, requiredness, and schema selection.
- Suggested files: `common_types.py`, `schemas/{invoice,purchase_order,contract,compliance}_schema.py`, `schema_registry.py`.
- Acceptance: four schemas registered and registry tests pass.

# Day 2 — Schema-driven extraction
File: `backend/app/services/structured_extraction/extraction_service.py`
- Reuse the existing LLM callable; do not add a second provider.
- Build a schema-aware prompt; parse JSON; validate against selected schema.
- Preserve absent/uncertain values rather than fabricate.
- Use mocked LLM responses for unit tests.
- Intended interface (verify actual signature): `extract(document_text=..., document_type=..., source_document=...)`.

# Day 3 — Validation and evidence
Files: `validation_service.py` (`FieldValidationService`) and `evidence_service.py` (`EvidenceService`).
- Validate formats, types, requiredness, and domain rules.
- Distinguish missing from invalid.
- Attach field-level source snippets and traceability metadata.
- Missing evidence is an evidence gap, not proof of the opposite.
- Previously described evidence call shape (verify locally):
```python
EvidenceService.attach_evidence(
    result=result,
    evidence_by_field=evidence_by_field,
    document_text=document_text,
)
```

# Day 4 — Cross-document reconciliation
Files: `reconciliation_service.py`, `comparison_rules.py`, `INVOICE_PO_COMPARISON_RULES`.
- Compare corresponding invoice and purchase-order fields.
- Classify match, mismatch, and unavailable comparisons.
- Sample facts: PO unit price INR 1,000; invoice unit price INR 1,200; difference INR 200/unit; quantity 100; PO total INR 100,000; invoice total INR 120,000; total difference INR 20,000.
- Mismatch alone does not establish fraud.
- Test matches, mismatches, missing values, type issues, and evidence linkage.

# Day 5 — Integration, regression testing, reporting

## 5.1 Package exports
File: `backend/app/services/structured_extraction/__init__.py`
```python
from .extraction_service import StructuredExtractionService
from .validation_service import FieldValidationService
from .evidence_service import EvidenceService
from .reconciliation_service import ReconciliationService
from .orchestrator import StructuredExtractionOrchestrator

__all__ = [
    "StructuredExtractionService",
    "FieldValidationService",
    "EvidenceService",
    "ReconciliationService",
    "StructuredExtractionOrchestrator",
]
```
Preserve actual local class names if they differ.

## 5.1 Orchestrator
File: `backend/app/services/structured_extraction/orchestrator.py`
```python
from __future__ import annotations
from typing import Any, Callable, Mapping

from app.services.structured_extraction.extraction_service import StructuredExtractionService
from app.services.structured_extraction.validation_service import FieldValidationService
from app.services.structured_extraction.evidence_service import EvidenceService

ValidationAdapter = Callable[[dict[str, Any], str], dict[str, Any]]
EvidenceResolver = Callable[[str, dict[str, Any]], Mapping[str, Any]]


class StructuredExtractionOrchestrator:
    DOCUMENT_TYPE_ALIASES = {
        "po": "purchase_order",
        "purchase order": "purchase_order",
        "purchase-order": "purchase_order",
        "purchase_order": "purchase_order",
        "invoice": "invoice",
        "contract": "contract",
        "compliance": "compliance",
        "compliance policy": "compliance",
        "compliance_policy": "compliance",
    }

    def __init__(
        self,
        extraction_service: StructuredExtractionService,
        validation_service: FieldValidationService,
        evidence_service: EvidenceService,
        schema_selector: Callable[[str], Any],
        validation_adapter: ValidationAdapter,
        evidence_resolver: EvidenceResolver,
    ) -> None:
        if not all((extraction_service, validation_service, evidence_service)):
            raise ValueError("Extraction, validation, and evidence services are required")
        if not callable(schema_selector):
            raise TypeError("schema_selector must be callable")
        if not callable(validation_adapter):
            raise TypeError("validation_adapter must be callable")
        if not callable(evidence_resolver):
            raise TypeError("evidence_resolver must be callable")

        self.extraction_service = extraction_service
        self.validation_service = validation_service
        self.evidence_service = evidence_service
        self.schema_selector = schema_selector
        self.validation_adapter = validation_adapter
        self.evidence_resolver = evidence_resolver

    @classmethod
    def normalize_document_type(cls, document_type: str) -> str:
        if not isinstance(document_type, str):
            raise TypeError("document_type must be a string")
        value = document_type.strip().lower()
        if not value:
            raise ValueError("document_type must not be empty")
        return cls.DOCUMENT_TYPE_ALIASES.get(
            value, value.replace(" ", "_").replace("-", "_")
        )

    def extract(
        self,
        document_text: str,
        document_type: str,
        source_document: str,
    ) -> dict[str, Any]:
        if not isinstance(document_text, str) or not document_text.strip():
            raise ValueError("document_text must be a non-empty string")
        if not isinstance(source_document, str) or not source_document.strip():
            raise ValueError("source_document must be a non-empty string")

        document_text = document_text.strip()
        document_type = self.normalize_document_type(document_type)
        source_document = source_document.strip()

        schema = self.schema_selector(document_type)
        if schema is None:
            raise ValueError(f"No registered schema for {document_type}")

        # Verify this exact signature against your local extraction_service.
        extracted = self.extraction_service.extract(
            document_text=document_text,
            document_type=document_type,
            source_document=source_document,
        )
        if not isinstance(extracted, dict):
            raise TypeError("Extraction service must return a dictionary")
        extracted.setdefault("document_type", document_type)
        extracted.setdefault("source_document", source_document)

        validated = self.validation_adapter(extracted, document_text)
        if not isinstance(validated, dict):
            raise TypeError("validation_adapter must return a dictionary")

        evidence = self.evidence_resolver(document_text, validated)
        if not isinstance(evidence, Mapping):
            raise TypeError("evidence_resolver must return a mapping")

        final_result = self.evidence_service.attach_evidence(
            result=validated,
            evidence_by_field=evidence,
            document_text=document_text,
        )
        if not isinstance(final_result, dict):
            raise TypeError("attach_evidence must return a dictionary")

        final_result.setdefault("document_type", document_type)
        final_result.setdefault("source_document", source_document)
        return final_result
```

## 5.2 Document adapter
File: `backend/app/services/structured_extraction/document_adapter.py`
```python
from __future__ import annotations
from pathlib import Path
from typing import Any, Mapping


def get_document_text(
    processed_document: Any,
    document_text: str | None = None,
) -> str:
    # process_document_file() doesn't return full cleaned text.
    if not isinstance(document_text, str) or not document_text.strip():
        raise ValueError("Pass cleaned document text separately")
    return document_text.strip()


def get_document_type(
    processed_document: Any,
    document_type: str | None = None,
) -> str:
    # Processor doesn't classify the document type.
    if not isinstance(document_type, str) or not document_type.strip():
        raise ValueError("Pass document_type from classifier or sample annotation")
    aliases = {
        "po": "purchase_order",
        "purchase order": "purchase_order",
        "purchase-order": "purchase_order",
        "purchase_order": "purchase_order",
        "invoice": "invoice",
        "contract": "contract",
        "compliance": "compliance",
        "compliance policy": "compliance",
        "compliance_policy": "compliance",
    }
    value = document_type.strip().lower()
    return aliases.get(value, value.replace(" ", "_").replace("-", "_"))


def get_source_document(
    processed_document: Any,
    original_file_path: str,
) -> str:
    value = (
        processed_document.get("filename")
        if isinstance(processed_document, Mapping)
        else getattr(processed_document, "filename", None)
    )
    if isinstance(value, str) and value.strip():
        return value.strip()
    if not isinstance(original_file_path, str) or not original_file_path.strip():
        raise ValueError("original_file_path must not be empty")
    return str(Path(original_file_path))
```

## 5.3 Runner — corrected imports, processor args, text and DB handling

Target: `evaluation/scripts/run_week5_sample_extractions.py` (adjust location if your existing runner lives elsewhere).

Your processor signature is `process_document_file(file_path, filename, db)`, and its returned dictionary includes filename, characters, total_chunks, chunks, analytics_id, analytics. It does **not** contain cleaned full text or document type.

```python
from __future__ import annotations
import json
from pathlib import Path

from app.services.document_processing_service import (
    process_document_file,
    extract_and_clean_text,
)
from app.services.structured_extraction.document_adapter import (
    get_document_text,
    get_document_type,
    get_source_document,
)

# VERIFY the exact session factory import in your project.
# app.database.SessionLocal is an example path, not confirmed by the supplied code.
from app.database import SessionLocal


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "evaluation" / "results" / "week5"

SAMPLES = [
    {"path": PROJECT_ROOT / "sample_data" / "invoices" / "INV-1001.docx",
     "sample_type": "invoice", "output": "invoice_INV-1001_extraction.json"},
    {"path": PROJECT_ROOT / "sample_data" / "purchase_orders" / "PO-1001.docx",
     "sample_type": "purchase_order", "output": "purchase_order_PO-1001_extraction.json"},
    {"path": PROJECT_ROOT / "sample_data" / "contracts" / "CT-1001.docx",
     "sample_type": "contract", "output": "contract_CT-1001_extraction.json"},
    {"path": PROJECT_ROOT / "sample_data" / "compliance" / "CP-1001.docx",
     "sample_type": "compliance", "output": "compliance_CP-1001_extraction.json"},
]


def build_structured_extraction_orchestrator():
    # Implement using actual local constructors and methods:
    # 1) existing LLM callable + StructuredExtractionService constructor
    # 2) schema registry selector
    # 3) FieldValidationService validation method adapter
    # 4) evidence resolver
    # 5) EvidenceService constructor
    #
    # This is intentionally not guessed. Complete this function only
    # after checking those actual interfaces.
    raise NotImplementedError(
        "Wire the existing Week 5 services using their real signatures."
    )


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    orchestrator = build_structured_extraction_orchestrator()
    db = SessionLocal()

    try:
        for sample in SAMPLES:
            file_path = sample["path"]
            if not file_path.exists():
                raise FileNotFoundError(f"Missing sample: {file_path}")

            processed_document = process_document_file(
                file_path=file_path,
                filename=file_path.name,
                db=db,
            )

            cleaned_text = extract_and_clean_text(file_path=file_path)
            document_text = get_document_text(
                processed_document=processed_document,
                document_text=cleaned_text,
            )

            # sample_type is the dataset's known label, not a model prediction.
            document_type = get_document_type(
                processed_document=processed_document,
                document_type=sample["sample_type"],
            )
            source_document = get_source_document(
                processed_document=processed_document,
                original_file_path=str(file_path),
            )

            result = orchestrator.extract(
                document_text=document_text,
                document_type=document_type,
                source_document=source_document,
            )

            output_path = OUTPUT_DIR / sample["output"]
            with output_path.open("w", encoding="utf-8") as stream:
                json.dump(result, stream, indent=2, ensure_ascii=False, default=str)

            print(f"Generated: {output_path}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
```

**Runner note:** `SessionLocal` import and `build_structured_extraction_orchestrator()` are the two remaining integration seams. The processor snippet you supplied does not disclose your session factory module or the constructors/methods of the extraction, registry, validation, and evidence services. Do not treat this runner as executable until those are wired to actual code. If your Week 5 `ExtractionOutputService.save_json()` exists, replace the direct `json.dump` section with its verified method call.

## 5.4 Outputs and reconciliation
Expected folder: `evaluation/results/week5/`
- `invoice_INV-1001_extraction.json`
- `purchase_order_PO-1001_extraction.json`
- `contract_CT-1001_extraction.json`
- `compliance_CP-1001_extraction.json`
- invoice/PO reconciliation JSON (use actual service signature)

Review JSON fields, schema status, source identity, evidence, warnings, and missing/uncertain values. Reconciliation should expose the INR 200/unit and INR 20,000 total discrepancy with traceable evidence. A mismatch is not itself a fraud finding.

## 5.5 Targeted tests and regressions

From repo root, venv activated:
```powershell
$env:PYTHONPATH = "$PWD\backend"
python -m pytest .\backend\tests\structured_extraction -v
```

Run the Week 3/4 regression tests that exist:
```powershell
python -m pytest `
    .\backend\tests\advanced_rag\test_retrieval_metrics.py `
    .\backend\tests\advanced_rag\test_retrieval_adapter.py `
    .\backend\tests\advanced_rag\test_reranking.py `
    .\backend\tests\advanced_rag\test_week4_metrics.py `
    -v
```
Only pass file paths that exist. Known unrelated legacy fixture failures should be recorded, not conflated with Week 5 failures.

Compile:
```powershell
python -m compileall .\backend\app\services\structured_extraction
python -m compileall .\backend\tests\structured_extraction
```

## 5.6 Acceptance checklist
- [ ] Four schemas and registry aliases are in place.
- [ ] Extraction produces schema-valid JSON.
- [ ] Missing/uncertain fields are not fabricated.
- [ ] Field validation status is explicit.
- [ ] Evidence is attached and traceable.
- [ ] Invoice/PO reconciliation handles matches, differences, and missing fields.
- [ ] Four sample extraction outputs are created.
- [ ] Week 5 tests pass.
- [ ] Week 3/4 regression tests pass.
- [ ] Existing processing chunks and analytics remain intact.
- [ ] Existing API/frontend contract is unchanged.

## 5.7 Week 5 report
Report objective, implementation, schemas, extraction pipeline, validation, evidence, reconciliation, changed files, exact test commands/results, outputs, limitations, and next-week plan. Do not report unexecuted tests as passed.

## 5.8 Git review/commit
Confirm branch:
```powershell
git branch --show-current
```
Expected `project-2-decision-intelligence`.

Review:
```powershell
git status
git diff --check
git diff
```
Stage only reviewed Week 5 files:
```powershell
git add backend/app/services/structured_extraction
git add backend/tests/structured_extraction
git add evaluation/scripts/run_week5_sample_extractions.py
git add evaluation/results/week5
git add project_docs/week5_structured_extraction.md
```
Commit:
```powershell
git commit -m "Complete Week 5 schema-based structured extraction"
```
Avoid staging unrelated files.

## Week 5 completion definition
Week 5 is complete when sample documents produce validated extraction JSON with explicit uncertainty and evidence traceability, invoice/PO reconciliation is tested, targeted tests pass, and existing document processing and retrieval behavior remains intact.

## Week 6 transition
Use extracted validated facts, source evidence, validation status, mismatches, and uncertainty as inputs to decision/risk analysis. Keep extraction and reconciliation facts separate from decision conclusions; enable verification to inspect evidence.
