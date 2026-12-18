from __future__ import annotations

from collections import Counter
from decimal import Decimal

from .schemas import (
    ChangeCategory,
    ComparableField,
    ComparisonMode,
    ComparisonRequest,
    ComparisonResult,
    FieldComparison,
    FieldState,
    PairwiseComparisonResult,
)

from .field_mapping import (
    CROSS_DOCUMENT_FIELDS,
    MONETARY_FIELDS,
)

from .normalization import ValueNormalizer


class ComparisonEngine:

    @staticmethod
    def get_field_names(baseline, target, mode):

        if mode == ComparisonMode.VERSION:

            return sorted(
                set(baseline.fields)
                | set(target.fields)
            )

        document_types = frozenset({
            baseline.identity.document_type,
            target.identity.document_type,
        })

        return sorted(
            CROSS_DOCUMENT_FIELDS.get(
                document_types,
                set(),
            )
        )

    @staticmethod
    def same_currency(baseline, target):

        old = baseline.fields.get("currency")
        new = target.fields.get("currency")

        if old is None or new is None:
            return False

        if (
            old.state != FieldState.PRESENT
            or new.state != FieldState.PRESENT
        ):
            return False

        try:

            return (
                ValueNormalizer.normalize_currency(
                    old.value
                )
                ==
                ValueNormalizer.normalize_currency(
                    new.value
                )
            )

        except ValueError:
            return False

    @classmethod
    def compare_field(
        cls,
        name,
        old,
        new,
        mode,
        same_currency=True,
    ):

        result = FieldComparison(
            field_name=name,
            category=ChangeCategory.UNCERTAIN,
            old_value=old.value,
            new_value=new.value,
            old_state=old.state,
            new_state=new.state,
            old_evidence=old.evidence,
            new_evidence=new.evidence,
        )

        uncertain_states = {
            FieldState.MISSING,
            FieldState.INVALID,
            FieldState.UNCERTAIN,
        }

        if (
            old.state in uncertain_states
            or new.state in uncertain_states
        ):

            result.review_required = True

            result.review_reasons.append(
                "Missing or unreliable field value."
            )

            return result

        if (
            old.state == FieldState.CONFIRMED_ABSENT
            and new.state == FieldState.CONFIRMED_ABSENT
        ):

            result.category = ChangeCategory.UNCHANGED

            return result

        if mode == ComparisonMode.VERSION:

            if old.state == FieldState.CONFIRMED_ABSENT:

                result.category = ChangeCategory.ADDED

                return result

            if new.state == FieldState.CONFIRMED_ABSENT:

                result.category = ChangeCategory.REMOVED

                return result

        elif (
            old.state == FieldState.CONFIRMED_ABSENT
            or new.state == FieldState.CONFIRMED_ABSENT
        ):

            result.review_required = True

            result.review_reasons.append(
                "Field presence differs across documents."
            )

            return result

        if (
            name in MONETARY_FIELDS
            and not same_currency
        ):

            result.review_required = True

            result.review_reasons.append(
                "Currency is different or unconfirmed."
            )

            return result

        try:

            old_value = ValueNormalizer.normalize(
                name,
                old.value,
            )

            new_value = ValueNormalizer.normalize(
                name,
                new.value,
            )

        except (ValueError, ArithmeticError):

            result.review_required = True

            result.review_reasons.append(
                "Field normalization failed."
            )

            return result

        if (
            isinstance(old_value, Decimal)
            and isinstance(new_value, Decimal)
        ):

            result.delta = new_value - old_value

            if old_value != 0:

                result.percentage_change = (
                    (
                        result.delta
                        / abs(old_value)
                    )
                    * Decimal("100")
                ).quantize(
                    Decimal("0.01")
                )

        if old_value == new_value:

            result.category = ChangeCategory.UNCHANGED

        elif mode == ComparisonMode.VERSION:

            result.category = ChangeCategory.MODIFIED

        else:

            result.category = (
                ChangeCategory.CONTRADICTION
            )

            result.review_required = True

        result.explanation = (
            f"{name}: {result.category.value}"
        )

        return result

    @classmethod
    def compare_pair(cls, baseline, target, mode):

        changes = []

        names = cls.get_field_names(
            baseline,
            target,
            mode,
        )

        same_currency = cls.same_currency(
            baseline,
            target,
        )

        for name in names:

            old = baseline.fields.get(
                name,
                ComparableField(),
            )

            new = target.fields.get(
                name,
                ComparableField(),
            )

            changes.append(
                cls.compare_field(
                    name=name,
                    old=old,
                    new=new,
                    mode=mode,
                    same_currency=same_currency,
                )
            )

        summary = Counter(
            item.category.value
            for item in changes
        )

        return PairwiseComparisonResult(
            baseline=baseline.identity,
            target=target.identity,
            mode=mode,
            changes=changes,
            summary={
                category.value: summary.get(
                    category.value,
                    0,
                )
                for category in ChangeCategory
            },
        )

    @classmethod
    def compare(cls, request: ComparisonRequest):

        comparisons = [
            cls.compare_pair(
                request.baseline,
                target,
                request.mode,
            )
            for target in request.targets
        ]

        review_required = any(
            change.review_required
            for comparison in comparisons
            for change in comparison.changes
        )

        return ComparisonResult(
            mode=request.mode,
            comparison_status=(
                "review_required"
                if review_required
                else "success"
            ),
            comparisons=comparisons,
        )