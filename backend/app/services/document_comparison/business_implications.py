from __future__ import annotations

from .schemas import (
    BusinessImplication,
    ChangeCategory,
    ComparisonMode,
    FieldState,
)

from .normalization import ValueNormalizer


class BusinessImplicationService:

    @staticmethod
    def generate(comparison):

        implications = []

        if comparison.mode != ComparisonMode.CROSS_DOCUMENT:
            return implications

        if (
            comparison.baseline.document_type
            != "purchase_order"
            or comparison.target.document_type
            != "invoice"
        ):
            return implications

        changes = {
            item.field_name: item
            for item in comparison.changes
        }

        currency_change = changes.get("currency")

        currency = None

        if (
            currency_change
            and currency_change.category
            == ChangeCategory.UNCHANGED
        ):

            currency = (
                ValueNormalizer.normalize_currency(
                    currency_change.new_value
                )
            )

        if currency is None:
            return implications

        for field_name, code in [
            (
                "unit_price",
                "UNIT_PRICE_DISCREPANCY",
            ),
            (
                "total_amount",
                "TOTAL_AMOUNT_DISCREPANCY",
            ),
        ]:

            change = changes.get(field_name)

            if (
                change is None
                or change.category
                != ChangeCategory.CONTRADICTION
                or change.delta is None
            ):
                continue

            direction = (
                "higher"
                if change.delta > 0
                else "lower"
            )

            description = (
                f"Invoice {field_name} is "
                f"{currency} {abs(change.delta)} "
                f"{direction} than the purchase order. "
                "Review pricing and applicable terms. "
                "This does not establish wrongdoing "
                "or approval status."
            )

            if change.review_reasons:

                description += (
                    " Source evidence requires review."
                )

            implications.append(
                BusinessImplication(
                    code=code,
                    description=description,
                    amount=change.delta,
                    currency=currency,
                    related_fields=[field_name],
                )
            )

        return implications

    @staticmethod
    def check_price_constraint(
        invoice,
        constraint_document,
        applicability_confirmed=False,
    ):

        price = invoice.fields.get(
            "unit_price"
        )

        limit = constraint_document.fields.get(
            "maximum_unit_price"
        )

        invoice_currency = invoice.fields.get(
            "currency"
        )

        constraint_currency = (
            constraint_document.fields.get(
                "currency"
            )
        )

        required_fields = [
            price,
            limit,
            invoice_currency,
            constraint_currency,
        ]

        if any(
            field is None
            or field.state != FieldState.PRESENT
            for field in required_fields
        ):

            return BusinessImplication(
                code="CONSTRAINT_UNCERTAIN",
                description=(
                    "Required price or currency "
                    "information is unavailable."
                ),
            )

        try:

            currency = (
                ValueNormalizer.normalize_currency(
                    invoice_currency.value
                )
            )

            limit_currency = (
                ValueNormalizer.normalize_currency(
                    constraint_currency.value
                )
            )

            actual_price = (
                ValueNormalizer.normalize_decimal(
                    price.value
                )
            )

            maximum_price = (
                ValueNormalizer.normalize_decimal(
                    limit.value
                )
            )

        except (ValueError, ArithmeticError):

            return BusinessImplication(
                code="CONSTRAINT_UNCERTAIN",
                description=(
                    "Price constraint normalization failed."
                ),
            )

        if currency != limit_currency:

            return BusinessImplication(
                code="CONSTRAINT_UNCERTAIN",
                description=(
                    "Price currencies are not comparable."
                ),
            )

        difference = actual_price - maximum_price

        if not applicability_confirmed:

            return BusinessImplication(
                code="CONSTRAINT_APPLICABILITY_UNCERTAIN",
                description=(
                    f"Invoice price minus stated limit: "
                    f"{currency} {difference}. "
                    "Applicability of the contract or "
                    "policy must be confirmed."
                ),
                amount=difference,
                currency=currency,
                related_fields=[
                    "unit_price",
                    "maximum_unit_price",
                ],
            )

        if difference > 0:

            return BusinessImplication(
                code="PRICE_LIMIT_EXCEEDED",
                description=(
                    f"Invoice unit price exceeds the "
                    f"stated applicable limit by "
                    f"{currency} {difference}. "
                    "Review evidence and exceptions."
                ),
                amount=difference,
                currency=currency,
                related_fields=[
                    "unit_price",
                    "maximum_unit_price",
                ],
            )

        return BusinessImplication(
            code="PRICE_WITHIN_LIMIT",
            description=(
                "Invoice unit price does not exceed "
                "the stated applicable limit. "
                "This is not an overall compliance decision."
            ),
            currency=currency,
            related_fields=[
                "unit_price",
                "maximum_unit_price",
            ],
        )