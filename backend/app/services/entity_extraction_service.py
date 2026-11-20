
import re


class EntityExtractionService:
    """
    Extract common business entities from document text.

    This is an initial rule-based implementation.
    It does not replace the existing document parser.

    Every extracted entity includes:
    - entity_type
    - entity_value
    - document_id
    - start_index
    - end_index

    Character offsets refer to the original input text.
    """

    PATTERNS = {
        "EMAIL": (
            r"\b[A-Za-z0-9._%+-]+@"
            r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
        ),
        "DOCUMENT_ID": (
            r"\b(?:INV|PO|CT|CP)-\d+\b"
        ),
        "MONEY": (
            r"\bINR\s*[\d,]+(?:\.\d{1,2})?\b"
        ),
        "QUANTITY": (
            r"\b\d+\s+units?\b"
        ),
        "DATE": (
            r"\b\d{1,2}\s+"
            r"(?:January|February|March|April|May|June|July|August|"
            r"September|October|November|December)"
            r"\s+\d{4}\b"
        ),
    }

    ORGANISATION_PATTERN = re.compile(
        r"^\s*(?:Supplier|Vendor|Buyer|Customer|"
        r"Organisation|Organization|Company|Client)"
        r"\s*:\s*(.*?)\s*$",
        re.IGNORECASE | re.MULTILINE
    )

    REFERENCE_LABEL_PATTERN = re.compile(
        r"(?:purchase\s+order\s+reference|"
        r"po\s+reference|reference\s+id|"
        r"reference|related\s+document)",
        re.IGNORECASE
    )

    @classmethod
    def extract_entities(
        cls,
        text: str,
        document_id: str | None = None
    ) -> list[dict]:
        """
        Extract entities from document text.

        Args:
            text: Extracted document text.
            document_id: Existing ID associated with the document.

        Returns:
            A list of entity dictionaries.
        """

        if not text:
            return []

        if not isinstance(text, str):
            raise TypeError("Document text must be a string.")

        entities = []

        # Extract standard pattern-based entities.
        for entity_type, pattern in cls.PATTERNS.items():

            for match in re.finditer(
                pattern,
                text,
                re.IGNORECASE
            ):
                detected_type = entity_type

                # A PO number used as a reference inside another
                # document is a REFERENCE_ID, not its DOCUMENT_ID.
                if entity_type == "DOCUMENT_ID":
                    line_start = text.rfind(
                        "\n",
                        0,
                        match.start()
                    ) + 1

                    preceding_text = text[
                        line_start:match.start()
                    ]

                    if cls.REFERENCE_LABEL_PATTERN.search(
                        preceding_text
                    ):
                        detected_type = "REFERENCE_ID"

                entities.append(
                    cls._build_entity(
                        entity_type=detected_type,
                        entity_value=match.group(0),
                        document_id=document_id,
                        start_index=match.start(),
                        end_index=match.end()
                    )
                )

        # Extract organisation names from labelled lines.
        for match in cls.ORGANISATION_PATTERN.finditer(text):

            organisation = match.group(1).strip()

            if not organisation:
                continue

            # Find the exact organisation text in the original input.
            value_start = match.start(1)

            leading_spaces = len(match.group(1)) - len(
                match.group(1).lstrip()
            )

            trailing_spaces = len(match.group(1)) - len(
                match.group(1).rstrip()
            )

            start_index = value_start + leading_spaces
            end_index = match.end(1) - trailing_spaces

            entities.append(
                cls._build_entity(
                    entity_type="ORGANISATION",
                    entity_value=organisation,
                    document_id=document_id,
                    start_index=start_index,
                    end_index=end_index
                )
            )

        # Keep the result in document order.
        entities.sort(
            key=lambda entity: (
                entity["start_index"],
                entity["end_index"],
                entity["entity_type"]
            )
        )

        return entities

    @staticmethod
    def _build_entity(
        entity_type: str,
        entity_value: str,
        document_id: str | None,
        start_index: int,
        end_index: int
    ) -> dict:
        """
        Build a consistently structured entity record.
        """

        return {
            "entity_type": entity_type,
            "entity_value": entity_value,
            "document_id": document_id,
            "start_index": start_index,
            "end_index": end_index
        }
