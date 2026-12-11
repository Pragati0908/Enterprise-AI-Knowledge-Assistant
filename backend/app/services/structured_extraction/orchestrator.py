"""
Structured Extraction Orchestrator.

Coordinates:
1. Document type normalization
2. Schema selection
3. LLM-based extraction
4. Field validation
5. Week 2 source traceability
6. Evidence resolution
7. Compliance Boolean evidence resolution
8. Evidence verification and attachment

Traceability identifiers are copied from the original traced chunks.
No page, chunk, vector, or evidence identifiers are fabricated.

Boolean compliance values are associated with explicit source
policy statements rather than literal True or False strings.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Callable, Mapping

from app.schemas.document_extraction.schema_registry import (
    get_schema,
    normalize_document_type,
)

from app.services.source_traceability_service import (
    SourceTraceabilityService,
)

from app.services.structured_extraction.extraction_service import (
    StructuredExtractionService,
)

from app.services.structured_extraction.validation_service import (
    FieldValidationService,
)

from app.services.structured_extraction.evidence_service import (
    EvidenceService,
)


# ==================================================
# 1. ADAPTER TYPE DEFINITIONS
# ==================================================

ValidationAdapter = Callable[
    [dict[str, Any], str],
    dict[str, Any],
]

EvidenceResolver = Callable[
    [str, dict[str, Any]],
    Mapping[str, Any],
]


# ==================================================
# 2. DATE EVIDENCE MATCHING HELPER
# ==================================================

def _date_matches_line(
    value: str,
    line: str,
) -> bool:
    """
    Compare an ISO date value with dates written in common
    document formats.
    """

    try:
        expected_date = date.fromisoformat(
            value.strip()
        )

    except (ValueError, TypeError):
        return False

    date_patterns = [
        r"\b\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}\b",
        r"\b[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}\b",
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b",
        r"\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b",
    ]

    date_formats = [
        "%d %b %Y",
        "%d %B %Y",
        "%b %d %Y",
        "%b %d, %Y",
        "%B %d %Y",
        "%B %d, %Y",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%Y/%m/%d",
        "%Y-%m-%d",
    ]

    for pattern in date_patterns:

        matches = re.findall(
            pattern,
            line,
            flags=re.IGNORECASE,
        )

        for candidate in matches:

            for date_format in date_formats:

                try:

                    parsed_date = datetime.strptime(
                        candidate.strip(),
                        date_format,
                    ).date()

                    if parsed_date == expected_date:
                        return True

                except ValueError:
                    continue

    return False


# ==================================================
# 3. COMPLIANCE BOOLEAN EVIDENCE MATCHING HELPER
# ==================================================

def find_compliance_boolean_evidence(
    field_name: str,
    field_value: bool,
    document_text: str,
) -> str | None:
    """
    Find explicit evidence for compliance Boolean fields.

    Supported fields:

    - requires_approved_purchase_order
    - quantity_must_match
    - value_must_match
    - requires_prior_approval_for_exception

    Only actual source lines are returned.

    The function does not:

    - Generate artificial source quotes.
    - Infer False from missing evidence.
    - Infer True from general business knowledge.
    - Treat unrelated policy statements as evidence.

    Current implementation uses conservative positive
    evidence matching for explicitly stated requirements.

    Explicit negative evidence requires separate rules.
    """

    # --------------------------------------------------
    # 3.1 Validate input
    # --------------------------------------------------

    if not isinstance(field_value, bool):
        return None

    if not isinstance(document_text, str):
        return None

    if not document_text.strip():
        return None

    # --------------------------------------------------
    # 3.2 Conservative positive evidence matching
    # --------------------------------------------------

    if field_value is not True:
        return None

    # --------------------------------------------------
    # 3.3 Define field-specific source patterns
    # --------------------------------------------------

    patterns = {
        "requires_approved_purchase_order": (
            r"invoice\s+must\s+reference\s+"
            r"an?\s+approved\s+purchase\s+order"
        ),

        "quantity_must_match": (
            r"invoice\s+quantity\s+must\s+match\s+"
            r"the\s+approved\s+purchase\s+order"
        ),

        "value_must_match": (
            r"invoice\s+value\s+must\s+match\s+"
            r"the\s+approved\s+purchase\s+order"
        ),

        "requires_prior_approval_for_exception": (
            r"any\s+price\s+or\s+value\s+exception\s+"
            r"requires\s+prior\s+approval"
        ),
    }

    pattern = patterns.get(field_name)

    if not pattern:
        return None

    # --------------------------------------------------
    # 3.4 Search actual source document lines
    # --------------------------------------------------

    for line in document_text.splitlines():

        source_line = line.strip()

        if not source_line:
            continue

        normalized_line = re.sub(
            r"\s+",
            " ",
            source_line,
        )

        # Require the complete source statement to match.
        # This prevents matching unrelated statements that
        # merely contain some of the same keywords.

        if re.fullmatch(
            pattern + r"[.!]?",
            normalized_line,
            flags=re.IGNORECASE,
        ):

            # Return the original source line, not the
            # normalized or generated representation.

            return source_line

    # --------------------------------------------------
    # 3.5 No explicitly supported evidence found
    # --------------------------------------------------

    return None


# ==================================================
# 4. STRUCTURED EXTRACTION ORCHESTRATOR
# ==================================================

class StructuredExtractionOrchestrator:
    """Reusable structured extraction coordinator."""

    PLACEHOLDER_VALUES = {
        "not provided",
        "not available",
        "unknown",
        "n/a",
        "na",
        "null",
        "none",
        "policy description or relevant rule text",
        "insert description here",
        "description not available",
    }

    # --------------------------------------------------
    # 4.1 Initialize orchestrator dependencies
    # --------------------------------------------------

    def __init__(
        self,
        extraction_service: StructuredExtractionService,
        validation_service: FieldValidationService,
        evidence_service: EvidenceService,
        schema_selector: Callable[[str], Any] = get_schema,
        validation_adapter: ValidationAdapter | None = None,
        evidence_resolver: EvidenceResolver | None = None,
        traceability_service: Any = SourceTraceabilityService,
    ) -> None:

        if extraction_service is None:
            raise ValueError(
                "extraction_service must not be None."
            )

        if validation_service is None:
            raise ValueError(
                "validation_service must not be None."
            )

        if evidence_service is None:
            raise ValueError(
                "evidence_service must not be None."
            )

        if not callable(schema_selector):
            raise TypeError(
                "schema_selector must be callable."
            )

        if traceability_service is None:
            raise ValueError(
                "traceability_service must not be None."
            )

        self.extraction_service = extraction_service

        self.validation_service = validation_service

        self.evidence_service = evidence_service

        self.schema_selector = schema_selector

        self.traceability_service = traceability_service

        self.validation_adapter = (
            validation_adapter
            or self._default_validation_adapter
        )

        # Keep track of whether the built-in resolver
        # is being used.
        #
        # Custom resolvers retain their original
        # two-argument interface.

        self._uses_default_evidence_resolver = (
            evidence_resolver is None
        )

        self.evidence_resolver = (
            evidence_resolver
            or self._default_evidence_resolver
        )

    # --------------------------------------------------
    # 4.2 Normalize document type
    # --------------------------------------------------

    @staticmethod
    def normalize_document_type(
        document_type: str,
    ) -> str:

        return normalize_document_type(
            document_type
        )

    # --------------------------------------------------
    # 4.3 Default validation adapter
    # --------------------------------------------------

    def _default_validation_adapter(
        self,
        extracted_result: dict[str, Any],
        document_text: str,
    ) -> dict[str, Any]:
        """
        Adapt FieldValidationService.validate()
        to the extraction envelope.
        """

        document_type = extracted_result[
            "document_type"
        ]

        extracted_fields = extracted_result.get(
            "fields",
            {},
        )

        validation_result = (
            self.validation_service.validate(
                document_type=document_type,
                extracted_fields=extracted_fields,
            )
        )

        final_result = dict(extracted_result)

        final_result["fields"] = (
            validation_result["fields"]
        )

        final_result["field_status"] = (
            validation_result["field_status"]
        )

        final_result["validation_status"] = (
            validation_result["validation_status"]
        )

        final_result["missing_required_fields"] = (
            validation_result["missing_required_fields"]
        )

        final_result["validation_errors"] = (
            validation_result["validation_errors"]
        )

        return final_result

    # --------------------------------------------------
    # 4.4 Detect generic placeholder values
    # --------------------------------------------------

    @classmethod
    def _is_placeholder(
        cls,
        value: Any,
    ) -> bool:

        if not isinstance(value, str):
            return False

        normalized = " ".join(
            value.casefold().split()
        )

        return normalized in cls.PLACEHOLDER_VALUES

    # --------------------------------------------------
    # 4.5 Normalize text for value matching
    # --------------------------------------------------

    @staticmethod
    def _normalize_for_matching(
        value: Any,
    ) -> str:
        """
        Normalize formatting for conservative
        source value matching.
        """

        text = str(value).casefold().strip()

        # Remove common thousands separators only
        # when between digits.

        text = re.sub(
            r"(?<=\d),(?=\d{3}(?:\D|$))",
            "",
            text,
        )

        # Ignore whitespace and punctuation while
        # retaining letters and digits.

        return re.sub(
            r"[^a-z0-9]",
            "",
            text,
        )

    # --------------------------------------------------
    # 4.6 Normalize whitespace for chunk matching
    # --------------------------------------------------

    @staticmethod
    def _normalize_chunk_whitespace(
        value: str,
    ) -> str:
        """
        Normalize whitespace without removing meaningful
        punctuation, letters, or numeric values.

        This accommodates differences between cleaned
        document text and retrieval chunk text.
        """

        if not isinstance(value, str):
            return ""

        return re.sub(
            r"\s+",
            " ",
            value,
        ).strip()

    # --------------------------------------------------
    # 4.7 Verify that a source quote belongs to a chunk
    # --------------------------------------------------

    @classmethod
    def _quote_matches_chunk(
        cls,
        source_quote: str,
        chunk_text: str,
    ) -> bool:
        """
        Verify that a source quote occurs in a traced chunk.

        Exact matching is attempted first.

        If exact matching fails, whitespace normalization
        is applied to accommodate newline and spacing
        differences.

        The original source quote is never modified.
        """

        if not isinstance(source_quote, str):
            return False

        if not isinstance(chunk_text, str):
            return False

        if not source_quote.strip():
            return False

        if not chunk_text.strip():
            return False

        # First attempt exact matching.

        if source_quote in chunk_text:
            return True

        # Fallback: normalize whitespace only.

        normalized_quote = (
            cls._normalize_chunk_whitespace(
                source_quote
            )
        )

        normalized_chunk = (
            cls._normalize_chunk_whitespace(
                chunk_text
            )
        )

        if not normalized_quote:
            return False

        return normalized_quote in normalized_chunk

    # --------------------------------------------------
    # 4.8 Generate comparable date representations
    # --------------------------------------------------

    @staticmethod
    def _date_variants(
        value: Any,
    ) -> set[str]:
        """
        Return comparable representations for common
        date formats.
        """

        if not isinstance(value, str):
            return set()

        value = value.strip()

        parsed: date | None = None

        formats = (
            "%Y-%m-%d",
            "%d-%m-%Y",
            "%d/%m/%Y",
            "%Y/%m/%d",
            "%d %b %Y",
            "%d %B %Y",
            "%b %d, %Y",
            "%B %d, %Y",
        )

        for fmt in formats:

            try:

                parsed = datetime.strptime(
                    value,
                    fmt,
                ).date()

                break

            except ValueError:
                continue

        if parsed is None:
            return set()

        return {
            parsed.strftime("%Y%m%d"),
            parsed.strftime("%d%m%Y"),
            parsed.strftime("%d%b%Y").casefold(),
            parsed.strftime("%d%B%Y").casefold(),
            parsed.strftime("%b%d%Y").casefold(),
            parsed.strftime("%B%d%Y").casefold(),
        }

    # --------------------------------------------------
    # 4.9 Match ordinary values to source lines
    # --------------------------------------------------

    @classmethod
    def _value_matches_line(
        cls,
        value: Any,
        line: str,
    ) -> bool:
        """
        Return True only when a recognizable value
        occurs in a source line.

        Boolean fields are handled separately by
        find_compliance_boolean_evidence().
        """

        if value is None or isinstance(value, bool):
            return False

        if cls._is_placeholder(value):
            return False

        raw_value = str(value).strip()

        if not raw_value:
            return False

        # Explicitly compare ISO dates with dates
        # written in the source.

        if (
            isinstance(value, str)
            and re.fullmatch(
                r"\d{4}-\d{2}-\d{2}",
                value.strip(),
            )
        ):

            if _date_matches_line(value, line):
                return True

        normalized_value = (
            cls._normalize_for_matching(
                raw_value
            )
        )

        normalized_line = (
            cls._normalize_for_matching(
                line
            )
        )

        if not normalized_value or not normalized_line:
            return False

        # Numeric values need digit boundaries to
        # avoid matching 100 in 1000.

        if normalized_value.isdigit():

            return (
                re.search(
                    rf"(?<!\d)"
                    rf"{re.escape(normalized_value)}"
                    rf"(?!\d)",
                    normalized_line,
                )
                is not None
            )

        if normalized_value in normalized_line:
            return True

        # Retain support for other recognized
        # date representations.

        date_variants = cls._date_variants(
            raw_value
        )

        if date_variants:

            normalized_date_line = (
                cls._normalize_for_matching(
                    line
                )
            )

            return any(
                variant in normalized_date_line
                for variant in date_variants
            )

        return False

    # ==================================================
    # 5. DEFAULT EVIDENCE RESOLVER
    # ==================================================

    @classmethod
    def _default_evidence_resolver(
        cls,
        document_text: str,
        extracted_result: dict[str, Any],
        traced_chunks: list[dict[str, Any]] | None = None,
    ) -> Mapping[str, Any]:
        """
        Match extracted values to actual source lines.

        Supported evidence matching:

        1. Textual values.
        2. Numeric values.
        3. Dates.
        4. Compliance Boolean requirements.

        When traced_chunks are supplied, evidence is
        attached only when the matching source line
        is found in an actual traced chunk.

        Without traced_chunks, this provides
        text-level evidence only.
        """

        # --------------------------------------------------
        # 5.1 Initialize evidence collections
        # --------------------------------------------------

        evidence_by_field: dict[
            str,
            list[dict[str, Any]],
        ] = {}

        fields = extracted_result.get(
            "fields",
            {},
        )

        source_document = extracted_result.get(
            "source_document"
        )

        document_type = extracted_result.get(
            "document_type"
        )

        if not isinstance(fields, Mapping):
            return evidence_by_field

        # --------------------------------------------------
        # 5.2 Prepare actual source document lines
        # --------------------------------------------------

        source_lines = [
            line.strip()
            for line in document_text.splitlines()
            if line.strip()
        ]

        if not source_lines and document_text.strip():

            source_lines = [
                document_text.strip()
            ]

        # --------------------------------------------------
        # 5.3 Resolve evidence for every extracted field
        # --------------------------------------------------

        for field_name, field_value in fields.items():

            evidence_by_field[field_name] = []

            # ----------------------------------------------
            # A. Skip missing and placeholder values
            # ----------------------------------------------

            if (
                field_value is None
                or cls._is_placeholder(field_value)
            ):

                continue

            # ----------------------------------------------
            # B. Resolve Boolean compliance evidence
            # ----------------------------------------------

            if isinstance(field_value, bool):

                # Boolean-specific rules currently apply
                # only to compliance documents.

                if document_type != "compliance":
                    continue

                source_quote = (
                    find_compliance_boolean_evidence(
                        field_name=field_name,
                        field_value=field_value,
                        document_text=document_text,
                    )
                )

                if source_quote is None:

                    # Preserve an empty evidence collection
                    # when no explicit source statement
                    # supports the Boolean value.

                    continue

                candidate_lines = [
                    source_quote
                ]

            # ----------------------------------------------
            # C. Resolve ordinary text, numeric and dates
            # ----------------------------------------------

            else:

                candidate_lines = [
                    line
                    for line in source_lines
                    if cls._value_matches_line(
                        field_value,
                        line,
                    )
                ]

            # ----------------------------------------------
            # D. Construct evidence records
            # ----------------------------------------------

            for line in candidate_lines:

                # ------------------------------------------
                # D.1 Text-only fallback for existing callers
                # ------------------------------------------

                if traced_chunks is None:

                    evidence_by_field[field_name].append(
                        {
                            "source_document": (
                                source_document
                            ),

                            "page_number": None,

                            "chunk_id": None,

                            "source_quote": line,
                        }
                    )

                    break

                # ------------------------------------------
                # D.2 Match against actual traced chunks
                # ------------------------------------------

                for chunk in traced_chunks:

                    if not isinstance(chunk, dict):
                        continue

                    chunk_text = chunk.get(
                        "text"
                    )

                    if not isinstance(chunk_text, str):
                        continue

                    # The source quote must occur in the
                    # actual traced chunk.
                    #
                    # Whitespace normalization is allowed,
                    # but meaningful content is preserved.

                    if not cls._quote_matches_chunk(
                        source_quote=line,
                        chunk_text=chunk_text,
                    ):

                        continue

                    # --------------------------------------
                    # D.3 Retrieve actual source location
                    # --------------------------------------

                    source_location = chunk.get(
                        "source_location"
                    )

                    if not isinstance(
                        source_location,
                        dict,
                    ):

                        source_location = {}

                    page_number = source_location.get(
                        "page",
                        chunk.get(
                            "page_number",
                            chunk.get("page"),
                        ),
                    )

                    # --------------------------------------
                    # D.4 Build traceable evidence record
                    # --------------------------------------

                    evidence_record = {
                        "source_document": (
                            source_document
                        ),

                        "page_number": (
                            page_number
                        ),

                        "chunk_id": (
                            chunk.get("chunk_id")
                        ),

                        "source_quote": line,

                        "document_id": chunk.get(
                            "document_id",
                            extracted_result.get(
                                "document_id"
                            ),
                        ),

                        "vector_id": (
                            chunk.get("vector_id")
                        ),

                        "evidence_id": (
                            chunk.get("evidence_id")
                        ),

                        "source_location": (
                            source_location or None
                        ),
                    }

                    # --------------------------------------
                    # D.5 Attach evidence to the field
                    # --------------------------------------

                    evidence_by_field[field_name].append(
                        evidence_record
                    )

                    break

                # Stop after finding the first supported
                # source line in an actual traced chunk.

                if evidence_by_field[field_name]:
                    break

        return evidence_by_field

    # ==================================================
    # 6. INPUT VALIDATION
    # ==================================================

    # --------------------------------------------------
    # 6.1 Validate document text
    # --------------------------------------------------

    @staticmethod
    def _validate_document_text(
        document_text: str,
    ) -> str:

        if not isinstance(document_text, str):

            raise TypeError(
                "document_text must be a string."
            )

        document_text = document_text.strip()

        if not document_text:

            raise ValueError(
                "document_text must not be empty."
            )

        return document_text

    # --------------------------------------------------
    # 6.2 Validate source document name
    # --------------------------------------------------

    @staticmethod
    def _validate_source_document(
        source_document: str,
    ) -> str:

        if not isinstance(source_document, str):

            raise TypeError(
                "source_document must be a string."
            )

        source_document = source_document.strip()

        if not source_document:

            raise ValueError(
                "source_document must not be empty."
            )

        return source_document

    # ==================================================
    # 7. MAIN STRUCTURED EXTRACTION WORKFLOW
    # ==================================================

    def extract(
        self,
        document_text: str,
        document_type: str,
        source_document: str,
        chunks: list[dict[str, Any]] | None = None,
        document_id: str | None = None,
        document_metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Execute the complete structured extraction pipeline.

        Workflow:

        1. Validate inputs.
        2. Normalize document type.
        3. Select document schema.
        4. Perform LLM-based extraction.
        5. Validate extracted fields.
        6. Attach Week 2 source traceability.
        7. Resolve ordinary and Boolean evidence.
        8. Verify and attach evidence.
        9. Return final extraction result.
        """

        # --------------------------------------------------
        # 7.1 Validate document text and source document
        # --------------------------------------------------

        document_text = self._validate_document_text(
            document_text
        )

        source_document = self._validate_source_document(
            source_document
        )

        # --------------------------------------------------
        # 7.2 Normalize document type
        # --------------------------------------------------

        normalized_document_type = (
            self.normalize_document_type(
                document_type
            )
        )

        # --------------------------------------------------
        # 7.3 Select document-specific schema
        # --------------------------------------------------

        schema_model = self.schema_selector(
            normalized_document_type
        )

        if schema_model is None:

            raise ValueError(
                "Schema not found for document type: "
                f"{normalized_document_type}"
            )

        # --------------------------------------------------
        # 7.4 Perform schema-based extraction
        # --------------------------------------------------

        extracted_result = (
            self.extraction_service.extract(
                document_text=document_text,
                document_type=normalized_document_type,
                source_document=source_document,
                schema_model=schema_model,
            )
        )

        if not isinstance(extracted_result, dict):

            raise TypeError(
                "StructuredExtractionService.extract() "
                "must return a dictionary."
            )

        extracted_result.setdefault(
            "source_document",
            source_document,
        )

        # --------------------------------------------------
        # 7.5 Handle extraction failure
        # --------------------------------------------------

        if (
            extracted_result.get("extraction_status")
            == "failed"
        ):

            extracted_result.setdefault(
                "validation_status",
                "not_run",
            )

            extracted_result.setdefault(
                "evidence_warnings",
                [
                    "Evidence attachment was not performed "
                    "because extraction failed."
                ],
            )

            return extracted_result

        # --------------------------------------------------
        # 7.6 Validate extracted fields
        # --------------------------------------------------

        validated_result = self.validation_adapter(
            extracted_result,
            document_text,
        )

        if not isinstance(validated_result, dict):

            raise TypeError(
                "validation_adapter must return "
                "a dictionary."
            )

        # ==================================================
        # 8. WEEK 2 SOURCE TRACEABILITY
        # ==================================================

        traced_chunks = None

        if chunks is not None:

            # ----------------------------------------------
            # 8.1 Validate supplied chunks
            # ----------------------------------------------

            if not isinstance(chunks, list):

                raise TypeError(
                    "chunks must be a list."
                )

            # ----------------------------------------------
            # 8.2 Validate document identifier
            # ----------------------------------------------

            if (
                not isinstance(document_id, str)
                or not document_id.strip()
            ):

                raise ValueError(
                    "document_id is required "
                    "when chunks are supplied."
                )

            # ----------------------------------------------
            # 8.3 Validate document metadata
            # ----------------------------------------------

            if not isinstance(
                document_metadata,
                Mapping,
            ):

                raise TypeError(
                    "document_metadata must be supplied "
                    "as a mapping when chunks are supplied."
                )

            # ----------------------------------------------
            # 8.4 Attach Week 2 source traceability
            # ----------------------------------------------

            traced_chunks = (
                self.traceability_service.attach_traceability(
                    chunks=chunks,
                    document_id=document_id,
                    filename=source_document,
                    document_metadata=dict(
                        document_metadata
                    ),
                )
            )

            if not isinstance(traced_chunks, list):

                raise TypeError(
                    "SourceTraceabilityService."
                    "attach_traceability() "
                    "must return a list of traced chunks."
                )

            # ----------------------------------------------
            # 8.5 Preserve document-level traceability
            # ----------------------------------------------

            validated_result["document_id"] = (
                document_id
            )

            validated_result["traceability_status"] = (
                "attached"
            )

            validated_result["traced_passage_count"] = (
                len(traced_chunks)
            )

        else:

            # ----------------------------------------------
            # 8.6 Preserve backward-compatible text-only mode
            # ----------------------------------------------

            validated_result["traceability_status"] = (
                "text_only_no_chunks_supplied"
            )

        # ==================================================
        # 9. RESOLVE FIELD-LEVEL EVIDENCE
        # ==================================================

        if self._uses_default_evidence_resolver:

            # ----------------------------------------------
            # 9.1 Built-in evidence resolver
            # ----------------------------------------------

            evidence_by_field = (
                self._default_evidence_resolver(
                    document_text,
                    validated_result,
                    traced_chunks=traced_chunks,
                )
            )

        else:

            # ----------------------------------------------
            # 9.2 Preserve custom resolver interface
            # ----------------------------------------------

            evidence_by_field = self.evidence_resolver(
                document_text,
                validated_result,
            )

        if not isinstance(
            evidence_by_field,
            Mapping,
        ):

            raise TypeError(
                "evidence_resolver must return "
                "a mapping."
            )

        # ==================================================
        # 10. VERIFY AND ATTACH EVIDENCE
        # ==================================================

        final_result = (
            self.evidence_service.attach_evidence(
                extraction_result=validated_result,
                evidence_by_field=dict(
                    evidence_by_field
                ),
                document_text=document_text,
            )
        )

        if not isinstance(final_result, dict):

            raise TypeError(
                "EvidenceService.attach_evidence() "
                "must return a dictionary."
            )

        # ==================================================
        # 11. RETURN FINAL STRUCTURED EXTRACTION RESULT
        # ==================================================

        return final_result