
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CurrencyCode(str, Enum):
    INR = "INR"
    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"


class ExtractionStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class FieldStatus(str, Enum):
    EXTRACTED = "extracted"
    MISSING = "missing"
    AMBIGUOUS = "ambiguous"
    CONFLICT = "conflict"
    INVALID = "invalid"


class BaseExtractionSchema(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


class Evidence(BaseModel):
    source_document: str = Field(
        description="Original source document filename"
    )

    page_number: Optional[int] = Field(
        default=None,
        ge=1,
    )

    chunk_id: Optional[int] = None

    source_quote: Optional[str] = Field(
        default=None,
        description="Exact supporting text from the document",
    )


class FieldExtraction(BaseModel):
    value: Optional[str | int | float | bool] = None

    status: FieldStatus

    evidence: list[Evidence] = Field(
        default_factory=list
    )

    confidence: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )

    reason: Optional[str] = None
