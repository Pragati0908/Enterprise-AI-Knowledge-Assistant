from __future__ import annotations

from .schemas import (
    ChangeCategory,
    FieldState,
)


class ComparisonEvidenceService:

    @staticmethod
    def verify_reference(
        evidence,
        expected_source,
        source_texts,
    ):

        evidence.verified = False

        if evidence.source_document != expected_source:
            return False

        if not evidence.quotation:
            return False

        source_text = source_texts.get(
            expected_source
        )

        if not source_text:
            return False

        start = evidence.start_index
        end = evidence.end_index

        if (start is None) != (end is None):
            return False

        if start is not None and end is not None:

            if not (
                0 <= start < end <= len(source_text)
            ):
                return False

            referenced_text = source_text[start:end]

            if evidence.offset_scope == "chunk":

                evidence.verified = (
                    evidence.quotation
                    in referenced_text
                )

            else:

                evidence.verified = (
                    referenced_text
                    == evidence.quotation
                )

        else:

            evidence.verified = (
                evidence.quotation
                in source_text
            )

        return evidence.verified

    @classmethod
    def verify_pair(
        cls,
        comparison,
        source_texts,
    ):

        for change in comparison.changes:

            for evidence in change.old_evidence:

                cls.verify_reference(
                    evidence,
                    comparison.baseline.source_document,
                    source_texts,
                )

            for evidence in change.new_evidence:

                cls.verify_reference(
                    evidence,
                    comparison.target.source_document,
                    source_texts,
                )

            if change.category == ChangeCategory.UNCHANGED:
                continue

            sides = [
                (
                    "Baseline",
                    change.old_state,
                    change.old_evidence,
                ),
                (
                    "Target",
                    change.new_state,
                    change.new_evidence,
                ),
            ]

            for label, state, evidence in sides:

                if state == FieldState.PRESENT:

                    if not any(
                        item.verified
                        for item in evidence
                    ):

                        change.review_required = True

                        change.review_reasons.append(
                            f"{label} quotation "
                            "could not be verified."
                        )

                    elif not any(
                        item.verified
                        and item.chunk_id is not None
                        for item in evidence
                    ):

                        change.review_required = True

                        change.review_reasons.append(
                            f"{label} chunk reference "
                            "is unavailable."
                        )

                elif state == FieldState.CONFIRMED_ABSENT:

                    change.review_required = True

                    change.review_reasons.append(
                        f"{label} absence requires "
                        "reviewed document coverage."
                    )

        return comparison