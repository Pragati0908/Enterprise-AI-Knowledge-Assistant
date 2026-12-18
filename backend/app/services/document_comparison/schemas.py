from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Any, Literal

from pydantic import (
    BaseModel,
    Field,
    model_validator,
)


class ComparisonMode(str, Enum):
    VERSION = "version"
    CROSS_DOCUMENT = "cross_document"


class ChangeCategory(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    UNCHANGED = "unchanged"
    CONTRADICTION = "contradiction"
    UNCERTAIN = "uncertain"


class FieldState(str, Enum):
    PRESENT = "present"
    CONFIRMED_ABSENT = "confirmed_absent"
    MISSING = "missing"
    INVALID = "invalid"
    UNCERTAIN = "uncertain"


class DocumentIdentity(BaseModel):
    document_id: str = Field(min_length=1)
    logical_document_id: str = Field(min_length=1)

    document_type: Literal[
        "invoice",
        "purchase_order",
        "contract",
        "compliance",
    ]

    source_document: str = Field(min_length=1)

    version: int = Field(default=1, ge=1)

    schema_version: str = "1.0"


class EvidenceReference(BaseModel):

    source_document: str

    quotation: str | None = None

    document_id: str | None = None

    evidence_id: str | None = None

    chunk_id: str | int | None = None

    vector_id: int | None = None

    page: int | None = None

    start_index: int | None = None

    end_index: int | None = None

    offset_scope: Literal[
        "quotation",
        "chunk",
    ] = "quotation"

    verified: bool = False


class ComparableField(BaseModel):
    value: Any = None

    state: FieldState = FieldState.MISSING

    evidence: list[EvidenceReference] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_state(self):
        if (
            self.state == FieldState.PRESENT
            and self.value is None
        ):
            raise ValueError(
                "Present fields must contain a value."
            )

        if (
            self.state == FieldState.CONFIRMED_ABSENT
            and self.value is not None
        ):
            raise ValueError(
                "Confirmed absent fields cannot contain a value."
            )

        return self


class ComparisonDocument(BaseModel):
    identity: DocumentIdentity

    fields: dict[str, ComparableField] = Field(
        default_factory=dict
    )


class ComparisonRequest(BaseModel):
    mode: ComparisonMode

    baseline: ComparisonDocument

    targets: list[ComparisonDocument] = Field(
        min_length=1,
        max_length=20,
    )

    @model_validator(mode="after")
    def validate_documents(self):

        baseline = self.baseline.identity

        seen = {baseline.document_id}

        for target in self.targets:

            identity = target.identity

            if identity.document_id in seen:
                raise ValueError(
                    "Duplicate document identity."
                )

            seen.add(identity.document_id)

            if self.mode == ComparisonMode.VERSION:

                if (
                    identity.logical_document_id
                    != baseline.logical_document_id
                ):
                    raise ValueError(
                        "Version comparison requires "
                        "the same logical document."
                    )

                if (
                    identity.document_type
                    != baseline.document_type
                ):
                    raise ValueError(
                        "Version document types must match."
                    )

                if identity.version <= baseline.version:
                    raise ValueError(
                        "Target version must be newer "
                        "than baseline version."
                    )

        return self


class FieldComparison(BaseModel):
    field_name: str

    category: ChangeCategory

    old_value: Any = None

    new_value: Any = None

    old_state: FieldState

    new_state: FieldState

    delta: Decimal | None = None

    percentage_change: Decimal | None = None

    old_evidence: list[EvidenceReference] = Field(
        default_factory=list
    )

    new_evidence: list[EvidenceReference] = Field(
        default_factory=list
    )

    review_required: bool = False

    review_reasons: list[str] = Field(
        default_factory=list
    )

    explanation: str = ""


class BusinessImplication(BaseModel):
    code: str

    description: str

    amount: Decimal | None = None

    currency: str | None = None

    related_fields: list[str] = Field(
        default_factory=list
    )

    review_required: bool = True


class PairwiseComparisonResult(BaseModel):
    baseline: DocumentIdentity

    target: DocumentIdentity

    mode: ComparisonMode

    changes: list[FieldComparison]

    summary: dict[str, int]

    implications: list[BusinessImplication] = Field(
        default_factory=list
    )


class ComparisonResult(BaseModel):
    schema_version: str = "1.0"

    mode: ComparisonMode

    comparison_status: Literal[
        "success",
        "review_required",
    ]

    comparisons: list[PairwiseComparisonResult]