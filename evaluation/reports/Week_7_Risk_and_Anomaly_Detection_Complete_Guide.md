# Enterprise AI Decision Intelligence & Agentic Document Analysis Platform
## Week 7 — Risk & Anomaly Detection
**Complete five-day implementation guide and progress record**

- Project: Enterprise AI Knowledge Assistant / Enterprise AI Decision Intelligence
- Project root: `C:\Projects\Enterprise-AI-Knowledge-Assistant`
- Branch: `project-2-decision-intelligence`
- Platform: Windows PowerShell, existing Python virtual environment, FastAPI, Streamlit
- Week 7 assessment reference date: 21 December 2026 (fixed for reproducibility)
- Status at consolidation: Day 1–3 completed as reported; Day 4 demonstration bundle uploaded successfully; actual-bundle frontend validation and Day 5 final testing/commit remain to be confirmed.

### Objective

Convert Week 5 structured extraction and Week 6 comparison findings into actionable risk intelligence. Detect financial discrepancies, unusual values, missing data, duplicates, deadlines, contradictions and compliance applicability gaps. Assign severity, confidence, evidence, rationale, review status and recommended action.

### Five-day plan

| Day | Work | Deliverable |
|---|---|---|
| 1 | Schemas, configuration and normalization | Validated assessment contracts |
| 2 | Deterministic detection engine | Risk rules and synthetic fixtures |
| 3 | Actual JSON integration, comparison, evidence and compliance | Validated nine-document bundle and 23 risk findings |
| 4 | Authenticated API and Streamlit dashboard | Risk view with filters, evidence and exports |
| 5 | Unit/API tests, evaluation, regression, demonstration and closure | Local evidence and reviewed commit |

### Architecture

```mermaid
flowchart TD
 A[Week 5 extraction] --> C[Week 7 adapters and manifest]
 B[Week 6 comparison] --> C
 C --> D[Validated assessment request]
 D --> E[Risk engine]
 E --> F[Severity, confidence, evidence and recommended action]
 F --> G[Authenticated FastAPI risk endpoint]
 G --> H[Streamlit risk dashboard]
 F --> I[Evaluation and regression results]
```

Use deterministic rules, not an LLM, for decisions. Reuse the existing project and its authentication. No new embeddings, FAISS index, database or Docker rebuild is necessary for these steps. Thresholds are demonstration settings, not formal organizational policies.

### Contents and how to use this guide

Every new Python file is reproduced below in full. The actual manifest generator and main.py registration incorporate the later corrections established during implementation. Files already implemented locally should not be replaced or regenerated merely to follow this retrospective guide. Existing frontend navigation is patched at its actual integration points rather than guessing the whole host application.

All PowerShell commands explicitly use either the project root or backend directory. Never run a relative `../evaluation` command from the project root.

# Day 1 — Risk design, schemas, severity and normalization
**Objective:** Define canonical contracts and configurable rules.

## 1.1 Environment and directories

From the project root:

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant
.\venv\Scripts\Activate.ps1
git branch --show-current
git status --short
# If not already on the existing branch:
# git switch project-2-decision-intelligence
$folders = @(
    "backend\app\services\risk_detection",
    "backend\tests\risk_detection",
    "evaluation\datasets\week7",
    "evaluation\results\week7"
)
foreach ($folder in $folders) {
    New-Item -ItemType Directory -Path $folder -Force | Out-Null
}
```

## 1.2 Rule registry

| ID | Category / purpose |
|---|---|
| R001 | Required field not reliably extracted |
| R002 | Invalid required date or number |
| R003 | Negative transaction total |
| R004 | Unusual INR transaction total |
| R005 | Invalid or uncertain deadline |
| R006 | Upcoming or passed deadline |
| R007 | Potential duplicate invoice |
| R008 | Uncertain relationship applicability |
| R009 | Missing or incompatible currency |
| R010 | Comparable numerical field unavailable |
| R011 | Invoice/PO discrepancy |
| R012 | Applicable price limit cannot be evaluated |
| R013 | Applicable price limit exceeded |
| R014 | Week 6 contradiction requiring review |
| R015 | Material contract version change |
| R016 | Decision-relevant comparison uncertainty |

## 1.3 Severity and confidence
Severity expresses potential impact; confidence expresses support, not probability. A high severity finding can have low confidence. Low: minor discrepancy. Medium: verification or moderate risk. High: priority review. Critical: substantial reviewed applicable limit exceedance.

| Threshold | Demonstration configuration |
|---|---:|
| Medium financial discrepancy | 2% |
| High financial discrepancy | 10% |
| Critical compliance exceedance | 25% |
| Deadline warning window | 30 days |
| High-priority deadline window | 7 days |
| Large INR total | INR 1,000,000 |

Required fields follow Week 5: invoice_number, invoice_date, vendor_name, total_amount; po_number, po_date, supplier_name, total_amount; contract_number, party_a, party_b, effective_date; policy_number, policy_name, maximum_unit_price.

## 1.4 Complete risk schema

**File:** `backend/app/services/risk_detection/schemas.py`

Complete code:

```python
"""Week 7 canonical contracts. All evidence is supplied, never generated."""
from __future__ import annotations
from datetime import date
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Kind = Literal["invoice", "purchase_order", "contract", "compliance"]
FieldState = Literal["extracted", "missing", "invalid", "uncertain"]
Severity = Literal["low", "medium", "high", "critical"]
Category = Literal["financial", "missing_information", "contradiction", "duplicate",
                   "deadline", "compliance", "change", "data_quality"]
Change = Literal["added", "removed", "modified", "unchanged", "contradiction", "uncertain"]

class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class Evidence(Model):
    document_id: str = Field(min_length=1)
    field: str = Field(min_length=1)
    quotation: str = Field(min_length=1)
    source_document: str | None = None
    page: int | None = Field(default=None, ge=1)
    chunk_id: str | None = None
    start_index: int | None = Field(default=None, ge=0)
    end_index: int | None = Field(default=None, ge=0)
    offset_type: Literal["chunk", "quotation"] | None = None
    # This is the upstream claim, not independent verification by this engine.
    upstream_verified: bool | None = None

    @model_validator(mode="after")
    def offsets(self):
        if (self.start_index is None) != (self.end_index is None):
            raise ValueError("Both offsets must be supplied together")
        if self.start_index is not None:
            if self.end_index <= self.start_index or self.offset_type is None:
                raise ValueError("Offsets require a valid range and offset_type")
        return self

class DocumentSnapshot(Model):
    document_id: str = Field(min_length=1)
    logical_document_id: str | None = None
    document_type: Kind
    source_document: str | None = None
    fields: dict[str, Any]
    field_status: dict[str, FieldState]
    evidence: list[Evidence] = Field(default_factory=list)
    @model_validator(mode="after")
    def own_evidence(self):
        if any(e.document_id != self.document_id for e in self.evidence):
            raise ValueError("Snapshot evidence must refer to that snapshot")
        return self

class DocumentLink(Model):
    # Direction matters: invoice -> PO; transaction -> contract/policy.
    subject_id: str
    reference_id: str
    relationship: Literal["invoice_po", "price_limit", "version"]
    applicability: Literal["confirmed", "unknown", "not_applicable"] = "unknown"
    basis: str | None = None
    @model_validator(mode="after")
    def require_basis(self):
        if self.subject_id == self.reference_id:
            raise ValueError("A link needs two different documents")
        if self.applicability == "confirmed" and not self.basis:
            raise ValueError("Confirmed applicability requires a documented basis")
        return self

class ComparisonChange(Model):
    baseline_id: str
    target_id: str
    field: str
    change_type: Change
    old_value: Any = None
    new_value: Any = None
    review_required: bool = False
    evidence: list[Evidence] = Field(default_factory=list)

class AssessmentRequest(Model):
    as_of_date: date
    documents: list[DocumentSnapshot] = Field(min_length=1, max_length=100)
    links: list[DocumentLink] = Field(default_factory=list, max_length=500)
    comparisons: list[ComparisonChange] = Field(default_factory=list, max_length=2000)
    @model_validator(mode="after")
    def references(self):
        by_id = {d.document_id:d for d in self.documents}
        if len(by_id) != len(self.documents):
            raise ValueError("Document IDs must be unique")
        links = set()
        for l in self.links:
            if l.subject_id not in by_id or l.reference_id not in by_id:
                raise ValueError("A link refers to an unknown document")
            key = (l.subject_id,l.reference_id,l.relationship)
            if key in links:
                raise ValueError("Duplicate link")
            links.add(key)
            s,r=by_id[l.subject_id].document_type,by_id[l.reference_id].document_type
            if l.relationship == "invoice_po" and (s,r)!=("invoice","purchase_order"):
                raise ValueError("invoice_po requires invoice -> purchase_order")
            if l.relationship == "price_limit" and (s not in ("invoice","purchase_order") or
                                                    r not in ("contract","compliance")):
                raise ValueError("price_limit requires transaction -> contract/compliance")
            if l.relationship == "version" and s != r:
                raise ValueError("Version link requires matching document types")
            if l.relationship == "version" and l.applicability == "confirmed":
                a,b=by_id[l.subject_id].logical_document_id,by_id[l.reference_id].logical_document_id
                if not a or a != b:
                    raise ValueError("Confirmed version link needs equal known logical IDs")
        seen_changes=set()
        for c in self.comparisons:
            if c.baseline_id==c.target_id or c.baseline_id not in by_id or c.target_id not in by_id:
                raise ValueError("Comparison refers to invalid document IDs")
            change_key=(c.baseline_id,c.target_id,c.field)
            if change_key in seen_changes:
                raise ValueError("Duplicate comparison field for the same directed document pair")
            seen_changes.add(change_key)
            if any(e.document_id not in (c.baseline_id,c.target_id) for e in c.evidence):
                raise ValueError("Comparison evidence must refer to comparison documents")
        return self

class RiskFinding(Model):
    finding_id: str
    rule_id: str
    category: Category
    severity: Severity
    confidence: Literal["low","medium","high"]
    review_required: bool = True
    document_ids: list[str]
    fields: list[str]
    explanation: str
    severity_reason: str
    recommended_action: str
    values: dict[str, Any] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)
    evidence_status: Literal["unavailable", "partial_or_unverified", "upstream_verified_quotes"]
    expected_evidence: list[str] = Field(default_factory=list)

class AssessmentResult(Model):
    schema_version: Literal["1.0"] = "1.0"
    rule_config_version: str
    as_of_date: date
    assessment_status: Literal["no_findings", "review_required"]
    document_count: int
    severity_counts: dict[Severity,int]
    findings: list[RiskFinding]
    limitations: list[str]
```

## 1.5 Configuration

**File:** `backend/app/services/risk_detection/config.py`

Complete code:

```python
from dataclasses import dataclass
from decimal import Decimal

# These are Week 7 demonstration settings, NOT an approved business policy.
@dataclass(frozen=True)
class RiskConfig:
    version: str = "demo-1.0"
    medium_delta_pct: Decimal = Decimal("2")
    high_delta_pct: Decimal = Decimal("10")
    critical_limit_excess_pct: Decimal = Decimal("25")
    deadline_warning_days: int = 30
    deadline_high_days: int = 7
    unusual_inr_total: Decimal = Decimal("1000000")

    def __post_init__(self):
        decimals = (self.medium_delta_pct,self.high_delta_pct,
                    self.critical_limit_excess_pct,self.unusual_inr_total)
        if any(not isinstance(v,Decimal) or not v.is_finite() or v<=0 for v in decimals):
            raise ValueError("Thresholds must be finite positive Decimal values")
        if self.medium_delta_pct > self.high_delta_pct:
            raise ValueError("Medium delta cannot exceed high delta")
        if self.critical_limit_excess_pct < self.high_delta_pct:
            raise ValueError("Critical compliance threshold must be >= high discrepancy threshold")
        if not 0<=self.deadline_high_days<=self.deadline_warning_days:
            raise ValueError("Invalid deadline window")

REQUIRED = {
    "invoice": ("invoice_number","invoice_date","vendor_name","total_amount"),
    "purchase_order": ("po_number","po_date","supplier_name","total_amount"),
    "contract": ("contract_number","party_a","party_b","effective_date"),
    "compliance": ("policy_number","policy_name","maximum_unit_price"),
}
DEADLINE_FIELDS = ("due_date","payment_due_date","renewal_date","expiry_date","expiration_date")
```

## 1.6 Normalization

**File:** `backend/app/services/risk_detection/normalization.py`

Complete code:

```python
from datetime import date
from decimal import Decimal, InvalidOperation
import re
import unicodedata

def known(doc, field):
    value = doc.fields.get(field)
    return doc.field_status.get(field)=="extracted" and value is not None and (
        not isinstance(value,str) or bool(value.strip()))

def value_of(doc, field):
    return doc.fields.get(field) if known(doc,field) else None

def number(doc,field):
    value = value_of(doc,field)
    if value is None or isinstance(value,bool):
        return None
    try:
        result=Decimal(str(value))
        # Do not normalize ambiguous comma grouping, currency symbols, etc.
        return result if result.is_finite() else None
    except (InvalidOperation, ValueError, TypeError):
        return None

def identity(value):
    if not isinstance(value,str):
        return None
    return " ".join(unicodedata.normalize("NFKC",value).casefold().split()) or None

def currency(doc):
    val=value_of(doc,"currency")
    if isinstance(val,str) and re.fullmatch(r"[A-Za-z]{3}",val.strip()):
        return val.strip().upper()
    return None

def parsed_date(doc,field):
    value=value_of(doc,field)
    if isinstance(value,date):
        return value
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None
```

## 1.7 Initial package initializer
**File:** `backend/app/services/risk_detection/__init__.py` (Day 1 only; update on Day 2).

```python
from .schemas import AssessmentRequest, AssessmentResult, DocumentSnapshot
from .config import RiskConfig

__all__ = ["AssessmentRequest", "AssessmentResult", "DocumentSnapshot", "RiskConfig"]
```

## 1.8 Validate Day 1

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
@'
from app.services.risk_detection import RiskConfig, DocumentSnapshot
from app.services.risk_detection.normalization import number, currency, parsed_date

doc = DocumentSnapshot(
    document_id="INV-1001", document_type="invoice",
    fields={"total_amount":"120000","currency":"INR","invoice_date":"2026-12-01"},
    field_status={"total_amount":"extracted","currency":"extracted","invoice_date":"extracted"}
)
print(RiskConfig())
print("Amount:", number(doc,"total_amount"))
print("Currency:", currency(doc))
print("Date:", parsed_date(doc,"invoice_date"))
assert number(doc,"total_amount")==120000 and currency(doc)=="INR"
print("DAY 1 VALIDATION: PASSED")
'@ | python
```

Expected amount 120000, currency INR, date 2026-12-01. Day 1 acceptance: contracts and normalization import successfully; thresholds are valid; no assumed values for unknown statuses.

# Day 2 — Deterministic risk and anomaly engine
**Objective:** Detect document-level and cross-document risks without re-extracting documents.

## 2.1 Financial calculations
Use Decimal arithmetic. For PO 1000 and invoice 1200, absolute discrepancy = abs(1200 - 1000) / abs(1000) × 100 = 20%. For PO total 100000 and invoice 120000, the signed delta is 20000 and percentage is 20%. These related findings are not additive losses. A zero baseline does not yield a percentage. Currency must align. Duplicate keys use normalized invoice number and vendor; known versions of one logical document are excluded. Deadlines use the explicitly supplied as_of_date, and a passed deadline does not prove an obligation remains outstanding.

## 2.2 Complete engine
The following engine also includes Day 3 comparison and compliance rules so it does not need to be replaced on Day 3.

**File:** `backend/app/services/risk_detection/engine.py`

Complete code:

```python
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import json
from .config import RiskConfig, REQUIRED, DEADLINE_FIELDS
from .normalization import known, value_of, number, currency, identity, parsed_date
from .schemas import AssessmentRequest, AssessmentResult, RiskFinding, Evidence

class RiskEngine:
    def __init__(self, config: RiskConfig | None = None):
        self.config = config or RiskConfig()

    def assess(self, request: AssessmentRequest) -> AssessmentResult:
        docs = {d.document_id:d for d in request.documents}
        findings = {}
        cfg = self.config

        def emit(rule, category, severity, ids, fields, explanation, reason, action,
                 values=None, expected=None, extra=(), confidence=None):
            ids, fields = sorted(set(ids)), sorted(set(fields))
            expected = list(expected if expected is not None else [(i,f) for i in ids for f in fields])
            all_evidence = [e for i in ids for e in docs[i].evidence] + list(extra)
            selected = {}
            for e in all_evidence:
                if (e.document_id,e.field) in expected:
                    selected[e.model_dump_json()]=e
            evidence = list(selected.values())
            verified={(e.document_id,e.field) for e in evidence if e.upstream_verified is True}
            fully_verified = bool(expected) and set(expected)<=verified
            evidence_status = ("upstream_verified_quotes" if fully_verified else
                               "partial_or_unverified" if evidence else "unavailable")
            # Confidence is a conservative judgment about source coverage and input
            # certainty, not an empirical probability or semantic verification.
            confidence = confidence or ("high" if fully_verified else "medium" if evidence else "low")
            if not evidence:
                confidence="low"
            if not fully_verified and confidence=="high":
                confidence="medium" if evidence else "low"
            key=json.dumps([rule,ids,fields],separators=(",",":"))
            finding=RiskFinding(
                finding_id=sha256(key.encode()).hexdigest()[:20], rule_id=rule, category=category,
                severity=severity, confidence=confidence, document_ids=ids, fields=fields,
                explanation=explanation, severity_reason=reason, recommended_action=action,
                values=values or {}, evidence=evidence, evidence_status=evidence_status,
                expected_evidence=[f"{i}:{f}" for i,f in expected])
            if key not in findings:
                findings[key]=finding
            return key

        # Day 2: single-document checks.
        duplicate_groups=defaultdict(list)
        for doc in request.documents:
            i=doc.document_id
            for field in REQUIRED[doc.document_type]:
                if not known(doc,field):
                    state=doc.field_status.get(field,"unknown")
                    emit("R001","missing_information","medium",[i],[field],
                         f"Required field {field} is not reliably extracted.",
                         "Required data is unavailable; source omission is not established.",
                         "Inspect the source, correct extraction or obtain the missing information.",
                         {"field_state":state},confidence="low")
                elif (field in ("invoice_date","po_date","effective_date") and
                      parsed_date(doc,field) is None) or (
                      field in ("total_amount","maximum_unit_price") and number(doc,field) is None):
                    emit("R002","data_quality","medium",[i],[field],
                         f"Required field {field} cannot be normalized.",
                         "Invalid date or numeric representation prevents reliable assessment.",
                         "Verify the source and rerun structured extraction.",confidence="low")

            total=number(doc,"total_amount")
            if doc.document_type in ("invoice","purchase_order") and total is not None:
                if total<0:
                    emit("R003","financial","medium",[i],["total_amount"],
                         "Negative transaction total requires reconciliation.",
                         "Negative amount may be a credit note or extraction anomaly.",
                         "Verify transaction type and amount before further processing.",
                         {"total":str(total)})
                elif currency(doc)=="INR" and total>=cfg.unusual_inr_total:
                    emit("R004","financial","medium",[i],["total_amount","currency"],
                         "Transaction total meets the configured INR amount threshold.",
                         "Deterministic amount threshold, not statistical outlier detection.",
                         "Check supporting approval and expected transaction amount.",
                         {"total":str(total),"threshold":str(cfg.unusual_inr_total),"currency":"INR"})

            if doc.document_type=="invoice":
                inv=identity(value_of(doc,"invoice_number")); vendor=identity(value_of(doc,"vendor_name"))
                if inv and vendor:
                    duplicate_groups[(inv,vendor)].append(doc)

            # Only evaluate extracted, valid, explicitly selected deadline fields.
            for field in DEADLINE_FIELDS:
                if field not in doc.fields or doc.fields[field] is None:
                    continue
                deadline=parsed_date(doc,field)
                if deadline is None:
                    emit("R005","data_quality","medium",[i],[field],
                         f"Deadline {field} is invalid or uncertain.",
                         "No valid extracted ISO date is available.",
                         "Confirm the deadline from the document.",confidence="low")
                    continue
                days=(deadline-request.as_of_date).days
                if days<=cfg.deadline_warning_days:
                    severity="high" if days<=cfg.deadline_high_days else "medium"
                    label="has passed" if days<0 else "is due today" if days==0 else "is upcoming"
                    emit("R006","deadline",severity,[i],[field],
                         f"{field} {label} relative to the specified assessment date.",
                         "Within high-priority deadline window." if severity=="high" else
                         "Within configured warning window.",
                         "Check status, amendments and outstanding obligations; assign an owner.",
                         {"deadline":deadline.isoformat(),"days_remaining":days})

        # A candidate is a group of distinct logical documents sharing identifiers.
        for (inv,vendor), group in duplicate_groups.items():
            logical={d.logical_document_id or d.document_id for d in group}
            if len(logical)>1:
                ids=[d.document_id for d in group]
                emit("R007","duplicate","high",ids,["invoice_number","vendor_name"],
                     "Potential duplicate invoices share normalized invoice number and vendor.",
                     "Selected records share an exact identity key; missing logical IDs may conceal version relationships.",
                     "Reconcile version history, original invoices and payment ledger; do not assume duplicate payment.",
                     {"normalized_invoice_number":inv,"normalized_vendor":vendor,
                      "logical_record_count":len(logical)},confidence="medium")

        # Day 3: pairwise rules require reviewed relationship applicability.
        handled=set()
        for link in request.links:
            a,b=docs[link.subject_id],docs[link.reference_id]
            ids=[a.document_id,b.document_id]
            if link.applicability=="not_applicable":
                continue
            if link.applicability=="unknown":
                emit("R008","compliance" if link.relationship=="price_limit" else "data_quality",
                     "medium",ids,[link.relationship],
                     f"Applicability of {link.relationship} relationship is not established.",
                     "No defensible basis for applying a cross-document rule.",
                     "Confirm document linkage, effective dates, scope, amendments and approvals.",
                     {"relationship":link.relationship},expected=[],confidence="low")
                continue

            if link.relationship in ("invoice_po","price_limit"):
                ca,cb=currency(a),currency(b)
                same_currency=ca is not None and ca==cb
                if not same_currency:
                    emit("R009","data_quality","medium",ids,["currency"],
                         "Currency is missing, invalid or different across linked documents.",
                         "Monetary comparison is not interpretable without aligned currency.",
                         "Verify both currencies and approved conversion basis before comparing.",
                         {"subject_currency":ca,"reference_currency":cb},confidence="low")
            if link.relationship=="invoice_po":
                for field in ("unit_price","total_amount","quantity"):
                    if field!="quantity" and not same_currency:
                        continue
                    x,y=number(a,field),number(b,field)
                    handled.add((frozenset(ids),field))
                    if x is None or y is None:
                        emit("R010","missing_information","medium",ids,[field],
                             f"Cannot reliably compare {field} across invoice and purchase order.",
                             "Comparable numeric extraction is unavailable.",
                             "Verify both source documents and correct the extraction.",confidence="low")
                        continue
                    if x==y: continue
                    delta=x-y
                    pct=(abs(delta)/abs(y)*100) if y!=0 else None
                    severity=("high" if pct is None or pct>=cfg.high_delta_pct else
                              "medium" if pct>=cfg.medium_delta_pct else "low")
                    emit("R011","financial",severity,ids,[field],
                         f"Invoice {field} differs from the linked purchase order.",
                         "Zero reference prevents a percentage calculation." if pct is None else
                         f"Absolute discrepancy is {pct:.2f}% of the purchase order reference.",
                         "Reconcile the approved purchase order, invoice and any authorized changes.",
                         {"invoice":str(x),"purchase_order":str(y),"signed_delta":str(delta),
                          "absolute_pct":str(pct) if pct is not None else None,
                          "currency":ca if field!="quantity" else None,"link_basis":link.basis},
                         expected=[(a.document_id,field),(b.document_id,field)] +
                                  ([(a.document_id,"currency"),(b.document_id,"currency")]
                                   if field!="quantity" else []))
            elif link.relationship=="price_limit":
                if not same_currency: continue
                actual=number(a,"unit_price"); limit=number(b,"maximum_unit_price")
                handled.add((frozenset(ids),"unit_price"))
                required=[(a.document_id,"unit_price"),(b.document_id,"maximum_unit_price"),
                          (a.document_id,"currency"),(b.document_id,"currency")]
                if actual is None or limit is None or limit<=0:
                    emit("R012","compliance","medium",ids,["unit_price","maximum_unit_price"],
                         "Applicable price limit cannot be reliably evaluated.",
                         "A required numeric value is missing, invalid or a nonpositive limit.",
                         "Confirm the approved limit and actual unit price in original documents.",
                         expected=required,confidence="low")
                    continue
                if actual>limit:
                    excess=(actual-limit)/limit*100
                    severity="critical" if excess>=cfg.critical_limit_excess_pct else "high"
                    emit("R013","compliance",severity,ids,["unit_price","maximum_unit_price"],
                         "Transaction unit price exceeds the specified applicable limit.",
                         f"Price exceeds the reviewed limit by {excess:.2f}%.",
                         "Escalate to the responsible reviewer; check exceptions and amendments before approval.",
                         {"actual":str(actual),"limit":str(limit),"excess_pct":str(excess),
                          "currency":ca,"link_basis":link.basis},expected=required)

        # Use Week 6 change classifications. No claim of wrongdoing from a change.
        # Only a confirmed reviewed invoice/PO link permits a contradiction to become
        # a direct cross-document discrepancy; other contradictions need linkage review.
        confirmed_pairs={frozenset((l.subject_id,l.reference_id)) for l in request.links
                         if l.applicability=="confirmed" and l.relationship=="invoice_po"}
        version_pairs={frozenset((l.subject_id,l.reference_id)) for l in request.links
                       if l.applicability=="confirmed" and l.relationship=="version"}
        for c in request.comparisons:
            ids=[c.baseline_id,c.target_id]; pair=frozenset(ids)
            if c.change_type=="contradiction":
                # Numeric contradictions covered by R011/R010/R009 are not repeated.
                if (pair,c.field) in handled or (pair in confirmed_pairs and
                     c.field in ("total_amount","unit_price","quantity","currency")):
                    continue
                established=pair in confirmed_pairs
                emit("R014","contradiction","medium",ids,[c.field],
                     "Week 6 reports a contradiction requiring review." if established else
                     "Week 6 reports a contradiction; comparison applicability needs review.",
                     "Text differences or extraction labels may explain the finding.",
                     "Inspect both quotations, align field meanings and confirm the relationship.",
                     {"old_value":c.old_value,"new_value":c.new_value},
                     extra=c.evidence,confidence="low" if not established else "medium")
            elif c.change_type in ("added","removed","modified") and pair in version_pairs and c.field in (
                "maximum_unit_price","renewal_date","payment_terms","audit_clause","confidentiality_clause",
                "expiry_date","termination_clause"):
                emit("R015","change","medium",ids,[c.field],
                     f"Week 6 reports a material {c.change_type} change in {c.field}.",
                     "A material version change warrants business review; it is not a confirmed contradiction.",
                     "Review contractual impact and approval of the revised version.",
                     {"old_value":c.old_value,"new_value":c.new_value},extra=c.evidence,
                     confidence="medium")
            elif c.change_type=="uncertain" and c.review_required and (
                    c.field in ("unit_price","total_amount","maximum_unit_price","renewal_date",
                                "payment_terms","po_reference","audit_clause")):
                if (pair,c.field) in handled:
                    continue
                emit("R016","data_quality","medium",ids,[c.field],
                     "Week 6 marks a decision-relevant comparison as uncertain.",
                     "Extraction uncertainty prevents a definitive risk conclusion.",
                     "Verify the corresponding source passages and correct the comparison input.",
                     extra=c.evidence,confidence="low")

        order={"critical":0,"high":1,"medium":2,"low":3}
        result=sorted(findings.values(),key=lambda f:(order[f.severity],f.rule_id,f.finding_id))
        counts={s:sum(f.severity==s for f in result) for s in order}
        return AssessmentResult(rule_config_version=cfg.version,as_of_date=request.as_of_date,
            assessment_status="review_required" if result else "no_findings",
            document_count=len(docs),severity_counts=counts,findings=result,
            limitations=["Rules assess the supplied snapshots and reviewed links; they do not authenticate them.",
                "Evidence verification labels are inherited from upstream, not independently reproduced.",
                "No findings is not a clearance decision; only covered rules and supplied fields were assessed.",
                "Demo thresholds are not approved policy; duplicate candidates are not confirmed duplicate payments.",
                "Related amount/price findings are not additive financial exposure."])
```

## 2.3 Final package initializer (replace only the Day 1 initializer)

**File:** `backend/app/services/risk_detection/__init__.py`

Complete code:

```python
from .schemas import AssessmentRequest, AssessmentResult, DocumentSnapshot
from .config import RiskConfig
from .engine import RiskEngine

__all__ = ["AssessmentRequest","AssessmentResult","DocumentSnapshot","RiskConfig","RiskEngine"]
```

## 2.4 Generate all ten synthetic scenarios and demo JSON

**File:** `backend/scripts/create_week7_fixtures.py`

Complete code:

```python
"""Create ten synthetic, explicitly authored Week 7 evaluation scenarios.
Do not overwrite an independently reviewed dataset: use --force deliberately.
"""
from __future__ import annotations
import argparse,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DEST=ROOT/"evaluation"/"datasets"/"week7"

def doc(id,kind,fields,logical=None,missing=(),quotes=()):
    # Test-only quotation strings and upstream verification flags are simulated.
    return {"document_id":id,"logical_document_id":logical or id,
            "document_type":kind,"source_document":f"{id}.docx","fields":fields,
            "field_status":{k:"missing" if k in missing else "extracted" for k in fields},
            "evidence":[{"document_id":id,"field":field,
                         "quotation":f"{field}: {fields[field]}",
                         "source_document":f"{id}.docx","upstream_verified":True}
                        for field in quotes]}

def invoice(id="INV-1001",**overrides):
    return doc(id,"invoice",{"invoice_number":"INV-1001","invoice_date":"2026-12-01",
        "vendor_name":"XYZ Supplies","total_amount":"120000","unit_price":"1200",
        "quantity":"100","currency":"INR",**overrides},quotes=("unit_price","total_amount","currency",
                                                              "vendor_name","invoice_number"))
def po(**overrides):
    return doc("PO-1001","purchase_order",{"po_number":"PO-1001","po_date":"2026-12-01",
        "supplier_name":"XYZ Supplies","total_amount":"100000","unit_price":"1000",
        "quantity":"100","currency":"INR",**overrides},quotes=("unit_price","total_amount","currency","supplier_name"))
def policy():
    return doc("CP-1001","compliance",{"policy_number":"CP-1001","policy_name":"Purchase limit",
        "maximum_unit_price":"1000","currency":"INR"},quotes=("maximum_unit_price","currency"))
def contract(id="CT-V1",logical="CT-1001",**overrides):
    return doc(id,"contract",{"contract_number":"CT-1001","party_a":"Buyer",
        "party_b":"Supplier","effective_date":"2026-01-01",**overrides},logical)
def link(a,b,relationship,applicability="confirmed"):
    return {"subject_id":a,"reference_id":b,"relationship":relationship,
        "applicability":applicability,"basis":"Synthetic fixture: applicability stipulated for test"
          if applicability=="confirmed" else None}
def expected(rule,ids,fields,severity):
    return {"rule_id":rule,"document_ids":sorted(ids),"fields":sorted(fields),"severity":severity}
def sc(id,description,docs,expected_findings,links=(),comparisons=()):
    return {"scenario_id":id,"description":description,"review_status":"author_defined_pending_user_review",
        "assessment":{"as_of_date":"2026-12-21","documents":docs,"links":list(links),
                     "comparisons":list(comparisons)},"expected_findings":expected_findings}

def scenarios():
    pair=["INV-1001","PO-1001"]
    mismatch=link("INV-1001","PO-1001","invoice_po")
    match=invoice(unit_price="1000",total_amount="100000")
    d=invoice(vendor_name=None); d["field_status"]["vendor_name"]="missing"
    d["evidence"]=[e for e in d["evidence"] if e["field"]!="vendor_name"]
    duplicate=invoice("INV-COPY")
    future=contract(renewal_date="2027-01-01")
    past=contract("CT-V2",logical="CT-2001",renewal_date="2026-12-19")
    unknown=link("INV-1001","CP-1001","price_limit","unknown")
    confirmed=link("INV-1001","CP-1001","price_limit")
    missing_currency=invoice(currency=None,unit_price="1000",total_amount="100000")
    missing_currency["field_status"]["currency"]="missing"
    missing_currency["evidence"]=[e for e in missing_currency["evidence"] if e["field"]!="currency"]
    comparisons=[{"baseline_id":"PO-1001","target_id":"INV-1001","field":"supplier_name",
        "change_type":"contradiction","old_value":"XYZ Supplies","new_value":"Supplier XYZ Supplies",
        "review_required":True},
        {"baseline_id":"PO-1001","target_id":"INV-1001","field":"po_reference",
         "change_type":"uncertain","review_required":True}]
    versions=[contract(payment_terms="30 days"),contract("CT-V2",payment_terms="45 days")]
    return [
      sc("W7R001","Invoice/PO financial discrepancies, based on reported Week 6 values",
         [invoice(),po()],[expected("R011",pair,["unit_price"],"high"),
            expected("R011",pair,["total_amount"],"high")],[mismatch]),
      sc("W7R002","Matched invoice and purchase order: no findings",
         [match,po()],[],[mismatch]),
      sc("W7R003","Required vendor name missing from extraction",[d],
         [expected("R001",["INV-1001"],["vendor_name"],"medium")]),
      sc("W7R004","Potential duplicate, distinct logical records",[invoice(),duplicate],
         [expected("R007",["INV-1001","INV-COPY"],["invoice_number","vendor_name"],"high")]),
      sc("W7R005","Upcoming and passed contract deadlines",[future,past],
         [expected("R006",["CT-V1"],["renewal_date"],"medium"),
          expected("R006",["CT-V2"],["renewal_date"],"high")]),
      sc("W7R006","Price limit applicability unknown",[invoice(),policy()],
         [expected("R008",["INV-1001","CP-1001"],["price_limit"],"medium")],[unknown]),
      sc("W7R007","Confirmed applicable limit exceeded by 30%",[invoice(unit_price="1300"),policy()],
         [expected("R013",["INV-1001","CP-1001"],["maximum_unit_price","unit_price"],"critical")],
         [confirmed]),
      sc("W7R008","Comparison contradiction and uncertainty, matched numeric values",
         [match,po()],[expected("R014",pair,["supplier_name"],"medium"),
           expected("R016",pair,["po_reference"],"medium")],[mismatch],comparisons),
      sc("W7R009","Unusual high amount and controlled version change",
         [invoice(total_amount="1000000"),*versions],
         [expected("R004",["INV-1001"],["currency","total_amount"],"medium"),
          expected("R015",["CT-V1","CT-V2"],["payment_terms"],"medium")],
         [link("CT-V2","CT-V1","version")],[{"baseline_id":"CT-V1","target_id":"CT-V2",
           "field":"payment_terms","change_type":"modified","old_value":"30 days","new_value":"45 days"}]),
      sc("W7R010","Unknown currency prevents monetary comparison",[missing_currency,po()],
          [expected("R009",pair,["currency"],"medium")],[mismatch]),
    ]

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--force",action="store_true")
    args=parser.parse_args()
    DEST.mkdir(parents=True,exist_ok=True)
    cases=scenarios()
    for file,data in [(DEST/"risk_scenarios.json",cases),(DEST/"demo_assessment.json",cases[0]["assessment"])]:
        if file.exists() and not args.force: raise SystemExit(f"Refusing to overwrite {file}")
        file.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print(f"Created {len(cases)} synthetic scenarios and demo bundle.")

if __name__=="__main__":main()
```

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
python .\scripts\create_week7_fixtures.py
```

The generator refuses to overwrite existing fixtures unless --force is explicitly supplied. Do not regenerate reviewed data. Output: evaluation/datasets/week7/risk_scenarios.json and demo_assessment.json. The values of the known PO/invoice discrepancy are reused, but test evidence and other fixture values are synthetic.

## 2.5 Run the demo risk assessment

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
@'
from pathlib import Path
from app.services.risk_detection import AssessmentRequest, RiskEngine
root = Path.cwd().parent
request = AssessmentRequest.model_validate_json(
    (root/"evaluation/datasets/week7/demo_assessment.json").read_text(encoding="utf-8-sig")
)
result = RiskEngine().assess(request)
print(result.model_dump_json(indent=2))
assert len(result.findings)==2 and result.severity_counts["high"]==2
output = root/"evaluation/results/week7/day2_risk_results.json"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(result.model_dump_json(indent=2),encoding="utf-8")
print("DAY 2 VALIDATION: PASSED")
'@ | python
```

Expected: 2 documents, 2 high R011 findings, no other findings. Core Day 2 rules include missing fields, threshold anomalies, duplicates, dates, and financial discrepancies. This is a rule-based baseline, not a statistical anomaly model.

# Day 3 — Actual integration, compliance, evidence and comparison
**Objective:** Consume existing Week 5 and Week 6 JSON, preserve source evidence, and assess actual documents.

## 3.1 Extraction and comparison adapters
The Week 7 canonical schema does not assume the original comparison service's internal signatures. The adapter imports actual JSON artifacts. Field statuses that are unsupported are conservatively mapped to uncertain; Week 6 comparison categories retain their original semantics.

**File:** `backend/app/services/risk_detection/adapters.py`

Complete code:

```python
"""Adapt existing JSON artifacts without importing guessed Week 5/6 interfaces."""
from __future__ import annotations
from collections.abc import Mapping
from .schemas import DocumentSnapshot, ComparisonChange, Evidence

def get_path(data, path):
    """An explicit list of dict keys and list indices; [] means the whole object."""
    for key in path:
        if not isinstance(key,(str,int)) or isinstance(key,bool):
            raise ValueError("JSON path keys must be strings or integer indices")
        if isinstance(data,list):
            if not isinstance(key,int) or key<0 or key>=len(data):
                raise ValueError(f"Invalid array index {key!r} in {path!r}")
            data=data[key]
        elif isinstance(data,Mapping):
            if key not in data:
                raise ValueError(f"Missing JSON path {path!r} at {key!r}")
            data=data[key]
        else:
            raise ValueError(f"Cannot resolve JSON path {path!r}")
    return data

def snapshot_from_extraction(envelope, *, document_id, logical_document_id=None,
                             aliases=None, evidence=()):
    """Week 5 envelope: document_type, fields, field_status, source_document.
    aliases maps risk canonical field -> original extraction field; no guessing.
    Evidence is supplied in canonical form after explicit upstream mapping.
    """
    raw_fields=envelope.get("fields")
    raw_status=envelope.get("field_status")
    if not isinstance(raw_fields,Mapping) or not isinstance(raw_status,Mapping):
        raise ValueError("Expected Week 5 fields and field_status mappings")
    fields=dict(raw_fields); status=dict(raw_status)
    for canonical, original in (aliases or {}).items():
        if original not in raw_fields:
            raise ValueError(f"Configured alias {original!r} not found in fields")
        fields[canonical]=raw_fields[original]
        status[canonical]=raw_status.get(original,"uncertain")
    allowed={"extracted","missing","invalid","uncertain"}
    # An unrecognized/absent status cannot become extracted by inference.
    statuses={key:val if isinstance(val,str) and val in allowed else "uncertain"
              for key,val in status.items()}
    for key in fields:
        statuses.setdefault(key,"uncertain")
    return DocumentSnapshot(document_id=document_id,
        logical_document_id=logical_document_id,document_type=envelope["document_type"],
        source_document=envelope.get("source_document"),fields=fields,field_status=statuses,
        evidence=[Evidence.model_validate(e) for e in evidence])

def mapped_evidence(raw, *, document_id, field, field_paths):
    """Read only explicitly mapped upstream fields; no synthetic offsets/IDs/verification."""
    allowed=set(Evidence.model_fields)-{"document_id","field"}
    if set(field_paths)-allowed:
        raise ValueError("Unsupported evidence mapping key")
    data={k:get_path(raw,path) for k,path in field_paths.items()}
    return Evidence(document_id=document_id,field=field,**data)

def comparison_from_week6(raw, *, baseline_id,target_id,field_paths,evidence=()):
    """Explicit mapping necessary because deployed Week 6 response shape may vary."""
    allowed={"field","change_type","old_value","new_value","review_required"}
    if set(field_paths)-allowed or not {"field","change_type"}<=set(field_paths):
        raise ValueError("Map field and change_type; optional old/new/review_required")
    mapped={k:get_path(raw,path) for k,path in field_paths.items()}
    return ComparisonChange(baseline_id=baseline_id,target_id=target_id,
         evidence=[Evidence.model_validate(e) for e in evidence],**mapped)
```

## 3.2 Complete assessment request builder

**File:** `backend/scripts/build_week7_request.py`

Complete code:

```python
"""Construct the canonical Week 7 assessment bundle from actual Week 5/6 JSON.
Run from backend: python scripts/build_week7_request.py --manifest ... --output ...
All artifact paths are relative to the manifest's directory unless absolute.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.risk_detection.adapters import (
    get_path, snapshot_from_extraction, comparison_from_week6, mapped_evidence)
from app.services.risk_detection import AssessmentRequest

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def build(manifest_path):
    m=load(manifest_path); base=manifest_path.parent
    def artifact(path,root):
        return get_path(load(base/path),root)
    def evidence_items(items,raw):
        output=[]
        for item in items:
            if "field_paths" not in item:
                output.append(item)  # Already canonical, supplied by reviewer.
                continue
            row=get_path(raw,item.get("root",[]))
            output.append(mapped_evidence(row,document_id=item["document_id"],
                field=item["field"],field_paths=item["field_paths"]).model_dump(mode="json"))
        return output
    documents=[]
    for spec in m["documents"]:
        raw=artifact(spec["extraction_path"],spec.get("root",[]))
        documents.append(snapshot_from_extraction(raw,document_id=spec["document_id"],
            logical_document_id=spec.get("logical_document_id"),aliases=spec.get("aliases",{}),
            evidence=evidence_items(spec.get("evidence",[]),raw)).model_dump(mode="json"))
    comparisons=[]
    for spec in m.get("comparisons",[]):
        raw=artifact(spec["comparison_path"],spec.get("root",[]))
        records=get_path(raw,spec["records_path"])
        if not isinstance(records,list):
            raise ValueError("Comparison records_path must resolve to a list")
        for index,row in enumerate(records):
            comparisons.append(comparison_from_week6(row,baseline_id=spec["baseline_id"],
                target_id=spec["target_id"],field_paths=spec["field_paths"],
                evidence=evidence_items(spec.get("evidence_by_index",{}).get(str(index),[]),row)
            ).model_dump(mode="json"))
    return AssessmentRequest(as_of_date=m["as_of_date"],documents=documents,
        links=m.get("links",[]),comparisons=comparisons)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    bundle=build(a.manifest.resolve())
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(bundle.model_dump_json(indent=2)+"\n",encoding="utf-8")
    print(f"Built {len(bundle.documents)} documents, {len(bundle.comparisons)} comparisons.")

if __name__=="__main__":
    main()
```

## 3.3 Controlled adapter example (optional replay)
The synthetic example validates adapter behavior before integrating real data. It creates four example JSON files in the Week 7 dataset directory. If already completed, skip this step. The explicit path prevents the earlier FileNotFoundError from running ../evaluation at the project root.

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
@'
import json
from pathlib import Path
root = Path(r"C:\Projects\Enterprise-AI-Knowledge-Assistant")/"evaluation/datasets/week7"
destination = root/"adapter_example"
request = json.loads((root/"demo_assessment.json").read_text(encoding="utf-8-sig"))
destination.mkdir(parents=True, exist_ok=True)
specs = []
for doc in request["documents"]:
    did = doc["document_id"]
    name = f"{did}_extraction_example.json"
    extraction = {
        "document_type":doc["document_type"], "source_document":doc["source_document"],
        "fields":doc["fields"], "field_status":doc["field_status"],
        "field_evidence":{e["field"]:{"quote":e["quotation"],"verified":e["upstream_verified"]} for e in doc["evidence"]}
    }
    (destination/name).write_text(json.dumps(extraction,indent=2),encoding="utf-8")
    specs.append({"document_id":did,"logical_document_id":doc["logical_document_id"],
        "extraction_path":name,"root":[],"evidence":[
        {"document_id":did,"field":e["field"],"root":["field_evidence",e["field"]],
         "field_paths":{"quotation":["quote"],"upstream_verified":["verified"]}}
        for e in doc["evidence"]]})
comparison={"changes":[
    {"field_name":"unit_price","category":"contradiction","before":"1000","after":"1200","needs_review":True},
    {"field_name":"total_amount","category":"contradiction","before":"100000","after":"120000","needs_review":True}
]}
(destination/"comparison_example.json").write_text(json.dumps(comparison,indent=2),encoding="utf-8")
manifest={"as_of_date":request["as_of_date"],"documents":specs,"links":request["links"],
    "comparisons":[{"comparison_path":"comparison_example.json","baseline_id":"PO-1001","target_id":"INV-1001",
    "records_path":["changes"],"field_paths":{"field":["field_name"],"change_type":["category"],
    "old_value":["before"],"new_value":["after"],"review_required":["needs_review"]}}]}
(destination/"manifest_example.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
print("Adapter example created:",destination.resolve())
'@ | python

python .\scripts\build_week7_request.py `
    --manifest ..\evaluation\datasets\week7\adapter_example\manifest_example.json `
    --output ..\evaluation\results\week7\adapter_demo_assessment.json
```

Expected: Built 2 documents, 2 comparisons. This example must never be mistaken for the actual manifest.

## 3.4 Actual artifact mappings established by diagnostic
The uploaded diagnostic confirmed six extraction envelopes at root; original evidence lists use source_quote, page_number, chunk_id and source_location; they have no explicit verified flag. Enriched contract evidence may use direct offsets without a scope; preserve only documented offset semantics. Week 6 comparison evidence has quotation, verified and offset_scope. A numeric chunk ID is converted to string for the canonical schema.

| Comparison | Baseline | Target | Records | Week 6 evaluation |
|---|---|---|---:|---|
| W6C001.json | PO-1001-V1 | PO-1001-V2 | 11 | Pass |
| W6C002.json | PO-1001-V1 | PO-1001-V3 | 11 | Pass |
| W6C003.json | CT-1001-V1 | CT-1001-V2 | 14 | Pass |
| W6C004.json | PO-1001 | INV-1001 | 6 | Pass |
| Total | | | 42 | 4/4 |

Actual records_path: ["comparison","comparisons",0,"changes"] for each observed pair. Map field_name, category, old_value, new_value, review_required. Paths are relative to the manifest's own directory; e.g. ../../results/week5/invoice_INV-1001_extraction.json. The invoice purchase_order_number matches the PO po_number. CP-1001's separate currency and policy applicability are not established; price-limit links remain unknown.

## 3.5/3.6 Generate the complete actual manifest and assessment
The successful local Day 3 command produced the two actual JSON files. No regeneration is required if they already exist. For reproducibility, the following standalone script recreates the same mapping logic from the actual artifacts; the three PO version envelopes are discovered at runtime. It preserves upstream-verified matching quotations, maps actual evidence into canonical records, and validates with the existing builder before replacing the example manifest. It is a consolidated version of the PowerShell here-string used earlier. Do not run on an unrelated dataset or substitute synthetic evidence.

**File (optional reusable reproduction script):** `backend/scripts/generate_week7_actual_assessment.py`

```python
"""Rebuild the actual Week 7 manifest from confirmed Week 5/6 artifacts."""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
W5 = ROOT / "evaluation/results/week5"
W6 = ROOT / "evaluation/results/week6"
DATA = ROOT / "evaluation/datasets/week7"
RESULTS = ROOT / "evaluation/results/week7"
DATA.mkdir(parents=True, exist_ok=True)
RESULTS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))
from build_week7_request import build
from app.services.risk_detection import AssessmentRequest

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def relative(path):
    return Path(os.path.relpath(path.resolve(), DATA.resolve())).as_posix()

def envelopes(value, path=None):
    path = [] if path is None else path
    found = []
    if isinstance(value, dict):
        if (isinstance(value.get("fields"), dict)
                and isinstance(value.get("field_status"), dict)
                and "document_type" in value):
            found.append((path, value))
        for key, item in value.items():
            found.extend(envelopes(item, path + [key]))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(envelopes(item, path + [index]))
    return found

def unique(directory, pattern):
    files = sorted(directory.glob(pattern))
    if len(files) != 1:
        raise ValueError(f"Expected exactly one {pattern}: {files}")
    return files[0]

definitions = [
    ("INV-1001", "INV-1001", W5/"invoice_INV-1001_extraction.json"),
    ("PO-1001", "PO-1001", W5/"purchase_order_PO-1001_extraction.json"),
    ("CP-1001", "CP-1001", W5/"compliance_CP-1001_extraction.json"),
    ("CT-1001", "CT-1001", W5/"contract_CT-1001_extraction.json"),
    ("CT-1001-V1", "CT-1001", W6/"extractions/enriched/contract_CT-1001-V1_extraction.json"),
    ("CT-1001-V2", "CT-1001", W6/"extractions/enriched/contract_CT-1001-V2_extraction.json"),
]
for v in (1,2,3):
    did = f"PO-1001-V{v}"
    definitions.append((did, "PO-1001", unique(W6/"extractions",f"*{did}_extraction.json")))

docs = {}
for did, logical, path in definitions:
    matches = envelopes(load(path))
    if len(matches) != 1:
        raise ValueError(f"Expected one envelope in {path}")
    root, envelope = matches[0]
    if Path(str(envelope.get("source_document"))).stem != did:
        raise ValueError(f"Source identity mismatch for {did}")
    docs[did] = {"logical":logical,"path":path,"root":root,"envelope":envelope}
    print("[OK]",did,path.name,"root:",root)

pairs = []
for filename, baseline, target in [
    ("W6C001.json","PO-1001-V1","PO-1001-V2"),
    ("W6C002.json","PO-1001-V1","PO-1001-V3"),
    ("W6C003.json","CT-1001-V1","CT-1001-V2"),
    ("W6C004.json","PO-1001","INV-1001"),
]:
    path=W6/filename
    matches=[(i,p) for i,p in enumerate(load(path)["comparison"]["comparisons"])
             if p["baseline"]["document_id"]==baseline and p["target"]["document_id"]==target]
    if len(matches)!=1:
        raise ValueError(f"Expected unique pair in {filename}")
    i,pair=matches[0]
    records=pair["changes"]
    if not isinstance(records,list):
        raise ValueError("Expected list of changes")
    pairs.append((path,baseline,target,i,records))
    print("[OK]",filename,baseline,"->",target,"fields:",len(records))

def canonical(raw,did,field):
    q=raw.get("quotation") or raw.get("source_quote")
    if not isinstance(q,str) or not q.strip():
        return None
    result={"document_id":did,"field":field,"quotation":q}
    source=raw.get("source_document")
    if source is not None:
        expected=docs[did]["envelope"].get("source_document")
        if Path(str(source)).name!=Path(str(expected)).name:
            raise ValueError(f"Evidence source mismatch: {did} {source}")
        result["source_document"]=str(source)
    page=raw.get("page",raw.get("page_number"))
    if isinstance(page,int) and not isinstance(page,bool) and page>=1:
        result["page"]=page
    chunk=raw.get("chunk_id")
    if chunk is not None:
        result["chunk_id"]=str(chunk)
    if isinstance(raw.get("verified"),bool):
        result["upstream_verified"]=raw["verified"]
    start,end,scope=raw.get("start_index"),raw.get("end_index"),raw.get("offset_scope")
    location=raw.get("source_location")
    if isinstance(location,dict) and chunk is not None and scope is None:
        start,end,scope=location.get("start_index"),location.get("end_index"),"chunk"
    if (type(start) is int and type(end) is int and 0<=start<end
            and scope in ("chunk","quotation")):
        result.update(start_index=start,end_index=end,offset_type=scope)
    return result

# Reuse upstream verification for matching quotation/source; not semantic verification.
def vkey(e):
    return (e["document_id"],e.get("source_document"),e["quotation"])

verified=set()
comparisons=[]
for path,baseline,target,i,records in pairs:
    evidence_by_index={}
    for j,record in enumerate(records):
        evidence=[]
        for did, raw_list in [(baseline,record.get("old_evidence",[])),
                              (target,record.get("new_evidence",[]))]:
            for raw in raw_list:
                e=canonical(raw,did,record["field_name"])
                if e is None:
                    continue
                evidence.append(e)
                if e.get("upstream_verified") is True and e.get("source_document"):
                    verified.add(vkey(e))
        if evidence:
            evidence_by_index[str(j)]=evidence
    comparisons.append({
        "comparison_path":relative(path),"baseline_id":baseline,"target_id":target,
        "root":[],"records_path":["comparison","comparisons",i,"changes"],
        "field_paths":{"field":["field_name"],"change_type":["category"],
                       "old_value":["old_value"],"new_value":["new_value"],
                       "review_required":["review_required"]},
        "evidence_by_index":evidence_by_index,
    })

specs=[]
for did,item in docs.items():
    evidence=[]
    field_evidence=item["envelope"].get("field_evidence",{})
    if not isinstance(field_evidence,dict):
        raise ValueError(f"Invalid field evidence: {did}")
    for field,raw_list in field_evidence.items():
        if raw_list is None:
            continue
        if not isinstance(raw_list,list):
            raise ValueError(f"Expected list: {did}.{field}")
        for raw in raw_list:
            e=canonical(raw,did,field)
            if e is None:
                continue
            if vkey(e) in verified:
                e["upstream_verified"]=True
            evidence.append(e)
    specs.append({"document_id":did,"logical_document_id":item["logical"],
                  "extraction_path":relative(item["path"]),"root":item["root"],
                  "aliases":{},"evidence":evidence})

inv=docs["INV-1001"]["envelope"]
po=docs["PO-1001"]["envelope"]
p=po["fields"].get("po_number")
confirmed=(p is not None and inv["fields"].get("purchase_order_number")==p
           and inv["field_status"].get("purchase_order_number")=="extracted"
           and po["field_status"].get("po_number")=="extracted")
links=[{"subject_id":"INV-1001","reference_id":"PO-1001","relationship":"invoice_po",
        "applicability":"confirmed" if confirmed else "unknown",
        "basis":f"Invoice purchase_order_number matches the extracted PO number {p}." if confirmed else None}]
for ref in ("CP-1001","CT-1001"):
    links.append({"subject_id":"INV-1001","reference_id":ref,"relationship":"price_limit",
                  "applicability":"unknown","basis":None})
for path,baseline,target,_,_ in pairs:
    logical=docs[baseline]["logical"]
    if logical==docs[target]["logical"]:
        links.append({"subject_id":target,"reference_id":baseline,"relationship":"version",
                      "applicability":"confirmed","basis":f"Existing Week 6 version comparison {path.name}; both documents share logical ID {logical}."})

manifest={"as_of_date":"2026-12-21","documents":specs,"links":links,"comparisons":comparisons}
temp=DATA/"actual_assessment_manifest.tmp.json"
destination=DATA/"actual_assessment_manifest.json"
assessment_path=RESULTS/"actual_assessment.json"
temp.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
try:
    assessment=build(temp)
    AssessmentRequest.model_validate(assessment.model_dump(mode="json"))
    assert len(assessment.documents)==9 and len(assessment.comparisons)==42
    temp.replace(destination)
    assessment_path.write_text(assessment.model_dump_json(indent=2)+"\n",encoding="utf-8")
finally:
    temp.unlink(missing_ok=True)
print("Documents:",len(assessment.documents))
print("Relationships:",len(assessment.links))
print("Comparison files:",len(comparisons))
print("Comparison records:",len(assessment.comparisons))
print("Document evidence records:",sum(len(s["evidence"]) for s in specs))
print("Comparison evidence records:",sum(len(e) for c in comparisons for e in c["evidence_by_index"].values()))
print("Invoice/PO relationship confirmed:",confirmed)
print("Manifest:",destination)
print("Assessment:",assessment_path)
print("STEP 3.6: PASSED")
```

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
# Only if the actual manifest or bundle needs reproducible regeneration:
python .\scripts\generate_week7_actual_assessment.py
```

Observed local result (Step 3.6 passed):

| Item | Observed |
|---|---:|
| Documents | 9 |
| Relationships | 6 |
| Comparison files | 4 |
| Comparison records | 42 |
| Document evidence records | 71 |
| Comparison evidence records | 53 |
| Invoice/PO relationship confirmed | True |

The generator writes evaluation/datasets/week7/actual_assessment_manifest.json and evaluation/results/week7/actual_assessment.json. Do not manually edit the old copied example manifest.
## 3.7 Run and save actual risk findings

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
@'
from pathlib import Path
from app.services.risk_detection import AssessmentRequest,RiskEngine
root = Path.cwd().parent/"evaluation/results/week7"
request = AssessmentRequest.model_validate_json((root/"actual_assessment.json").read_text(encoding="utf-8-sig"))
result = RiskEngine().assess(request)
(root/"day3_actual_risk_results.json").write_text(result.model_dump_json(indent=2),encoding="utf-8")
print("Documents:",result.document_count)
print("Comparisons:",len(request.comparisons))
print("Status:",result.assessment_status)
print("Total:",len(result.findings))
print("Severity:",result.severity_counts)
for f in result.findings:
    print(f.rule_id, f.severity, f.confidence, f.document_ids, f.fields, f.values, f.evidence_status)
    print(f.explanation, f.recommended_action)
    for e in f.evidence:
        print("Evidence:",e.document_id,e.field,e.quotation)
financial=[f for f in result.findings if f.rule_id=="R011" and set(f.document_ids)=={"INV-1001","PO-1001"}]
assert len(financial)==2 and all(f.severity=="high" for f in financial)
print("STEP 3.7: PASSED")
'@ | python
```

## 3.8 Actual local result and interpretation
User-reported output: assessment date 2026-12-21, 9 documents, 42 comparisons, review_required, 23 findings.

| Severity | Count |
|---|---:|
| Critical | 0 |
| High | 3 |
| Medium | 20 |
| Low | 0 |

| Category | Count |
|---|---:|
| Missing information (R001) | 9 |
| Deadline (R006) | 4 |
| Financial (R011) | 2 |
| Compliance applicability (R008) | 2 |
| Contradiction (R014) | 1 |
| Material contract change (R015) | 4 |
| Data quality (R016) | 1 |
| Total | 23 |

High risks: invoice due date 5 December 2026, 16 days before as-of date (payment status unknown); unit price 1000 → 1200 INR (20%, delta 200); invoice total 100000 → 120000 INR (20%, delta 20000). Both financial findings have upstream-verified quotations and high confidence. The fee/price findings are related, not additive independent losses.

Observed evidence distribution: 7 upstream_verified_quotes, 4 partial_or_unverified, 12 unavailable. 11/23 (47.83%) findings contain quotations. An absent source quote is expected for missing-field and unknown-applicability findings. A Week 6 verification flag is not independent authentication or semantic verification by the risk engine.

Contract changes: payment terms 30→45 days, maximum unit price 1000→1100 INR, renewal 2027-01-01→2027-04-01, audit clause added. These are change-review findings, not established violations. Original CT renewal and expiry share the same quotation; historical versions are included for demonstration, not active-only risk analysis.

Known refinements: supplier labels differ even though both source quotations match; repeated quotations may be inherited twice because evidence metadata differs; deduplication can be improved; PO version price changes are not separate R015 findings; the engine requires reviewed applicability and currency before evaluating compliance. Do not infer payment status or business losses.

Day 3 status: **Steps 3.6 and 3.7 passed locally**. Actual artifacts are complete. Proceed to Day 4 without regenerating them.

# Day 4 — Authenticated FastAPI and Streamlit integration
**Objective:** Expose the existing risk engine and display results through the existing authenticated application.

## 4.1 Complete API endpoint

**File:** `backend/app/api/endpoints/risk.py`

Complete code:

```python
"""Mount a risk router with the SAME mandatory auth dependency as Week 6."""
from collections.abc import Callable
from fastapi import APIRouter, Depends
from app.services.risk_detection import AssessmentRequest, AssessmentResult, RiskEngine

def build_risk_router(auth_dependency: Callable, engine: RiskEngine | None = None) -> APIRouter:
    if not callable(auth_dependency):
        raise ValueError("A real existing authentication dependency is mandatory")
    risk_engine=engine or RiskEngine()
    router=APIRouter(prefix="/risk", tags=["Risk Assessment"],
                     dependencies=[Depends(auth_dependency)])
    @router.post("/assess",response_model=AssessmentResult)
    def assess(payload: AssessmentRequest):
        return risk_engine.assess(payload)
    return router

# No unauthenticated module-level router. In main.py, call this factory with
# the exact existing auth dependency and authorization policy used by comparison.
```

## 4.2 Complete updated FastAPI application
The user supplied comparison.py and main.py. The actual dependency is app.auth.dependencies.get_current_user, and routers are mounted directly on the application without a parent API prefix. Preserve the Week 6 comparison router and all existing settings/middleware. Only the authentication import and risk registration are new.

**File:** `backend/app/main.py`

```python
"""Enterprise AI Knowledge Assistant — Main FastAPI Application."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.exceptions import global_exception_handler
from app.middleware.request_logger import RequestLoggerMiddleware
from app.auth.dependencies import get_current_user
from app.db.database import Base, engine
from app.db import models

from app.api.endpoints.health import router as health_router
from app.api.endpoints.auth import router as auth_router
from app.api.endpoints.upload import router as upload_router
from app.api.endpoints.documents import router as documents_router
from app.api.endpoints.ocr import router as ocr_router
from app.api.endpoints.embeddings import router as embeddings_router
from app.api.endpoints.chat import router as chat_router
from app.api.endpoints.search import router as search_router
from app.api.endpoints.extraction import router as extraction_router
from app.api.endpoints.comparison import router as comparison_router
from app.api.endpoints.risk import build_risk_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.APP_NAME,
              description="Production Ready RAG Platform",
              version=settings.VERSION)
app.add_middleware(RequestLoggerMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_credentials=True, allow_methods=["*"],
                   allow_headers=["*"])
app.add_exception_handler(Exception, global_exception_handler)

@app.get("/")
def home():
    return {"message": "Enterprise AI Knowledge Assistant API",
            "status": "Running Successfully"}

@app.get("/settings")
def get_settings():
    return {"app_name": settings.APP_NAME, "version": settings.VERSION,
            "debug": settings.DEBUG, "host": settings.HOST,
            "port": settings.PORT, "log_level": settings.LOG_LEVEL}

@app.get("/error")
def test_error():
    raise Exception("Testing error handler")

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(upload_router)
app.include_router(documents_router)
app.include_router(ocr_router)
app.include_router(embeddings_router)
app.include_router(chat_router)
app.include_router(search_router)
app.include_router(extraction_router)
app.include_router(comparison_router)
app.include_router(build_risk_router(auth_dependency=get_current_user))
```

## 4.2.1 Verify registration

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
@'
from app.main import app
routes=app.openapi()["paths"]
for path, methods in routes.items():
    if path.startswith(("/comparison","/risk")):
        for method in methods: print(method.upper(),path)
assert "/comparison/documents" in routes
assert "/comparison" in routes
assert "post" in routes["/risk/assess"]
print("STEP 4.2: PASSED")
'@ | python
```

## 4.3 Start backend (if not running)

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

## 4.4 Swagger demonstration

Open http://127.0.0.1:8000/docs. Authenticate using the existing Bearer token (no extra quotes). Use POST /risk/assess. Copy demo JSON from a separate terminal:

```powershell

Get-Content "C:\Projects\Enterprise-AI-Knowledge-Assistant\evaluation\datasets\week7\demo_assessment.json" -Raw | Set-Clipboard
```

Paste into request body. Expected 200, 2 documents, 2 high findings and review_required. Verify actual auth enforcement (missing/invalid token 401 or 403 according to existing dependency; invalid payload 422). Do not expose credentials in screenshots. The endpoint evaluates provided JSON; it does not independently authenticate quoted evidence or load live catalog documents.

## 4.5 Complete risk frontend component

**File:** `frontend/components/risk.py`

Complete code:

```python
"""Risk assessment view. The host supplies its existing API base and auth headers."""
import csv
import hashlib
import io
import json

import requests
import streamlit as st

def assess_risk(api_base_url, auth_headers, payload):
    # api_base_url must be the existing trusted API root, including prefix if used.
    response=requests.post(
        f"{api_base_url.rstrip('/')}/risk/assess",json=payload,
        headers=auth_headers,timeout=60)
    response.raise_for_status()
    return response.json()

def safe_csv_cell(value):
    text=str(value)
    return "'"+text if text.lstrip().startswith(("=","+","-","@","\t","\r")) else text

def findings_csv(rows):
    result=io.StringIO()
    writer=csv.DictWriter(result,fieldnames=["finding_id","rule_id","category","severity",
                  "confidence","document_ids","fields","explanation","recommended_action","evidence_status"])
    writer.writeheader()
    for row in rows:
        writer.writerow({k:safe_csv_cell("; ".join(row[k]) if isinstance(row.get(k),list) else row.get(k,""))
                         for k in writer.fieldnames})
    return result.getvalue()

def render_risk_view(api_base_url,auth_headers):
    st.header("Risk & Anomaly Detection")
    st.caption("Assess an exported, normalized Week 5/6 document bundle; findings require review.")
    source=st.file_uploader("Assessment bundle (JSON)",type=["json"],key="week7_risk_bundle")
    if source is None:
        st.session_state.pop("week7_risk_result",None)
        return
    raw=source.getvalue()
    digest=hashlib.sha256(raw + json.dumps(dict(auth_headers),sort_keys=True).encode() + api_base_url.encode()).hexdigest()
    if st.session_state.get("week7_risk_digest")!=digest:
        st.session_state.pop("week7_risk_result",None)
        st.session_state["week7_risk_digest"]=digest
    try:
        payload=json.loads(raw)
        if not isinstance(payload,dict):
            raise ValueError("Expected a JSON object")
    except (ValueError,UnicodeError):
        st.error("Invalid assessment JSON.")
        return
    st.write("Assessment date:",payload.get("as_of_date","Not supplied"))
    if st.button("Run risk assessment",type="primary",key="week7_run"):
        st.session_state.pop("week7_risk_result",None)
        try:
            with st.spinner("Evaluating risk rules..."):
                st.session_state["week7_risk_result"]=assess_risk(api_base_url,auth_headers,payload)
        except requests.HTTPError as exc:
            st.error(f"Risk API returned HTTP {exc.response.status_code}. Check authorization or bundle validation.")
        except (requests.RequestException,ValueError):
            st.error("Unable to reach the risk service or decode its response.")
    result=st.session_state.get("week7_risk_result")
    if result is None: return
    cols=st.columns(4)
    for col,severity in zip(cols,("critical","high","medium","low")):
        col.metric(severity.title(),result["severity_counts"].get(severity,0))
    st.caption(f'As of {result["as_of_date"]} • {result["document_count"]} documents • {result["rule_config_version"]}')
    rows=result["findings"]
    if not rows:
        st.info("No findings under the supplied data and configured rules. This is not clearance.")
    else:
        st.warning("One or more findings require human review.")
    severities=st.multiselect("Severity",["critical","high","medium","low"],
                             default=["critical","high","medium","low"],key="week7_severity")
    categories=sorted({r["category"] for r in rows})
    selected_categories=st.multiselect("Category",categories,default=categories,key="week7_categories_"+digest[:12])
    selected=[r for r in rows if r["severity"] in severities and r["category"] in selected_categories]
    st.write(f"{len(selected)} of {len(rows)} findings")
    for r in selected:
        with st.expander(f'{r["severity"].upper()} | {r["rule_id"]} | {", ".join(r["fields"])}'):
            st.write("Documents:",", ".join(r["document_ids"]))
            st.write(r["explanation"])
            st.write("Severity rationale:",r["severity_reason"])
            st.write("Confidence:",r["confidence"])
            st.write("Recommended action:",r["recommended_action"])
            st.json(r["values"])
            st.write("Evidence status:",r["evidence_status"])
            for e in r["evidence"]:
                st.text(f'{e["document_id"]} | {e["field"]} | page: {e.get("page")} | chunk: {e.get("chunk_id")}')
                st.text(e["quotation"])
            if not r["evidence"]:
                st.caption("No source quotation was supplied. Inspect the original document.")
            st.caption("Expected evidence: "+", ".join(r["expected_evidence"]))
    with st.expander("Assessment limitations"):
        for limitation in result["limitations"]: st.write("• "+limitation)
    st.download_button("Download full JSON",json.dumps(result,indent=2),
                       file_name="risk_assessment.json",mime="application/json")
    st.download_button("Download filtered CSV",findings_csv(selected),
                       file_name="risk_findings.csv",mime="text/csv")
```

## 4.6 Integrate into existing frontend

Add the following import to frontend/app.py:

```python
from components.risk import render_risk_view
```

Use the same existing comparison API helpers already used by Document Comparison; avoid duplicate imports:

```python
from api_client import get_comparison_api_base_url, get_comparison_auth_headers
```

Add "Risk & Anomaly Detection" immediately after "Document Comparison" to the navigation list in the existing sidebar (or app). Add the following branch to the existing authenticated page routing, using its actual page variable and existing auth helper arguments:

```python
elif page == "Risk & Anomaly Detection":
    render_risk_view(
        get_comparison_api_base_url(),
        get_comparison_auth_headers(),
    )
```

Do not replace the complete frontend app or API client; their current full contents were not supplied. Clear week7_risk_result and related sensitive session state on logout in the existing logout procedure.

## 4.7 Start frontend (if not running)

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant
.\venv\Scripts\Activate.ps1
Set-Location .\frontend
streamlit run app.py
```

## 4.8 Demo and actual frontend assessment

| File | Path relative to project root | Upload? |
|---|---|---|
| demo_assessment.json | evaluation/datasets/week7/demo_assessment.json | Yes — demo upload reported successful |
| actual_assessment.json | evaluation/results/week7/actual_assessment.json | Yes — next actual-data validation |
| day3_actual_risk_results.json | evaluation/results/week7/day3_actual_risk_results.json | No — output, not request |
| actual_assessment_manifest.json | evaluation/datasets/week7/actual_assessment_manifest.json | No — builder configuration |

Choose Risk & Anomaly Detection. Upload demo_assessment.json and click Run risk assessment. Expected 2 high findings.

Remove the demo and upload:
`C:\Projects\Enterprise-AI-Knowledge-Assistant\evaluation\results\week7\actual_assessment.json`
Click Run risk assessment.

Expected actual dashboard: 9 documents, 23 findings (0 critical, 3 high, 20 medium, 0 low). Verify severity High returns 3 findings and Financial returns 2. Expand evidence, recommendations and confidence. Export full JSON and filtered CSV. Capture actual screenshots.

At the time of this guide, successful demo upload is reported; the actual-data dashboard and exports have not yet been confirmed. No new assessment generation is needed.

# Day 5 — Evaluation, tests, regression and final demonstration
**Objective:** Validate rules, severity, evidence, API behavior and regression without repeating completed setup.

## 5.1 Review controlled dataset

| Scenario | Expected |
|---|---|
| W7R001 PO/invoice mismatches | 2 high |
| W7R002 matching invoice and PO | 0 |
| W7R003 missing vendor | 1 medium |
| W7R004 duplicate candidate | 1 high |
| W7R005 upcoming and passed deadlines | 1 medium, 1 high |
| W7R006 unknown applicability | 1 medium |
| W7R007 applicable limit exceeded by 30% | 1 critical |
| W7R008 contradiction and uncertainty | 2 medium |
| W7R009 unusual amount and contract version change | 2 medium |
| W7R010 missing currency | 1 medium |
| Total | 13 expected findings |

Expectations are author-defined synthetic fixtures pending independent user review. Do not adjust expected values simply to achieve passes.

## 5.2 Complete engine tests

**File:** `backend/tests/risk_detection/test_risk_engine.py`

Complete code:

```python
import copy,json,unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from pydantic import ValidationError
from app.services.risk_detection import RiskEngine, AssessmentRequest, RiskConfig
from app.services.risk_detection.adapters import snapshot_from_extraction, comparison_from_week6, mapped_evidence

ROOT=Path(__file__).resolve().parents[3]
CASES=json.loads((ROOT/"evaluation"/"datasets"/"week7"/"risk_scenarios.json").read_text())
def fixture(n):return copy.deepcopy(CASES[n-1]["assessment"])
def run(payload): return RiskEngine().assess(AssessmentRequest.model_validate(payload))
def keys(result):return {(f.rule_id,tuple(f.document_ids),tuple(f.fields),f.severity) for f in result.findings}

class TestRiskEngine(unittest.TestCase):
    def test_all_reviewable_synthetic_scenarios(self):
        for case in CASES:
            with self.subTest(case=case["scenario_id"]):
                got=keys(run(case["assessment"]))
                exp={(f["rule_id"],tuple(sorted(f["document_ids"])),tuple(sorted(f["fields"])),f["severity"])
                    for f in case["expected_findings"]}
                self.assertEqual(got,exp)
    def test_deltas(self):
        findings=run(fixture(1)).findings
        delta={f.fields[0]:f.values for f in findings}
        self.assertEqual(delta["total_amount"]["signed_delta"],"20000")
        self.assertEqual(Decimal(delta["unit_price"]["absolute_pct"]),Decimal("20"))
        self.assertTrue(all(f.review_required for f in findings))
    def test_zero_reference(self):
        p=fixture(1); p["documents"][1]["fields"]["unit_price"]="0"
        f=next(f for f in run(p).findings if f.fields==["unit_price"])
        self.assertIsNone(f.values["absolute_pct"])
    def test_exact_threshold(self):
        p=fixture(2); p["documents"][0]["fields"]["unit_price"]="1100"
        f=next(f for f in run(p).findings if f.fields==["unit_price"])
        self.assertEqual(f.severity,"high")
    def test_invalid_numbers(self):
        p=fixture(2); p["documents"][0]["fields"]["unit_price"]="NaN"
        self.assertIn("R010",[f.rule_id for f in run(p).findings])
    def test_non_finite_amount(self):
        p=fixture(2); p["documents"][0]["fields"]["total_amount"]="Infinity"
        self.assertIn("R002",[f.rule_id for f in run(p).findings])
    def test_invalid_deadline(self):
        p=fixture(5);p["documents"][0]["fields"]["renewal_date"]="2026-02-31"
        self.assertIn("R005",[f.rule_id for f in run(p).findings])
    def test_version_not_duplicate(self):
        p=fixture(4); p["documents"][1]["logical_document_id"]=p["documents"][0]["logical_document_id"]
        self.assertNotIn("R007",[f.rule_id for f in run(p).findings])
    def test_unconfirmed_limit_not_violation(self):
        p=fixture(7);p["links"][0]["applicability"]="unknown";p["links"][0]["basis"]=None
        self.assertEqual([f.rule_id for f in run(p).findings],["R008"])
    def test_not_applicable_limit(self):
        p=fixture(7);p["links"][0]["applicability"]="not_applicable"
        self.assertEqual(run(p).findings,[])
    def test_invalid_limit(self):
        p=fixture(7);p["documents"][1]["fields"]["maximum_unit_price"]="0"
        self.assertEqual(run(p).findings[0].rule_id,"R012")
    def test_missing_currency(self):
        self.assertEqual([f.rule_id for f in run(fixture(10)).findings],["R009"])
    def test_uncertain_not_absence(self):
        p=fixture(3);p["documents"][0]["field_status"]["vendor_name"]="uncertain"
        f=run(p).findings[0]
        self.assertEqual(f.values["field_state"],"uncertain")
        self.assertEqual(f.confidence,"low")
    def test_evidence_unavailable(self):
        p=fixture(1)
        for doc in p["documents"]:doc["evidence"]=[]
        self.assertTrue(all(f.evidence_status=="unavailable" and f.confidence=="low" for f in run(p).findings))
    def test_partial_evidence(self):
        p=fixture(1);p["documents"][0]["evidence"]=[]
        self.assertTrue(all(f.evidence_status=="partial_or_unverified" for f in run(p).findings))
    def test_duplicate_change_not_duplicate_risk(self):
        p=fixture(1);p["comparisons"]=[{"baseline_id":"PO-1001","target_id":"INV-1001",
                                      "field":"unit_price","change_type":"contradiction"}]
        self.assertEqual(len(run(p).findings),2)
    def test_stable_ids(self):
        p=fixture(1);a=run(p)
        p["documents"].reverse()
        b=run(p)
        self.assertEqual([f.finding_id for f in a.findings],[f.finding_id for f in b.findings])
    def test_invalid_link_type(self):
        p=fixture(1);p["links"][0]["relationship"]="price_limit"
        with self.assertRaises(ValidationError):run(p)
    def test_unknown_link_id(self):
        p=fixture(1);p["links"][0]["reference_id"]="NOT_FOUND"
        with self.assertRaises(ValidationError):run(p)
    def test_duplicate_document_id(self):
        p=fixture(1);p["documents"] += [p["documents"][0]]
        with self.assertRaises(ValidationError):run(p)
    def test_config_validation(self):
        with self.assertRaises(ValueError):RiskConfig(high_delta_pct=Decimal("1"))
    def test_adapter(self):
        d=snapshot_from_extraction({"document_type":"invoice","fields":{"price":"100"},
             "field_status":{"price":"extracted"}},document_id="INV",aliases={"unit_price":"price"})
        self.assertEqual(d.fields["unit_price"],"100")
        self.assertEqual(d.field_status["unit_price"],"extracted")
    def test_adapter_unknown_status(self):
        d=snapshot_from_extraction({"document_type":"invoice","fields":{"price":"100"},
             "field_status":{}},document_id="INV",aliases={"unit_price":"price"})
        self.assertEqual(d.field_status["unit_price"],"uncertain")
    def test_comparison_adapter(self):
        c=comparison_from_week6({"field_name":"total_amount","category":"contradiction"},
           baseline_id="A",target_id="B",field_paths={"field":["field_name"],"change_type":["category"]})
        self.assertEqual(c.field,"total_amount")
    def test_evidence_adapter(self):
        e=mapped_evidence({"passage":{"text":"price: 100"}},document_id="A",field="unit_price",
                          field_paths={"quotation":["passage","text"]})
        self.assertIsNone(e.upstream_verified);self.assertIsNone(e.chunk_id)
    def test_offset_validation(self):
        with self.assertRaises(ValidationError):
            mapped_evidence({"quote":"abc","start":1,"end":4},document_id="A",field="price",
            field_paths={"quotation":["quote"],"start_index":["start"],"end_index":["end"]})

if __name__=="__main__":unittest.main()
```

## 5.3 Complete API tests (test-only authentication; never deploy fake_auth)

**File:** `backend/tests/risk_detection/test_risk_api.py`

Complete code:

```python
import json,unittest
from pathlib import Path
from fastapi import FastAPI,Header,HTTPException
from fastapi.testclient import TestClient
from app.api.endpoints.risk import build_risk_router

ROOT=Path(__file__).resolve().parents[3]
def fake_auth(authorization: str|None=Header(default=None)):
    # Test-only auth; never use in deployed app.
    if authorization!="Bearer test-token":raise HTTPException(401,"Unauthorized")
class TestRiskApi(unittest.TestCase):
    def setUp(self):
        app=FastAPI();app.include_router(build_risk_router(fake_auth))
        self.client=TestClient(app)
        self.payload=json.loads((ROOT/"evaluation/datasets/week7/demo_assessment.json").read_text())
        self.headers={"Authorization":"Bearer test-token"}
    def test_success(self):
        response=self.client.post("/risk/assess",headers=self.headers,json=self.payload)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["severity_counts"]["high"],2)
    def test_unauthorized(self):
        self.assertEqual(self.client.post("/risk/assess",json=self.payload).status_code,401)
    def test_invalid_token(self):
        self.assertEqual(self.client.post("/risk/assess",json=self.payload,
            headers={"Authorization":"Bearer invalid"}).status_code,401)
    def test_invalid_input(self):
        self.payload["as_of_date"]="invalid"
        self.assertEqual(self.client.post("/risk/assess",headers=self.headers,json=self.payload).status_code,422)
    def test_missing_document(self):
        self.payload["documents"]=[]
        self.assertEqual(self.client.post("/risk/assess",headers=self.headers,json=self.payload).status_code,422)
    def test_empty_findings(self):
        self.payload["documents"][0]["fields"].update({"unit_price":"1000","total_amount":"100000"})
        response=self.client.post("/risk/assess",headers=self.headers,json=self.payload)
        self.assertEqual(response.json()["assessment_status"],"no_findings")
if __name__=="__main__":unittest.main()
```

## 5.4 Run tests and save logs

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
python -m pytest .\tests\risk_detection -v 2>&1 |
    Tee-Object -FilePath ..\evaluation\results\week7\week7_test_results.txt
if ($LASTEXITCODE -ne 0) { throw "Week 7 tests failed" }
```

Alternative: python -m unittest discover -s tests/risk_detection -p "test_*.py" -v. Starter isolated validation previously passed 32 tests (26 engine and 6 API); actual Windows-project execution remains to be confirmed.

## 5.5 Complete evaluation pipeline

**File:** `backend/scripts/run_week7_evaluation.py`

Complete code:

```python
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.services.risk_detection import AssessmentRequest,RiskEngine

ROOT=Path(__file__).resolve().parents[2]
def key(f):
    return (f["rule_id"],tuple(sorted(f["document_ids"])),tuple(sorted(f["fields"])))
def rate(n,d): return round(n/d,4) if d else None

def run(dataset):
    seen=set(); records=[]; total_tp=total_fp=total_fn=total_agreement=total_findings=0
    any_evidence=fully_evidenced=expected_evidence_findings=0
    for case in dataset:
        sid=case["scenario_id"]
        if sid in seen: raise ValueError(f"Duplicate scenario {sid}")
        seen.add(sid)
        result=RiskEngine().assess(AssessmentRequest.model_validate(case["assessment"]))
        actual=[f.model_dump(mode="json") for f in result.findings]
        exp={key(f):f for f in case["expected_findings"]}
        got={key(f):f for f in actual}
        if len(exp)!=len(case["expected_findings"]) or len(got)!=len(actual):
            raise ValueError(f"Duplicate expected or computed finding in {sid}")
        matched=exp.keys()&got.keys()
        fp=got.keys()-exp.keys();fn=exp.keys()-got.keys()
        agreed=sum(exp[k]["severity"]==got[k]["severity"] for k in matched)
        total_tp+=len(matched);total_fp+=len(fp);total_fn+=len(fn);total_agreement+=agreed
        total_findings+=len(actual)
        any_evidence+=sum(bool(f["evidence"]) for f in actual)
        eligible=[f for f in actual if f["expected_evidence"]]
        expected_evidence_findings+=len(eligible)
        fully_evidenced+=sum(f["evidence_status"]=="upstream_verified_quotes" for f in eligible)
        records.append({"scenario_id":sid,"review_status":case["review_status"],
            "pass":not fp and not fn and agreed==len(matched),
            "expected":len(exp),"actual":len(got),"matched":len(matched),
            "unexpected":[str(k) for k in sorted(fp)],"missing":[str(k) for k in sorted(fn)],
            "severity_mismatches":[str(k) for k in sorted(matched)
                                   if exp[k]["severity"]!=got[k]["severity"]],
            "result":result.model_dump(mode="json")})
    passed=sum(r["pass"] for r in records)
    report={"scenarios":len(records),"passed":passed,"failed":len(records)-passed,
            "scenario_exact_pass_rate":rate(passed,len(records)),
            "true_positives":total_tp,"false_positives":total_fp,"false_negatives":total_fn,
            "rule_precision":rate(total_tp,total_tp+total_fp),
            "rule_recall":rate(total_tp,total_tp+total_fn),
            "severity_agreement_on_matched":rate(total_agreement,total_tp),
            "findings_with_any_quote":any_evidence,"total_findings":total_findings,
            "quote_presence_coverage":rate(any_evidence,total_findings),
            "findings_with_expected_evidence":expected_evidence_findings,
            "findings_with_all_expected_upstream_verified_quotes":fully_evidenced,
            "upstream_verified_quote_coverage":rate(fully_evidenced,expected_evidence_findings),
            "dataset_note":"Synthetic fixtures, author-defined expectations pending independent review. Not production validation.",
            "results":records}
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--dataset",type=Path,default=ROOT/"evaluation"/"datasets"/"week7"/"risk_scenarios.json")
    p.add_argument("--output",type=Path,default=ROOT/"evaluation"/"results"/"week7"/"evaluation_report.json")
    a=p.parse_args()
    data=json.loads(a.dataset.read_text(encoding="utf-8-sig"))
    report=run(data)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2))
    return 1 if report["failed"] else 0
if __name__=="__main__": raise SystemExit(main())
```

## 5.6 Run evaluation

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
python .\scripts\run_week7_evaluation.py
if ($LASTEXITCODE -ne 0) { throw "Week 7 evaluation failed" }
```

Output: evaluation/results/week7/evaluation_report.json.

## 5.7 Metrics
Rule precision = TP/(TP+FP); recall = TP/(TP+FN); severity agreement = correctly classified severity/matched findings; quotation presence coverage = findings with a quotation/all findings. All-expected upstream-verified quote coverage uses only eligible findings. These metrics do not independently prove quotation accuracy or legal compliance.

## 5.8 Expected controlled-fixture results (previous isolated run)

```json
{
  "scenarios": 10,
  "passed": 10,
  "failed": 0,
  "scenario_exact_pass_rate": 1.0,
  "true_positives": 13,
  "false_positives": 0,
  "false_negatives": 0,
  "rule_precision": 1.0,
  "rule_recall": 1.0,
  "severity_agreement_on_matched": 1.0,
  "findings_with_any_quote": 7,
  "total_findings": 13,
  "quote_presence_coverage": 0.5385,
  "findings_with_expected_evidence": 12,
  "findings_with_all_expected_upstream_verified_quotes": 5,
  "upstream_verified_quote_coverage": 0.4167
}
```

Actual Day 3 results (23 findings) and synthetic evaluation (13 expected findings) are different datasets. Do not conflate them or claim production accuracy.

## 5.9 Focused regression

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant\backend
python -m pytest .\tests\structured_extraction .\tests\document_comparison .\tests\risk_detection -v 2>&1 |
    Tee-Object -FilePath ..\evaluation\results\week7\regression_results.txt
if ($LASTEXITCODE -ne 0) { throw "Regression tests failed" }
```

Use the actual existing test directory names if different. Also run existing frontend comparison tests if available and verify login, existing comparison and risk workflows. Do not change unrelated modules merely to make tests pass.

## 5.10 Real document demonstration and acceptance
- Actual invoice/PO: verify 20% price and amount discrepancies; check currency/quantity.
- Contract version comparison: verify renewal, payment terms, price limit and audit clause.
- Policy/contract limit: classify uncertain applicability as review; confirm scope/effective version/currency and exceptions before a confirmed breach.
- Potential duplicate and deadline: controlled fixtures; distinguish candidate from duplicate payment and passed date from confirmed nonpayment.
- Independently review source quotations and field meanings; document limitations and any false positives. Add independently annotated actual-source scenarios where possible.

## 5.11 Capture evidence

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant
New-Item -ItemType Directory -Path .\evaluation\results\week7\screenshots -Force | Out-Null
```

Capture actual Swagger route/response, demo and actual dashboard, high-risk filters, evidence, compliance review, exports, unit test log, evaluation and regression. Do not fabricate screenshots or expose tokens.

## 5.12 Commit and push after local acceptance

```powershell

Set-Location C:\Projects\Enterprise-AI-Knowledge-Assistant
git branch --show-current
git status --short
git diff --check
git add backend/app/services/risk_detection
git add backend/app/api/endpoints/risk.py
git add backend/app/main.py
git add backend/scripts/create_week7_fixtures.py
git add backend/scripts/build_week7_request.py
git add backend/scripts/run_week7_evaluation.py
git add backend/tests/risk_detection
git add frontend/components/risk.py
git add frontend/app.py
# If modified:
# git add frontend/components/sidebar.py
# If saved as a reusable script:
# git add backend/scripts/generate_week7_actual_assessment.py
git add evaluation/datasets/week7/risk_scenarios.json
git add evaluation/datasets/week7/demo_assessment.json
# Explicitly stage only reviewed, non-sensitive manifests, sample outputs and screenshots.
git diff --cached --stat
git commit -m "Implement Week 7 evidence-linked risk and anomaly detection"
git push origin project-2-decision-intelligence
```

# Final deliverables and completion checklist

| Item | Location / status |
|---|---|
| Risk contract | backend/app/services/risk_detection/schemas.py |
| Severity configuration | backend/app/services/risk_detection/config.py |
| Normalization | backend/app/services/risk_detection/normalization.py |
| Rule engine | backend/app/services/risk_detection/engine.py |
| Adapter | backend/app/services/risk_detection/adapters.py |
| Fixture/evaluation/request scripts | backend/scripts/ |
| Actual manifest | evaluation/datasets/week7/actual_assessment_manifest.json (generated, observed) |
| Actual bundle | evaluation/results/week7/actual_assessment.json (generated, observed) |
| Actual risk results | evaluation/results/week7/day3_actual_risk_results.json (generated, observed) |
| Authenticated endpoint | POST /risk/assess |
| Streamlit view | frontend/components/risk.py |
| Tests | backend/tests/risk_detection/ |
| Evaluation and regression logs | evaluation/results/week7/ (local execution pending confirmation) |

- [x] Day 1 — risk schemas/configuration/normalization.
- [x] Day 2 — engine and controlled demonstration.
- [x] Day 3 — actual integration and risk run (23 findings, 3 high / 20 medium).
- [ ] Day 4 — actual frontend validation, filters, exports and screenshots; demo upload already reported successful.
- [ ] Day 5 — local tests, independently reviewed evaluation, regression, actual demonstration and Git closure.

## Limitations and future improvements

- Rules and thresholds are demo business logic; not statistical outlier detection or final clearance.
- Actual JSON bundle carries source snapshots and upstream verification labels. The API does not authenticate document ownership, source integrity or legal/compliance applicability; secure live catalog integration needs document-level authorization.
- Evidence duplication, label normalization and active-version selection need refinement. Quote presence does not establish semantic accuracy.
- Compliance and contract applicability intentionally remain unknown; add approved scope, effective date and verified monetary fields before applying a limit rule.
- Day 5 observed local results and final Git closure must be recorded when actually supplied. The synthetic test numbers above are earlier isolated execution results.
- Full new modules are included; frontend host modifications are integration patches because its complete existing code was not available. The optional consolidated actual-manifest reproduction script uses the confirmed mappings but has not been executed against the user's Windows files; the previous equivalent command already passed locally.

