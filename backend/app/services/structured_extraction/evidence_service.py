
from typing import Any


class EvidenceService:
    """
    Attaches supporting evidence to extracted fields.

    Evidence should originate from the existing document
    traceability pipeline, not from invented page or chunk IDs.
    """

    def attach_evidence(
        self,
        extraction_result: dict[str, Any],
        evidence_by_field: dict[str, list[dict[str, Any]]],
        document_text: str | None = None,
    ) -> dict[str, Any]:
        """
        Attach evidence to extracted fields.

        Parameters
        ----------
        extraction_result:
            Structured extraction result envelope.

        evidence_by_field:
            Evidence records resolved by the document
            traceability pipeline, grouped by field.

        document_text:
            Optional original extracted document text.
            If supplied, source quotes are checked against it.

        Returns
        -------
        dict:
            Updated extraction result with field evidence.
        """

        fields = extraction_result.get(
            "fields",
            {},
        )

        if not isinstance(fields, dict):
            raise TypeError(
                "extraction_result['fields'] must be a dictionary."
            )

        if not isinstance(evidence_by_field, dict):
            raise TypeError(
                "evidence_by_field must be a dictionary."
            )

        field_evidence = {}
        evidence_warnings = []

        # --------------------------------------------------
        # 1. Iterate over extracted fields
        # --------------------------------------------------

        for field_name, field_value in fields.items():

            # Missing values must not have evidence attached.
            if field_value is None:
                field_evidence[field_name] = []
                continue

            supplied_evidence = evidence_by_field.get(
                field_name,
                [],
            )

            if not isinstance(supplied_evidence, list):
                evidence_warnings.append(
                    f"Evidence for '{field_name}' "
                    "must be a list."
                )

                field_evidence[field_name] = []
                continue

            verified_evidence = []

            # --------------------------------------------------
            # 2. Check individual evidence records
            # --------------------------------------------------

            for evidence_record in supplied_evidence:

                if not isinstance(evidence_record, dict):
                    evidence_warnings.append(
                        f"Invalid evidence record for "
                        f"'{field_name}'."
                    )
                    continue

                source_quote = evidence_record.get(
                    "source_quote"
                )

                # If the original text is supplied, the quote
                # must be present exactly in the source text.
                if document_text is not None:

                    if not isinstance(source_quote, str):
                        evidence_warnings.append(
                            f"Evidence quote is missing for "
                            f"'{field_name}'."
                        )
                        continue

                    if not source_quote.strip():
                        evidence_warnings.append(
                            f"Evidence quote is empty for "
                            f"'{field_name}'."
                        )
                        continue

                    if source_quote not in document_text:
                        evidence_warnings.append(
                            f"Evidence quote for '{field_name}' "
                            "was not found in the document text."
                        )
                        continue

                verified_evidence.append(
                    dict(evidence_record)
                )

            # --------------------------------------------------
            # 3. Attach verified evidence
            # --------------------------------------------------

            field_evidence[field_name] = (
                verified_evidence
            )

        # --------------------------------------------------
        # 4. Update extraction result
        # --------------------------------------------------

        extraction_result["field_evidence"] = (
            field_evidence
        )

        extraction_result["evidence_warnings"] = (
            evidence_warnings
        )

        return extraction_result
