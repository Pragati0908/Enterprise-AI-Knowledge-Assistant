
from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import Field

from .common import (
    BaseExtractionSchema,
    CurrencyCode,
)


class InvoiceSchemaV1(BaseExtractionSchema):
    schema_version: str = "1.0"

    invoice_number: Optional[str] = Field(
        default=None,
        description="Invoice number",
    )

    invoice_date: Optional[date] = Field(
        default=None,
        description="Invoice issue date",
    )

    due_date: Optional[date] = Field(
        default=None,
        description="Invoice payment due date",
    )

    vendor_name: Optional[str] = Field(
        default=None,
        description="Supplier or vendor name",
    )

    buyer_name: Optional[str] = Field(
        default=None,
        description="Purchasing organisation",
    )

    purchase_order_number: Optional[str] = Field(
        default=None,
        description="Referenced purchase order number",
    )

    currency: Optional[CurrencyCode] = Field(
        default=None,
        description="Currency code",
    )

    subtotal: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Invoice subtotal before tax",
    )

    tax_amount: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Invoice tax amount",
    )

    total_amount: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Total invoice amount",
    )

    quantity: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Quantity invoiced",
    )

    unit_price: Optional[Decimal] = Field(
        default=None,
        ge=0,
        description="Invoice unit price",
    )

    payment_terms: Optional[str] = Field(
        default=None,
        description="Invoice payment terms",
    )
