"""Configurable risk detection rules and thresholds."""

from dataclasses import dataclass
from decimal import Decimal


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

        decimals = (
            self.medium_delta_pct,
            self.high_delta_pct,
            self.critical_limit_excess_pct,
            self.unusual_inr_total,
        )

        if any(
            not isinstance(value, Decimal)
            or not value.is_finite()
            or value <= 0
            for value in decimals
        ):
            raise ValueError(
                "Thresholds must be finite "
                "positive Decimal values"
            )

        if self.medium_delta_pct > self.high_delta_pct:
            raise ValueError(
                "Medium delta cannot exceed high delta"
            )

        if (
            self.critical_limit_excess_pct
            < self.high_delta_pct
        ):
            raise ValueError(
                "Critical compliance threshold must "
                "be >= high discrepancy threshold"
            )

        if not (
            0
            <= self.deadline_high_days
            <= self.deadline_warning_days
        ):
            raise ValueError("Invalid deadline window")


REQUIRED = {

    "invoice": (
        "invoice_number",
        "invoice_date",
        "vendor_name",
        "total_amount",
    ),

    "purchase_order": (
        "po_number",
        "po_date",
        "supplier_name",
        "total_amount",
    ),

    "contract": (
        "contract_number",
        "party_a",
        "party_b",
        "effective_date",
    ),

    "compliance": (
        "policy_number",
        "policy_name",
        "maximum_unit_price",
    ),
}


DEADLINE_FIELDS = (
    "due_date",
    "payment_due_date",
    "renewal_date",
    "expiry_date",
    "expiration_date",
)