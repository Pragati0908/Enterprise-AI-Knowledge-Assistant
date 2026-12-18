from decimal import Decimal

import pytest

from app.services.document_comparison.schemas import (
    ComparableField,
    ComparisonMode,
    ChangeCategory,
    FieldState,
)

from app.services.document_comparison.comparison_engine import (
    ComparisonEngine,
)


def present(value):

    return ComparableField(
        value=value,
        state=FieldState.PRESENT,
    )


def absent():

    return ComparableField(
        state=FieldState.CONFIRMED_ABSENT
    )


def compare(old, new, mode="version"):

    return ComparisonEngine.compare_field(
        name="unit_price",
        old=old,
        new=new,
        mode=ComparisonMode(mode),
    )


def test_unchanged_normalized_value():

    result = compare(
        present("INR 1000"),
        present("₹1,000.00"),
    )

    assert result.category == ChangeCategory.UNCHANGED


def test_modified_value():

    result = compare(
        present(1000),
        present(1100),
    )

    assert result.category == ChangeCategory.MODIFIED

    assert result.delta == Decimal("100")

    assert result.percentage_change == Decimal("10")


def test_cross_document_contradiction():

    result = compare(
        present(1000),
        present(1200),
        mode="cross_document",
    )

    assert (
        result.category
        == ChangeCategory.CONTRADICTION
    )

    assert result.delta == Decimal("200")


def test_added_field():

    result = compare(
        absent(),
        present(1000),
    )

    assert result.category == ChangeCategory.ADDED


def test_removed_field():

    result = compare(
        present(1000),
        absent(),
    )

    assert result.category == ChangeCategory.REMOVED


def test_missing_is_not_removed():

    result = compare(
        present(1000),
        ComparableField(),
    )

    assert result.category == ChangeCategory.UNCERTAIN

    assert result.review_required


def test_zero_baseline():

    result = compare(
        present(0),
        present(100),
    )

    assert result.delta == Decimal("100")

    assert result.percentage_change is None


def test_currency_mismatch():

    result = ComparisonEngine.compare_field(
        name="unit_price",
        old=present(1000),
        new=present(1200),
        mode=ComparisonMode.VERSION,
        same_currency=False,
    )

    assert result.category == ChangeCategory.UNCERTAIN

    assert result.delta is None