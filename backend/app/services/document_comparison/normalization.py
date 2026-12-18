from __future__ import annotations

import re

from datetime import date, datetime
from decimal import Decimal

from .field_mapping import (
    DECIMAL_FIELDS,
    DATE_FIELDS,
)


CURRENCY_ALIASES = {
    "₹": "INR",
    "RS": "INR",
    "RS.": "INR",
    "INR": "INR",
    "USD": "USD",
    "EUR": "EUR",
    "GBP": "GBP",
}


class ValueNormalizer:

    @staticmethod
    def normalize_decimal(value):

        if isinstance(value, bool):
            raise ValueError(
                "Boolean is not a numeric value."
            )

        text = str(value).strip()

        text = re.sub(
            r"^(INR|USD|EUR|GBP|RS\.?|₹)\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )

        text = text.replace(",", "")

        result = Decimal(text)

        if not result.is_finite():
            raise ValueError(
                "Non-finite numeric value."
            )

        return result

    @staticmethod
    def normalize_date(value):

        if isinstance(value, datetime):
            return value.date().isoformat()

        if isinstance(value, date):
            return value.isoformat()

        text = str(value).strip()

        formats = (
            "%Y-%m-%d",
            "%d/%m/%Y",
            "%d-%m-%Y",
            "%d %B %Y",
            "%d %b %Y",
        )

        for date_format in formats:

            try:

                return datetime.strptime(
                    text,
                    date_format,
                ).date().isoformat()

            except ValueError:
                continue

        raise ValueError(
            f"Unsupported date format: {value}"
        )

    @staticmethod
    def normalize_currency(value):

        text = str(value).strip().upper()

        if text not in CURRENCY_ALIASES:

            raise ValueError(
                f"Unsupported currency: {value}"
            )

        return CURRENCY_ALIASES[text]

    @staticmethod
    def normalize_text(value):

        if not isinstance(value, str):
            return value

        return " ".join(
            value.split()
        ).casefold()

    @classmethod
    def normalize(cls, field_name, value):

        if value is None:
            return None

        if field_name in DECIMAL_FIELDS:

            return cls.normalize_decimal(value)

        if field_name in DATE_FIELDS:

            return cls.normalize_date(value)

        if field_name == "currency":

            return cls.normalize_currency(value)

        return cls.normalize_text(value)