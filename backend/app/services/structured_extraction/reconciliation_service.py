
from decimal import Decimal, InvalidOperation
from typing import Any


class ReconciliationService:
    """
    Compares explicitly mapped fields between two documents.

    Original extracted values are preserved.
    Reconciliation results are stored separately.
    """

    @staticmethod
    def _to_decimal(value: Any) -> Decimal:
        """
        Convert a value to Decimal for safe numeric comparison.
        """

        if isinstance(value, bool):
            raise InvalidOperation(
                "Boolean values are not numeric comparison values."
            )

        try:
            return Decimal(str(value).strip())

        except (InvalidOperation, ValueError, TypeError):
            raise InvalidOperation(
                f"Cannot convert {value!r} to Decimal."
            )

    @staticmethod
    def _normalize_string(value: Any) -> str:
        """
        Normalize string values for case-insensitive comparison.
        """

        return str(value).strip().casefold()

    def compare_fields(
        self,
        document_a: dict,
        document_b: dict,
        comparison_rules: list[dict],
    ) -> dict:
        """
        Compare fields from two extracted documents.

        Parameters
        ----------
        document_a:
            First extraction result.

        document_b:
            Second extraction result.

        comparison_rules:
            Explicit field mappings and comparison types.

        Returns
        -------
        dict:
            Comparisons, conflicts, and reconciliation status.
        """

        fields_a = document_a.get(
            "fields",
            {},
        )

        fields_b = document_b.get(
            "fields",
            {},
        )

        if not isinstance(fields_a, dict):
            raise TypeError(
                "document_a['fields'] must be a dictionary."
            )

        if not isinstance(fields_b, dict):
            raise TypeError(
                "document_b['fields'] must be a dictionary."
            )

        if not isinstance(comparison_rules, list):
            raise TypeError(
                "comparison_rules must be a list."
            )

        source_a = document_a.get(
            "source_document"
        )

        source_b = document_b.get(
            "source_document"
        )

        comparisons = []
        conflicts = []
        invalid_comparisons = []

        # --------------------------------------------------
        # 1. Iterate over explicit comparison rules
        # --------------------------------------------------

        for rule in comparison_rules:

            if not isinstance(rule, dict):
                raise TypeError(
                    "Each comparison rule must be a dictionary."
                )

            field_a = rule["field_a"]
            field_b = rule["field_b"]

            comparison_type = rule.get(
                "comparison_type",
                "string",
            )

            value_a = fields_a.get(field_a)
            value_b = fields_b.get(field_b)

            comparison = {
                "field_a": field_a,
                "field_b": field_b,
                "source_a": source_a,
                "source_b": source_b,
                "value_a": value_a,
                "value_b": value_b,
                "comparison_type": comparison_type,
                "comparison_status": "not_comparable",
                "difference": None,
                "error": None,
            }

            # --------------------------------------------------
            # 2. Missing values
            # --------------------------------------------------

            if value_a is None or value_b is None:

                comparison["comparison_status"] = (
                    "not_comparable"
                )

                comparisons.append(
                    comparison
                )

                continue

            # --------------------------------------------------
            # 3. Numeric comparison
            # --------------------------------------------------

            if comparison_type == "numeric":

                try:
                    decimal_a = self._to_decimal(
                        value_a
                    )

                    decimal_b = self._to_decimal(
                        value_b
                    )

                    difference = (
                        decimal_a - decimal_b
                    )

                    comparison["difference"] = str(
                        difference
                    )

                    if decimal_a == decimal_b:

                        comparison["comparison_status"] = (
                            "match"
                        )

                    else:

                        comparison["comparison_status"] = (
                            "conflict"
                        )

                        conflicts.append(
                            comparison
                        )

                except InvalidOperation as exc:

                    comparison["comparison_status"] = (
                        "invalid"
                    )

                    comparison["error"] = str(
                        exc
                    )

                    invalid_comparisons.append(
                        comparison
                    )

            # --------------------------------------------------
            # 4. String comparison
            # --------------------------------------------------

            elif comparison_type == "string":

                normalized_a = (
                    self._normalize_string(
                        value_a
                    )
                )

                normalized_b = (
                    self._normalize_string(
                        value_b
                    )
                )

                if normalized_a == normalized_b:

                    comparison["comparison_status"] = (
                        "match"
                    )

                else:

                    comparison["comparison_status"] = (
                        "conflict"
                    )

                    conflicts.append(
                        comparison
                    )

            # --------------------------------------------------
            # 5. Unsupported comparison type
            # --------------------------------------------------

            else:

                comparison["comparison_status"] = (
                    "invalid"
                )

                comparison["error"] = (
                    "Unsupported comparison type: "
                    f"{comparison_type}"
                )

                invalid_comparisons.append(
                    comparison
                )

            comparisons.append(
                comparison
            )

        # --------------------------------------------------
        # 6. Determine overall reconciliation status
        # --------------------------------------------------

        if invalid_comparisons:

            reconciliation_status = "invalid"

        elif conflicts:

            reconciliation_status = (
                "conflict_detected"
            )

        elif comparisons and all(
            item["comparison_status"] == "not_comparable"
            for item in comparisons
        ):

            reconciliation_status = (
                "not_comparable"
            )

        else:

            reconciliation_status = (
                "matched"
            )

        # --------------------------------------------------
        # 7. Return result
        # --------------------------------------------------

        return {
            "source_document_a": source_a,
            "source_document_b": source_b,
            "reconciliation_status": (
                reconciliation_status
            ),
            "comparisons": comparisons,
            "conflicts": conflicts,
            "invalid_comparisons": (
                invalid_comparisons
            ),
        }

    @staticmethod
    def classify_field_candidates(
        candidates: list[Any],
    ) -> dict:
        """
        Classify multiple candidate values for one field.

        This helper supports field-level ambiguity detection.
        It does not choose a preferred value automatically.
        """

        if not isinstance(candidates, list):
            raise TypeError(
                "candidates must be a list."
            )

        non_missing_candidates = [
            value
            for value in candidates
            if value is not None
        ]

        if not non_missing_candidates:

            return {
                "value": None,
                "field_status": "missing",
                "candidates": [],
            }

        normalized_candidates = {
            str(value).strip().casefold()
            for value in non_missing_candidates
        }

        if len(normalized_candidates) == 1:

            return {
                "value": non_missing_candidates[0],
                "field_status": "extracted",
                "candidates": (
                    non_missing_candidates
                ),
            }

        return {
            "value": None,
            "field_status": "ambiguous",
            "candidates": (
                non_missing_candidates
            ),
        }
