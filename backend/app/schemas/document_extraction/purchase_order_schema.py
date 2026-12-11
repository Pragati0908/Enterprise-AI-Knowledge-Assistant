
from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import Field

from .common import (
    BaseExtractionSchema,
    CurrencyCode,
)


class PurchaseOrderSchemaV1(BaseExtractionSchema):
    schema_version: str = "1.0"

    po_number: Optional[str] = Field(
        default=None,
        description="Purchase order number",
    )

    po_date: Optional[date] = Field(
        default=None,
        description="Purchase order issue date",
    )

    buyer_name: Optional[str] = Field(
        default=None,
        description="Purchasing organisation",
    )

    supplier_name: Optional[str] = Field(
        default=None,
        description="Supplier organisation",
    )

    currency: Optional[CurrencyCode] = Field(
        default=None,
        description="Currency code",
    )

    item_description: Optional[str] = Field(
        default=None,
        description="Description of the purchased item",
    )

    quantity: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Ordered quantity",
    )

    unit_price: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Purchase order unit price",
    )

    total_amount: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Purchase order total amount",
    )

    delivery_date: Optional[date] = Field(
        default=None,
        description="Expected delivery date",
    )

    payment_terms: Optional[str] = Field(
        default=None,
        description="Payment terms",
    )
