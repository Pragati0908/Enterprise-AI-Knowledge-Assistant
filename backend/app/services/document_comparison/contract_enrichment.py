from __future__ import annotations

import re

from copy import deepcopy
from decimal import Decimal, InvalidOperation
from typing import Any


class ContractEnrichmentService:

    """
    Recover explicitly labelled contract fields from
    cleaned source document text.

    Preserve existing extraction data and attach
    source-grounded evidence.

    Missing fields are not automatically classified
    as confirmed absent.
    """

    FIELD_LABELS = {
        "payment_terms": "Payment Terms",
        "maximum_unit_price": "Maximum Unit Price",
        "currency": "Currency",
        "audit_clause": "Audit Clause",
        "confidentiality_clause": "Confidentiality",
    }

    # Labels used to identify field boundaries in
    # cleaned contract text.

    KNOWN_LABELS = (
        "Contract Number",
        "Contract Value",
        "Party A",
        "Party B",
        "Effective Date",
        "Expiry Date",
        "Renewal Date",
        "Payment Terms",
        "Maximum Unit Price",
        "Unit Price",
        "Currency",
        "Confidentiality",
        "Confidentiality Clause",
        "Termination Clause",
        "Audit Clause",
        "Version",
    )

    @classmethod
    def find_labelled_value(
        cls,
        document_text: str,
        label: str,
    ) -> dict | None:

        """
        Locate an explicitly labelled field and its
        original quotation.

        Supports cleaned document text with or without
        colons.

        Field labels are matched case-sensitively to
        distinguish them from ordinary words appearing
        inside clause values.
        """

        boundaries = "|".join(
            re.escape(item)
            for item in sorted(
                cls.KNOWN_LABELS,
                key=len,
                reverse=True,
            )
        )

        # Match the field label only when followed
        # by a colon or whitespace.
        #
        # This prevents matching words such as
        # "confidentiality." inside a clause.

        pattern = (
            rf"(?<!\w)"
            rf"{re.escape(label)}"
            rf"(?:\s*:\s*|\s+)"
            rf"(?P<value>.*?)"
            rf"(?="
            rf"\s+(?:{boundaries})"
            rf"(?:\s*:\s*|\s+)"
            rf"|\Z)"
        )

        matches = list(
            re.finditer(
                pattern,
                document_text,
                flags=re.DOTALL,
            )
        )

        # Do not guess when multiple explicitly
        # labelled values are present.

        if len(matches) != 1:

            return None

        match = matches[0]

        value = match.group("value").strip()

        if not value:

            return None

        quotation = match.group(0).rstrip()

        start_index = match.start()

        end_index = (
            start_index + len(quotation)
        )

        return {
            "value": value,

            "quotation": quotation,

            "start_index": start_index,

            "end_index": end_index,
        }

    @staticmethod
    def normalize_value(
        field_name: str,
        value: str,
    ) -> Any:

        value = value.strip()

        if field_name == "currency":

            currency = value.upper()

            if currency not in {
                "INR",
                "USD",
                "EUR",
                "GBP",
            }:

                return None

            return currency

        if field_name == "maximum_unit_price":

            match = re.fullmatch(
                r"(?:INR|USD|EUR|GBP|₹|\$|€|£)?"
                r"\s*"
                r"(\d[\d,]*(?:\.\d+)?)",
                value,
                flags=re.IGNORECASE,
            )

            if match is None:

                return None

            try:

                amount = Decimal(
                    match.group(1).replace(",", "")
                )

            except InvalidOperation:

                return None

            if (
                not amount.is_finite()
                or amount < 0
            ):

                return None

            return str(amount)

        return value

    @staticmethod
    def build_evidence(
        extraction: dict,
        match: dict,
    ) -> dict:

        """
        Build evidence using exact quotation offsets.

        Do not invent page, vector or chunk identifiers.
        """

        return {
            "source_document": extraction[
                "source_document"
            ],

            "document_id": extraction.get(
                "document_id"
            ),

            "source_quote": match["quotation"],

            "page_number": None,

            "chunk_id": None,

            "vector_id": None,

            "start_index": match[
                "start_index"
            ],

            "end_index": match[
                "end_index"
            ],
        }

    @classmethod
    def enrich(
        cls,
        extraction: dict,
        document_text: str,
        confirmed_absent_fields: set[str] | None = None,
    ) -> dict:

        """
        Enrich contract extraction results without
        mutating the original extraction dictionary.
        """

        result = deepcopy(extraction)

        if result.get("document_type") != "contract":

            return result

        if not document_text.strip():

            raise ValueError(
                "Contract source text is empty."
            )

        confirmed_absent_fields = (
            confirmed_absent_fields or set()
        )

        unsupported = (
            confirmed_absent_fields
            - cls.FIELD_LABELS.keys()
        )

        if unsupported:

            raise ValueError(
                f"Unsupported absence fields: "
                f"{sorted(unsupported)}"
            )

        fields = result.setdefault(
            "fields",
            {},
        )

        field_status = result.setdefault(
            "field_status",
            {},
        )

        field_evidence = result.setdefault(
            "field_evidence",
            {},
        )

        enrichment_details = {}

        for field_name, label in (
            cls.FIELD_LABELS.items()
        ):

            existing_value = fields.get(
                field_name
            )

            existing_status = field_status.get(
                field_name
            )

            # Preserve previously extracted values.

            if (
                existing_value is not None
                and existing_status in {
                    "extracted",
                    "validated",
                    "valid",
                    "present",
                }
            ):

                continue

            match = cls.find_labelled_value(
                document_text=document_text,
                label=label,
            )

            if match is not None:

                normalized_value = cls.normalize_value(
                    field_name=field_name,
                    value=match["value"],
                )

                if normalized_value is None:

                    fields[field_name] = None

                    field_status[field_name] = (
                        "uncertain"
                    )

                    field_evidence[field_name] = []

                    continue

                # Do not silently reconcile a price
                # currency that conflicts with the
                # explicitly declared contract currency.

                if field_name == "maximum_unit_price":

                    price_currency = re.match(
                        r"^(INR|USD|EUR|GBP|₹|\$|€|£)",
                        match["value"],
                        flags=re.IGNORECASE,
                    )

                    currency_aliases = {
                        "₹": "INR",
                        "$": "USD",
                        "€": "EUR",
                        "£": "GBP",
                    }

                    declared_currency = (
                        cls.find_labelled_value(
                            document_text,
                            "Currency",
                        )
                    )

                    if (
                        price_currency
                        and declared_currency
                    ):

                        price_code = (
                            price_currency.group(1).upper()
                        )

                        price_code = currency_aliases.get(
                            price_code,
                            price_code,
                        )

                        declared_code = (
                            declared_currency["value"]
                            .strip()
                            .upper()
                        )

                        if price_code != declared_code:

                            fields[field_name] = None

                            field_status[field_name] = (
                                "uncertain"
                            )

                            field_evidence[field_name] = []

                            continue

                fields[field_name] = normalized_value

                field_status[field_name] = "extracted"

                field_evidence[field_name] = [
                    cls.build_evidence(
                        extraction=result,
                        match=match,
                    )
                ]

                enrichment_details[field_name] = {
                    "method": "labelled_source_extraction",
                    "status": "extracted",
                }

                continue

            # ------------------------------------------------
            # Explicitly reviewed absence
            # ------------------------------------------------

            label_exists = re.search(
                rf"(?<!\w){re.escape(label)}(?!\w)",
                document_text,
                flags=re.IGNORECASE,
            )

            if (
                field_name in confirmed_absent_fields
                and not label_exists
            ):

                fields[field_name] = None

                field_status[field_name] = (
                    "confirmed_absent"
                )

                field_evidence[field_name] = []

                enrichment_details[field_name] = {
                    "method": "reviewed_source_absence",
                    "status": "confirmed_absent",
                    "review_required": True,
                }

            else:

                fields.setdefault(
                    field_name,
                    None,
                )

                field_status.setdefault(
                    field_name,
                    "missing",
                )

                field_evidence.setdefault(
                    field_name,
                    [],
                )

        result["comparison_enrichment"] = {
            "version": "1.0",
            "method": "deterministic_contract_enrichment",
            "fields": enrichment_details,
        }

        return result