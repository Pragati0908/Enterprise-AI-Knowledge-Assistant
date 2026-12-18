from decimal import Decimal

import pytest

from app.services.document_comparison.normalization import (
    ValueNormalizer,
)


@pytest.mark.parametrize(
    "value",
    [
        "INR 1,000.00",
        "₹1,000",
        "1000",
        1000,
    ],
)
def test_decimal_normalization(value):

    assert (
        ValueNormalizer.normalize_decimal(value)
        == Decimal("1000")
    )


def test_date_normalization():

    assert (
        ValueNormalizer.normalize_date(
            "01/12/2026"
        )
        == "2026-12-01"
    )


def test_currency_normalization():

    assert (
        ValueNormalizer.normalize_currency("₹")
        == "INR"
    )


def test_text_normalization():

    assert (
        ValueNormalizer.normalize_text(
            " ABC   Technologies "
        )
        == "abc technologies"
    )


def test_invalid_date():

    with pytest.raises(ValueError):

        ValueNormalizer.normalize_date(
            "invalid date"
        )


def test_non_finite_number():

    with pytest.raises(ValueError):

        ValueNormalizer.normalize_decimal(
            "NaN"
        )