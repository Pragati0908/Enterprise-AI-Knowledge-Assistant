from __future__ import annotations

from .comparison_engine import ComparisonEngine

from .evidence_service import (
    ComparisonEvidenceService,
)

from .business_implications import (
    BusinessImplicationService,
)

from .schemas import ComparisonMode


class ComparisonService:

    @classmethod
    def compare(
        cls,
        request,
        source_texts=None,
    ):

        source_texts = source_texts or {}

        result = ComparisonEngine.compare(
            request
        )

        for target, comparison in zip(
            request.targets,
            result.comparisons,
        ):

            ComparisonEvidenceService.verify_pair(
                comparison,
                source_texts,
            )

            comparison.implications = (
                BusinessImplicationService.generate(
                    comparison
                )
            )

            if request.mode == ComparisonMode.CROSS_DOCUMENT:

                baseline = request.baseline

                if (
                    baseline.identity.document_type
                    == "invoice"
                    and target.identity.document_type
                    in {"contract", "compliance"}
                ):

                    implication = (
                        BusinessImplicationService
                        .check_price_constraint(
                            invoice=baseline,
                            constraint_document=target,
                            applicability_confirmed=False,
                        )
                    )

                    comparison.implications.append(
                        implication
                    )

                elif (
                    not comparison.changes
                    and not comparison.implications
                ):

                    comparison.implications.append(
                        BusinessImplicationService
                        .check_price_constraint(
                            invoice=baseline,
                            constraint_document=target,
                            applicability_confirmed=False,
                        )
                    ) if (
                        baseline.identity.document_type
                        == "invoice"
                        and target.identity.document_type
                        in {"contract", "compliance"}
                    ) else None

                    if not comparison.implications:

                        from .schemas import (
                            BusinessImplication,
                        )

                        comparison.implications.append(
                            BusinessImplication(
                                code="NO_COMPARABLE_FIELDS",
                                description=(
                                    "No supported field "
                                    "alignment for this "
                                    "document pair."
                                ),
                            )
                        )

        review_required = any(
            any(
                change.review_required
                for change in comparison.changes
            )
            or any(
                implication.review_required
                for implication in comparison.implications
            )
            for comparison in result.comparisons
        )

        result.comparison_status = (
            "review_required"
            if review_required
            else "success"
        )

        return result