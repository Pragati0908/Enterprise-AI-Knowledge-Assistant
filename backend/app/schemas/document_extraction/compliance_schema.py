
from decimal import Decimal
from typing import Optional

from pydantic import Field

from .common import BaseExtractionSchema


class ComplianceSchemaV1(BaseExtractionSchema):
    schema_version: str = "1.0"

    policy_number: Optional[str] = Field(
        default=None,
        description="Compliance policy identifier",
    )

    policy_name: Optional[str] = Field(
        default=None,
        description="Name of the policy",
    )

    organisation: Optional[str] = Field(
        default=None,
        description="Organisation issuing the policy",
    )

    maximum_unit_price: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Maximum permitted unit price",
    )

    requires_approved_purchase_order: Optional[bool] = Field(
        default=None,
        description="Whether an approved PO is required",
    )

    quantity_must_match: Optional[bool] = Field(
        default=None,
        description="Whether invoice and PO quantities must match",
    )

    value_must_match: Optional[bool] = Field(
        default=None,
        description="Whether invoice and PO values must match",
    )

    requires_prior_approval_for_exception: Optional[bool] = Field(
        default=None,
        description="Whether prior approval is required for exceptions",
    )

    policy_description: Optional[str] = Field(
        default=None,
        description="Policy description or relevant rule text",
    )
