"""Deterministic risk input normalization."""

from datetime import date
from decimal import Decimal, InvalidOperation

import re
import unicodedata


def known(document, field):

    value = document.fields.get(field)

    return (
        document.field_status.get(field) == "extracted"
        and value is not None
        and (
            not isinstance(value, str)
            or bool(value.strip())
        )
    )


def value_of(document, field):

    return (
        document.fields.get(field)
        if known(document, field)
        else None
    )


def number(document, field):

    value = value_of(document, field)

    if value is None or isinstance(value, bool):
        return None

    try:

        result = Decimal(str(value))

        return result if result.is_finite() else None

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        return None


def identity(value):

    if not isinstance(value, str):
        return None

    normalized = unicodedata.normalize(
        "NFKC",
        value,
    )

    return " ".join(
        normalized.casefold().split()
    ) or None


def currency(document):

    value = value_of(document, "currency")

    if (
        isinstance(value, str)
        and re.fullmatch(
            r"[A-Za-z]{3}",
            value.strip(),
        )
    ):
        return value.strip().upper()

    return None


def parsed_date(document, field):

    value = value_of(document, field)

    if isinstance(value, date):
        return value

    if (
        not isinstance(value, str)
        or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}",
            value,
        )
    ):
        return None

    try:
        return date.fromisoformat(value)

    except ValueError:
        return None