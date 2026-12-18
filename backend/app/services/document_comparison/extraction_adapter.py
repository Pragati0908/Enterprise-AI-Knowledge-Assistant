from __future__ import annotations

from .schemas import (
    ComparableField,
    ComparisonDocument,
    DocumentIdentity,
    EvidenceReference,
    FieldState,
)

from .field_mapping import (
    canonical_field_name,
)


class ExtractionAdapter:

    @staticmethod
    def map_state(value, status):

        if isinstance(status, dict):

            status = status.get(
                "status",
                "",
            )

        status = str(
            status or ""
        ).lower()

        if status in {
            "invalid",
            "validation_failed",
        }:
            return FieldState.INVALID

        if status in {
            "uncertain",
            "conflicting",
            "unverified",
        }:
            return FieldState.UNCERTAIN

        if status == "confirmed_absent":

            if value is None:
                return FieldState.CONFIRMED_ABSENT

            return FieldState.UNCERTAIN

        if status == "missing" or value is None:
            return FieldState.MISSING

        if status in {
            "valid",
            "validated",
            "present",
            "extracted",
        }:
            return FieldState.PRESENT

        return FieldState.UNCERTAIN

    @staticmethod
    def map_evidence(records, source):

        if isinstance(records, dict):
            records = [records]

        if not isinstance(records, list):
            return []

        evidence = []

        for record in records:

            if not isinstance(record, dict):
                continue

            location = (
                record.get("source_location")
                or {}
            )

            quotation = (
                record.get("source_quote")
                or record.get("quotation")
                or record.get("quote")
                or record.get("evidence_text")
                or record.get("text")
            )

            page = record.get("page_number")

            if page is None:
                page = record.get("page")

            if page is None:
                page = location.get("page")

            start = record.get("start_index")
            end = record.get("end_index")

            offset_scope = "quotation"

            if (
                location.get("start_index") is not None
                and location.get("end_index") is not None
            ):

                start = location["start_index"]
                end = location["end_index"]

                offset_scope = "chunk"

            evidence.append(
                EvidenceReference(
                    source_document=(
                        record.get("source_document")
                        or record.get("source")
                        or location.get("source")
                        or source
                    ),
                    quotation=quotation,
                    document_id=record.get(
                        "document_id"
                    ),
                    evidence_id=record.get(
                        "evidence_id"
                    ),
                    chunk_id=record.get(
                        "chunk_id"
                    ),
                    vector_id=record.get(
                        "vector_id"
                    ),
                    page=page,
                    start_index=start,
                    end_index=end,
                    offset_scope=offset_scope,
                    verified=False,
                )
            )

        return evidence

    @classmethod
    def adapt(
        cls,
        extraction: dict,
        document_id: str,
        logical_document_id: str,
        version: int = 1,
    ):

        document_type = extraction[
            "document_type"
        ]

        source = extraction[
            "source_document"
        ]

        identity = DocumentIdentity(
            document_id=document_id,
            logical_document_id=logical_document_id,
            document_type=document_type,
            source_document=source,
            version=version,
            schema_version=str(
                extraction.get(
                    "schema_version",
                    "1.0",
                )
            ),
        )

        values = extraction.get("fields", {})

        statuses = extraction.get(
            "field_status",
            {},
        )

        evidence_map = extraction.get(
            "field_evidence",
            {},
        )

        fields = {}

        for raw_name, value in values.items():

            name = canonical_field_name(
                document_type,
                raw_name,
            )

            if name in fields:

                raise ValueError(
                    f"Conflicting field aliases: {name}"
                )

            fields[name] = ComparableField(
                value=value,
                state=cls.map_state(
                    value,
                    statuses.get(raw_name),
                ),
                evidence=cls.map_evidence(
                    evidence_map.get(raw_name, []),
                    source,
                ),
            )

        return ComparisonDocument(
            identity=identity,
            fields=fields,
        )