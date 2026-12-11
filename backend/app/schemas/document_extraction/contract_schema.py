
from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import Field

from .common import BaseExtractionSchema


class ContractSchemaV1(BaseExtractionSchema):
    schema_version: str = "1.0"

    contract_number: Optional[str] = Field(
        default=None,
        description="Contract identifier",
    )

    party_a: Optional[str] = Field(
        default=None,
        description="First contracting party",
    )

    party_b: Optional[str] = Field(
        default=None,
        description="Second contracting party",
    )

    effective_date: Optional[date] = Field(
        default=None,
        description="Contract effective date",
    )

    expiry_date: Optional[date] = Field(
        default=None,
        description="Contract expiry date",
    )

    renewal_date: Optional[date] = Field(
        default=None,
        description="Contract renewal date",
    )

    contract_value: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Total contract value",
    )

    unit_price: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Contract unit price",
    )

    payment_terms: Optional[str] = Field(
        default=None,
        description="Contract payment terms",
    )

    termination_clause: Optional[str] = Field(
        default=None,
        description="Contract termination clause",
    )
