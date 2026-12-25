"""Deterministic enterprise risk and anomaly engine."""

from collections import defaultdict
from decimal import Decimal
from hashlib import sha256

import json

from .config import (
    RiskConfig,
    REQUIRED,
    DEADLINE_FIELDS,
)

from .normalization import (
    known,
    value_of,
    number,
    currency,
    identity,
    parsed_date,
)

from .schemas import (
    AssessmentRequest,
    AssessmentResult,
    RiskFinding,
)


class RiskEngine:

    def __init__(
        self,
        config: RiskConfig | None = None,
    ):

        self.config = config or RiskConfig()

    def assess(
        self,
        request: AssessmentRequest,
    ) -> AssessmentResult:

        docs = {
            d.document_id: d
            for d in request.documents
        }

        findings = {}

        cfg = self.config

        # ---------------------------------------
        # Central risk finding construction
        # ---------------------------------------

        def emit(
            rule,
            category,
            severity,
            ids,
            fields,
            explanation,
            reason,
            action,
            values=None,
            expected=None,
            extra=(),
            confidence=None,
        ):

            ids = sorted(set(ids))

            fields = sorted(set(fields))

            expected = list(
                expected
                if expected is not None
                else [
                    (document_id, field)
                    for document_id in ids
                    for field in fields
                ]
            )

            all_evidence = [
                evidence
                for document_id in ids
                for evidence in docs[document_id].evidence
            ] + list(extra)

            selected = {}

            for evidence in all_evidence:

                if (
                    evidence.document_id,
                    evidence.field,
                ) in expected:

                    selected[
                        evidence.model_dump_json()
                    ] = evidence

            evidence = list(selected.values())

            verified = {
                (item.document_id, item.field)
                for item in evidence
                if item.upstream_verified is True
            }

            fully_verified = (
                bool(expected)
                and set(expected) <= verified
            )

            if fully_verified:
                evidence_status = (
                    "upstream_verified_quotes"
                )

            elif evidence:
                evidence_status = (
                    "partial_or_unverified"
                )

            else:
                evidence_status = "unavailable"

            confidence = confidence or (
                "high"
                if fully_verified
                else "medium"
                if evidence
                else "low"
            )

            if not evidence:
                confidence = "low"

            if (
                not fully_verified
                and confidence == "high"
            ):
                confidence = (
                    "medium"
                    if evidence
                    else "low"
                )

            key = json.dumps(
                [rule, ids, fields],
                separators=(",", ":"),
            )

            finding = RiskFinding(

                finding_id=sha256(
                    key.encode()
                ).hexdigest()[:20],

                rule_id=rule,
                category=category,
                severity=severity,
                confidence=confidence,

                document_ids=ids,
                fields=fields,

                explanation=explanation,
                severity_reason=reason,
                recommended_action=action,

                values=values or {},

                evidence=evidence,

                evidence_status=evidence_status,

                expected_evidence=[
                    f"{document_id}:{field}"
                    for document_id, field in expected
                ],
            )

            if key not in findings:
                findings[key] = finding

            return key

        # ---------------------------------------
        # Single-document risk detection
        # ---------------------------------------

        duplicate_groups = defaultdict(list)

        for doc in request.documents:

            document_id = doc.document_id

            # R001 / R002:
            # Missing and invalid required fields

            for field in REQUIRED[doc.document_type]:

                if not known(doc, field):

                    state = doc.field_status.get(
                        field,
                        "unknown",
                    )

                    emit(
                        "R001",
                        "missing_information",
                        "medium",
                        [document_id],
                        [field],

                        f"Required field {field} "
                        "is not reliably extracted.",

                        "Required data is unavailable; "
                        "source omission is not established.",

                        "Inspect the source, correct extraction "
                        "or obtain the missing information.",

                        {"field_state": state},

                        confidence="low",
                    )

                elif (
                    field in (
                        "invoice_date",
                        "po_date",
                        "effective_date",
                    )
                    and parsed_date(doc, field) is None
                ) or (
                    field in (
                        "total_amount",
                        "maximum_unit_price",
                    )
                    and number(doc, field) is None
                ):

                    emit(
                        "R002",
                        "data_quality",
                        "medium",
                        [document_id],
                        [field],

                        f"Required field {field} "
                        "cannot be normalized.",

                        "Invalid date or numeric representation "
                        "prevents reliable assessment.",

                        "Verify the source and rerun "
                        "structured extraction.",

                        confidence="low",
                    )

            # R003 / R004:
            # Unusual transaction amounts

            total = number(doc, "total_amount")

            if (
                doc.document_type in (
                    "invoice",
                    "purchase_order",
                )
                and total is not None
            ):

                if total < 0:

                    emit(
                        "R003",
                        "financial",
                        "medium",
                        [document_id],
                        ["total_amount"],

                        "Negative transaction total "
                        "requires reconciliation.",

                        "Negative amount may be a credit "
                        "note or extraction anomaly.",

                        "Verify transaction type and amount "
                        "before further processing.",

                        {"total": str(total)},
                    )

                elif (
                    currency(doc) == "INR"
                    and total >= cfg.unusual_inr_total
                ):

                    emit(
                        "R004",
                        "financial",
                        "medium",
                        [document_id],
                        ["total_amount", "currency"],

                        "Transaction total meets the "
                        "configured INR amount threshold.",

                        "Deterministic amount threshold, "
                        "not statistical outlier detection.",

                        "Check supporting approval and "
                        "expected transaction amount.",

                        {
                            "total": str(total),

                            "threshold": str(
                                cfg.unusual_inr_total
                            ),

                            "currency": "INR",
                        },
                    )

            # Collect invoice duplicate candidates

            if doc.document_type == "invoice":

                invoice_number = identity(
                    value_of(doc, "invoice_number")
                )

                vendor = identity(
                    value_of(doc, "vendor_name")
                )

                if invoice_number and vendor:

                    duplicate_groups[
                        (invoice_number, vendor)
                    ].append(doc)

            # R005 / R006:
            # Invalid and approaching deadlines

            for field in DEADLINE_FIELDS:

                if (
                    field not in doc.fields
                    or doc.fields[field] is None
                ):
                    continue

                deadline = parsed_date(doc, field)

                if deadline is None:

                    emit(
                        "R005",
                        "data_quality",
                        "medium",
                        [document_id],
                        [field],

                        f"Deadline {field} "
                        "is invalid or uncertain.",

                        "No valid extracted ISO date "
                        "is available.",

                        "Confirm the deadline "
                        "from the document.",

                        confidence="low",
                    )

                    continue

                days = (
                    deadline - request.as_of_date
                ).days

                if days <= cfg.deadline_warning_days:

                    severity = (
                        "high"
                        if days <= cfg.deadline_high_days
                        else "medium"
                    )

                    label = (
                        "has passed"
                        if days < 0
                        else "is due today"
                        if days == 0
                        else "is upcoming"
                    )

                    emit(
                        "R006",
                        "deadline",
                        severity,
                        [document_id],
                        [field],

                        f"{field} {label} relative "
                        "to the specified assessment date.",

                        (
                            "Within high-priority "
                            "deadline window."
                            if severity == "high"
                            else "Within configured "
                            "warning window."
                        ),

                        "Check status, amendments and "
                        "outstanding obligations; "
                        "assign an owner.",

                        {
                            "deadline": deadline.isoformat(),
                            "days_remaining": days,
                        },
                    )

        # ---------------------------------------
        # R007: Duplicate invoice candidates
        # ---------------------------------------

        for (
            invoice_number,
            vendor,
        ), group in duplicate_groups.items():

            logical_ids = {
                d.logical_document_id
                or d.document_id
                for d in group
            }

            if len(logical_ids) > 1:

                ids = [
                    d.document_id
                    for d in group
                ]

                emit(
                    "R007",
                    "duplicate",
                    "high",
                    ids,
                    ["invoice_number", "vendor_name"],

                    "Potential duplicate invoices "
                    "share normalized invoice number "
                    "and vendor.",

                    "Selected records share an exact "
                    "identity key; missing logical IDs "
                    "may conceal version relationships.",

                    "Reconcile version history, original "
                    "invoices and payment ledger; "
                    "do not assume duplicate payment.",

                    {
                        "normalized_invoice_number":
                            invoice_number,

                        "normalized_vendor": vendor,

                        "logical_record_count":
                            len(logical_ids),
                    },

                    confidence="medium",
                )

        # ---------------------------------------
        # Cross-document risk detection
        # ---------------------------------------

        handled = set()

        for link in request.links:

            a = docs[link.subject_id]

            b = docs[link.reference_id]

            ids = [
                a.document_id,
                b.document_id,
            ]

            if link.applicability == "not_applicable":
                continue

            # R008:
            # Unknown relationship applicability

            if link.applicability == "unknown":

                emit(
                    "R008",

                    (
                        "compliance"
                        if link.relationship == "price_limit"
                        else "data_quality"
                    ),

                    "medium",
                    ids,
                    [link.relationship],

                    f"Applicability of "
                    f"{link.relationship} relationship "
                    "is not established.",

                    "No defensible basis for applying "
                    "a cross-document rule.",

                    "Confirm document linkage, effective "
                    "dates, scope, amendments and approvals.",

                    {
                        "relationship": link.relationship,
                    },

                    expected=[],
                    confidence="low",
                )

                continue

            # R009:
            # Currency validation

            if link.relationship in (
                "invoice_po",
                "price_limit",
            ):

                ca = currency(a)
                cb = currency(b)

                same_currency = (
                    ca is not None
                    and ca == cb
                )

                if not same_currency:

                    emit(
                        "R009",
                        "data_quality",
                        "medium",
                        ids,
                        ["currency"],

                        "Currency is missing, invalid or "
                        "different across linked documents.",

                        "Monetary comparison is not "
                        "interpretable without "
                        "aligned currency.",

                        "Verify both currencies and "
                        "approved conversion basis "
                        "before comparing.",

                        {
                            "subject_currency": ca,
                            "reference_currency": cb,
                        },

                        confidence="low",
                    )

            # -----------------------------------
            # R010 / R011:
            # Invoice versus purchase order
            # -----------------------------------

            if link.relationship == "invoice_po":

                for field in (
                    "unit_price",
                    "total_amount",
                    "quantity",
                ):

                    if (
                        field != "quantity"
                        and not same_currency
                    ):
                        continue

                    invoice_value = number(a, field)

                    po_value = number(b, field)

                    handled.add(
                        (frozenset(ids), field)
                    )

                    if (
                        invoice_value is None
                        or po_value is None
                    ):

                        emit(
                            "R010",
                            "missing_information",
                            "medium",
                            ids,
                            [field],

                            f"Cannot reliably compare "
                            f"{field} across invoice "
                            "and purchase order.",

                            "Comparable numeric extraction "
                            "is unavailable.",

                            "Verify both source documents "
                            "and correct the extraction.",

                            confidence="low",
                        )

                        continue

                    if invoice_value == po_value:
                        continue

                    delta = invoice_value - po_value

                    pct = (
                        abs(delta)
                        / abs(po_value)
                        * 100
                        if po_value != 0
                        else None
                    )

                    severity = (
                        "high"
                        if (
                            pct is None
                            or pct >= cfg.high_delta_pct
                        )
                        else "medium"
                        if pct >= cfg.medium_delta_pct
                        else "low"
                    )

                    emit(
                        "R011",
                        "financial",
                        severity,
                        ids,
                        [field],

                        f"Invoice {field} differs "
                        "from the linked purchase order.",

                        (
                            "Zero reference prevents "
                            "a percentage calculation."

                            if pct is None

                            else f"Absolute discrepancy "
                            f"is {pct:.2f}% of the "
                            "purchase order reference."
                        ),

                        "Reconcile the approved purchase "
                        "order, invoice and any "
                        "authorized changes.",

                        {
                            "invoice": str(invoice_value),

                            "purchase_order": str(po_value),

                            "signed_delta": str(delta),

                            "absolute_pct":
                                str(pct)
                                if pct is not None
                                else None,

                            "currency":
                                ca
                                if field != "quantity"
                                else None,

                            "link_basis": link.basis,
                        },

                        expected=[
                            (a.document_id, field),
                            (b.document_id, field),
                        ] + (
                            [
                                (a.document_id, "currency"),
                                (b.document_id, "currency"),
                            ]
                            if field != "quantity"
                            else []
                        ),
                    )

            # -----------------------------------
            # R012 / R013:
            # Applicable contract or policy price
            # limit evaluation
            # -----------------------------------

            elif link.relationship == "price_limit":

                if not same_currency:
                    continue

                actual = number(a, "unit_price")

                limit = number(
                    b,
                    "maximum_unit_price",
                )

                handled.add(
                    (frozenset(ids), "unit_price")
                )

                required = [
                    (a.document_id, "unit_price"),

                    (b.document_id, "maximum_unit_price"),

                    (a.document_id, "currency"),

                    (b.document_id, "currency"),
                ]

                if (
                    actual is None
                    or limit is None
                    or limit <= 0
                ):

                    emit(
                        "R012",
                        "compliance",
                        "medium",
                        ids,
                        [
                            "unit_price",
                            "maximum_unit_price",
                        ],

                        "Applicable price limit "
                        "cannot be reliably evaluated.",

                        "A required numeric value "
                        "is missing, invalid or "
                        "a nonpositive limit.",

                        "Confirm the approved limit "
                        "and actual unit price "
                        "in original documents.",

                        expected=required,
                        confidence="low",
                    )

                    continue

                if actual > limit:

                    excess = (
                        (actual - limit)
                        / limit
                        * 100
                    )

                    severity = (
                        "critical"
                        if (
                            excess
                            >= cfg.critical_limit_excess_pct
                        )
                        else "high"
                    )

                    emit(
                        "R013",
                        "compliance",
                        severity,
                        ids,
                        [
                            "unit_price",
                            "maximum_unit_price",
                        ],

                        "Transaction unit price exceeds "
                        "the specified applicable limit.",

                        f"Price exceeds the reviewed "
                        f"limit by {excess:.2f}%.",

                        "Escalate to the responsible "
                        "reviewer; check exceptions "
                        "and amendments before approval.",

                        {
                            "actual": str(actual),
                            "limit": str(limit),
                            "excess_pct": str(excess),
                            "currency": ca,
                            "link_basis": link.basis,
                        },

                        expected=required,
                    )

        # ---------------------------------------
        # Week 6 comparison findings
        # ---------------------------------------

        confirmed_pairs = {

            frozenset(
                (link.subject_id, link.reference_id)
            )

            for link in request.links

            if (
                link.applicability == "confirmed"
                and link.relationship == "invoice_po"
            )
        }

        version_pairs = {

            frozenset(
                (link.subject_id, link.reference_id)
            )

            for link in request.links

            if (
                link.applicability == "confirmed"
                and link.relationship == "version"
            )
        }

        for change in request.comparisons:

            ids = [
                change.baseline_id,
                change.target_id,
            ]

            pair = frozenset(ids)

            # R014: Contradictions

            if change.change_type == "contradiction":

                # Avoid duplicating numeric risk findings.

                if (
                    (pair, change.field) in handled
                    or (
                        pair in confirmed_pairs
                        and change.field in (
                            "total_amount",
                            "unit_price",
                            "quantity",
                            "currency",
                        )
                    )
                ):
                    continue

                established = pair in confirmed_pairs

                emit(
                    "R014",
                    "contradiction",
                    "medium",
                    ids,
                    [change.field],

                    (
                        "Week 6 reports a contradiction "
                        "requiring review."

                        if established

                        else "Week 6 reports a contradiction; "
                        "comparison applicability "
                        "needs review."
                    ),

                    "Text differences or extraction "
                    "labels may explain the finding.",

                    "Inspect both quotations, align "
                    "field meanings and confirm "
                    "the relationship.",

                    {
                        "old_value": change.old_value,
                        "new_value": change.new_value,
                    },

                    extra=change.evidence,

                    confidence=(
                        "medium"
                        if established
                        else "low"
                    ),
                )

            # R015: Material version changes

            elif (
                change.change_type in (
                    "added",
                    "removed",
                    "modified",
                )
                and pair in version_pairs
                and change.field in (
                    "maximum_unit_price",
                    "renewal_date",
                    "payment_terms",
                    "audit_clause",
                    "confidentiality_clause",
                    "expiry_date",
                    "termination_clause",
                )
            ):

                emit(
                    "R015",
                    "change",
                    "medium",
                    ids,
                    [change.field],

                    f"Week 6 reports a material "
                    f"{change.change_type} "
                    f"change in {change.field}.",

                    "A material version change warrants "
                    "business review; it is not "
                    "a confirmed contradiction.",

                    "Review contractual impact "
                    "and approval of the revised version.",

                    {
                        "old_value": change.old_value,
                        "new_value": change.new_value,
                    },

                    extra=change.evidence,
                    confidence="medium",
                )

            # R016: Uncertain material comparisons

            elif (
                change.change_type == "uncertain"
                and change.review_required
                and change.field in (
                    "unit_price",
                    "total_amount",
                    "maximum_unit_price",
                    "renewal_date",
                    "payment_terms",
                    "po_reference",
                    "audit_clause",
                )
            ):

                if (pair, change.field) in handled:
                    continue

                emit(
                    "R016",
                    "data_quality",
                    "medium",
                    ids,
                    [change.field],

                    "Week 6 marks a decision-relevant "
                    "comparison as uncertain.",

                    "Extraction uncertainty prevents "
                    "a definitive risk conclusion.",

                    "Verify the corresponding source "
                    "passages and correct "
                    "the comparison input.",

                    extra=change.evidence,
                    confidence="low",
                )

        # ---------------------------------------
        # Final risk summary
        # ---------------------------------------

        order = {
            "critical": 0,
            "high": 1,
            "medium": 2,
            "low": 3,
        }

        result = sorted(
            findings.values(),

            key=lambda finding: (
                order[finding.severity],
                finding.rule_id,
                finding.finding_id,
            ),
        )

        counts = {

            severity: sum(
                finding.severity == severity
                for finding in result
            )

            for severity in order
        }

        return AssessmentResult(

            rule_config_version=cfg.version,

            as_of_date=request.as_of_date,

            assessment_status=(
                "review_required"
                if result
                else "no_findings"
            ),

            document_count=len(docs),

            severity_counts=counts,

            findings=result,

            limitations=[

                "Rules assess the supplied snapshots "
                "and reviewed links; "
                "they do not authenticate them.",

                "Evidence verification labels are "
                "inherited from upstream, "
                "not independently reproduced.",

                "No findings is not a clearance "
                "decision; only covered rules and "
                "supplied fields were assessed.",

                "Demo thresholds are not approved "
                "policy; duplicate candidates are "
                "not confirmed duplicate payments.",

                "Related amount/price findings are "
                "not additive financial exposure.",
            ],
        )