"""Week 7 canonical risk assessment contracts."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


Kind = Literal[
    "invoice",
    "purchase_order",
    "contract",
    "compliance",
]

FieldState = Literal[
    "extracted",
    "missing",
    "invalid",
    "uncertain",
]

Severity = Literal[
    "low",
    "medium",
    "high",
    "critical",
]

Category = Literal[
    "financial",
    "missing_information",
    "contradiction",
    "duplicate",
    "deadline",
    "compliance",
    "change",
    "data_quality",
]

Change = Literal[
    "added",
    "removed",
    "modified",
    "unchanged",
    "contradiction",
    "uncertain",
]


class Model(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class Evidence(Model):

    document_id: str = Field(min_length=1)
    field: str = Field(min_length=1)
    quotation: str = Field(min_length=1)

    source_document: str | None = None
    page: int | None = Field(default=None, ge=1)
    chunk_id: str | None = None

    start_index: int | None = Field(
        default=None,
        ge=0,
    )

    end_index: int | None = Field(
        default=None,
        ge=0,
    )

    offset_type: Literal[
        "chunk",
        "quotation",
    ] | None = None

    upstream_verified: bool | None = None

    @model_validator(mode="after")
    def offsets(self):

        if (
            (self.start_index is None)
            != (self.end_index is None)
        ):
            raise ValueError(
                "Both offsets must be supplied together"
            )

        if self.start_index is not None:

            if (
                self.end_index <= self.start_index
                or self.offset_type is None
            ):
                raise ValueError(
                    "Offsets require a valid range "
                    "and offset_type"
                )

        return self


class DocumentSnapshot(Model):

    document_id: str = Field(min_length=1)

    logical_document_id: str | None = None

    document_type: Kind

    source_document: str | None = None

    fields: dict[str, Any]

    field_status: dict[str, FieldState]

    evidence: list[Evidence] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def own_evidence(self):

        if any(
            e.document_id != self.document_id
            for e in self.evidence
        ):
            raise ValueError(
                "Snapshot evidence must refer "
                "to that snapshot"
            )

        return self


class DocumentLink(Model):

    subject_id: str
    reference_id: str

    relationship: Literal[
        "invoice_po",
        "price_limit",
        "version",
    ]

    applicability: Literal[
        "confirmed",
        "unknown",
        "not_applicable",
    ] = "unknown"

    basis: str | None = None

    @model_validator(mode="after")
    def require_basis(self):

        if self.subject_id == self.reference_id:
            raise ValueError(
                "A link needs two different documents"
            )

        if (
            self.applicability == "confirmed"
            and not self.basis
        ):
            raise ValueError(
                "Confirmed applicability requires "
                "a documented basis"
            )

        return self


class ComparisonChange(Model):

    baseline_id: str
    target_id: str

    field: str
    change_type: Change

    old_value: Any = None
    new_value: Any = None

    review_required: bool = False

    evidence: list[Evidence] = Field(
        default_factory=list
    )


class AssessmentRequest(Model):

    as_of_date: date

    documents: list[DocumentSnapshot] = Field(
        min_length=1,
        max_length=100,
    )

    links: list[DocumentLink] = Field(
        default_factory=list,
        max_length=500,
    )

    comparisons: list[ComparisonChange] = Field(
        default_factory=list,
        max_length=2000,
    )

    @model_validator(mode="after")
    def references(self):

        by_id = {
            d.document_id: d
            for d in self.documents
        }

        if len(by_id) != len(self.documents):
            raise ValueError(
                "Document IDs must be unique"
            )

        links = set()

        for link in self.links:

            if (
                link.subject_id not in by_id
                or link.reference_id not in by_id
            ):
                raise ValueError(
                    "A link refers to an unknown document"
                )

            key = (
                link.subject_id,
                link.reference_id,
                link.relationship,
            )

            if key in links:
                raise ValueError("Duplicate link")

            links.add(key)

            subject_type = (
                by_id[link.subject_id].document_type
            )

            reference_type = (
                by_id[link.reference_id].document_type
            )

            if (
                link.relationship == "invoice_po"
                and (
                    subject_type,
                    reference_type,
                ) != (
                    "invoice",
                    "purchase_order",
                )
            ):
                raise ValueError(
                    "invoice_po requires "
                    "invoice -> purchase_order"
                )

            if (
                link.relationship == "price_limit"
                and (
                    subject_type not in (
                        "invoice",
                        "purchase_order",
                    )
                    or reference_type not in (
                        "contract",
                        "compliance",
                    )
                )
            ):
                raise ValueError(
                    "price_limit requires transaction "
                    "-> contract/compliance"
                )

            if (
                link.relationship == "version"
                and subject_type != reference_type
            ):
                raise ValueError(
                    "Version link requires "
                    "matching document types"
                )

            if (
                link.relationship == "version"
                and link.applicability == "confirmed"
            ):

                a = by_id[
                    link.subject_id
                ].logical_document_id

                b = by_id[
                    link.reference_id
                ].logical_document_id

                if not a or a != b:
                    raise ValueError(
                        "Confirmed version link needs "
                        "equal known logical IDs"
                    )

        seen_changes = set()

        for change in self.comparisons:

            if (
                change.baseline_id == change.target_id
                or change.baseline_id not in by_id
                or change.target_id not in by_id
            ):
                raise ValueError(
                    "Comparison refers to "
                    "invalid document IDs"
                )

            change_key = (
                change.baseline_id,
                change.target_id,
                change.field,
            )

            if change_key in seen_changes:
                raise ValueError(
                    "Duplicate comparison field "
                    "for the same directed document pair"
                )

            seen_changes.add(change_key)

            if any(
                e.document_id not in (
                    change.baseline_id,
                    change.target_id,
                )
                for e in change.evidence
            ):
                raise ValueError(
                    "Comparison evidence must refer "
                    "to comparison documents"
                )

        return self


class RiskFinding(Model):

    finding_id: str
    rule_id: str

    category: Category
    severity: Severity

    confidence: Literal[
        "low",
        "medium",
        "high",
    ]

    review_required: bool = True

    document_ids: list[str]
    fields: list[str]

    explanation: str
    severity_reason: str
    recommended_action: str

    values: dict[str, Any] = Field(
        default_factory=dict
    )

    evidence: list[Evidence] = Field(
        default_factory=list
    )

    evidence_status: Literal[
        "unavailable",
        "partial_or_unverified",
        "upstream_verified_quotes",
    ]

    expected_evidence: list[str] = Field(
        default_factory=list
    )


class AssessmentResult(Model):

    schema_version: Literal["1.0"] = "1.0"

    rule_config_version: str

    as_of_date: date

    assessment_status: Literal[
        "no_findings",
        "review_required",
    ]

    document_count: int

    severity_counts: dict[Severity, int]

    findings: list[RiskFinding]

    limitations: list[str]