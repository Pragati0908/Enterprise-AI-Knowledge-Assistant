
import re
from collections import Counter
from pathlib import Path


class DocumentMetadataService:
    """
    Extract document-level metadata from already-extracted text.

    Supports:
    1. Day 2: Metadata extraction from an existing physical file.
    2. Day 5: Metadata extraction from already-extracted text.

    This service does not:
    - Modify existing document parsers.
    - Generate or modify chunks.
    - Write to SQLite.
    - Modify FAISS or metadata.json.
    """

    STOPWORDS = {
        "about", "after", "again", "against", "also", "among",
        "and", "are", "been", "before", "being", "between",
        "both", "but", "can", "could", "document", "each",
        "for", "from", "further", "have", "here", "into",
        "its", "more", "most", "must", "other", "our",
        "shall", "should", "such", "than", "that", "the",
        "their", "them", "then", "there", "these", "they",
        "this", "those", "through", "under", "upon", "was",
        "were", "which", "will", "with", "within", "would",
        "your"
    }

    DOCUMENT_TYPE_RULES = [
        (
            "compliance_policy",
            ("compliance policy", "company policy", "policy document")
        ),
        (
            "invoice",
            ("invoice", "tax invoice", "bill to")
        ),
        (
            "purchase_order",
            ("purchase order", "purchase_order", "po number")
        ),
        (
            "contract",
            ("agreement", "contract", "terms and conditions")
        ),
        (
            "report",
            ("annual report", "management report", "analysis report")
        ),
    ]

    DATE_PATTERN = re.compile(
        r"\b(?:"
        r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}"
        r"|"
        r"\d{1,2}\s+"
        r"(?:January|February|March|April|May|June|July|"
        r"August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
        r"\s+\d{4}"
        r"|"
        r"(?:January|February|March|April|May|June|July|"
        r"August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
        r"\s+\d{1,2},?\s+\d{4}"
        r")\b",
        re.IGNORECASE
    )

    VERSION_PATTERN = re.compile(
        r"\b(?:version|ver\.?|revision|rev\.?)"
        r"\s*[:#-]?\s*(\d+(?:\.\d+){0,3})\b",
        re.IGNORECASE
    )

    ORGANISATION_LABEL_PATTERN = re.compile(
        r"^\s*(?:"
        r"organisation|organization|company|supplier|vendor|"
        r"buyer|customer|client|issued\s+by|prepared\s+by|"
        r"billed\s+by|manufacturer"
        r")\s*[:\-]\s*(.+?)\s*$",
        re.IGNORECASE | re.MULTILINE
    )

    @classmethod
    def extract_metadata(
        cls,
        file_path: str | Path,
        text: str
    ) -> dict:
        """
        Day 2 interface.

        Extract metadata from an existing physical document.

        The original API and file validation are preserved.
        """

        path = Path(file_path)

        if not path.exists() or not path.is_file():
            raise FileNotFoundError(
                f"Document not found: {path}"
            )

        return cls._extract_metadata_from_text(
            filename=path.name,
            text=text,
        )

    @classmethod
    def extract_metadata_from_text(
        cls,
        filename: str,
        text: str,
        known_metadata: dict | None = None,
    ) -> dict:
        """
        Day 5 interface.

        Extract metadata from already-extracted document text.

        A physical file is not required.

        known_metadata allows previously verified metadata
        to be incorporated into the extracted metadata.
        """

        if not isinstance(filename, str) or not filename.strip():
            raise ValueError(
                "A valid filename must be provided."
            )

        if not isinstance(text, str):
            raise TypeError(
                "Document text must be a string."
            )

        if known_metadata is not None and not isinstance(
            known_metadata, dict
        ):
            raise TypeError(
                "known_metadata must be a dictionary or None."
            )

        metadata = cls._extract_metadata_from_text(
            filename=Path(filename).name,
            text=text,
        )

        if known_metadata:
            metadata.update(known_metadata)

        return metadata

    @classmethod
    def _extract_metadata_from_text(
        cls,
        filename: str,
        text: str,
    ) -> dict:
        """
        Shared metadata extraction logic.

        Used by both Day 2 and Day 5 interfaces.
        """

        if not isinstance(text, str):
            raise TypeError(
                "Document text must be a string."
            )

        cleaned_text = text.strip()

        if not cleaned_text:
            raise ValueError(
                "Cannot extract metadata from empty text."
            )

        document_type = cls._extract_document_type(
            filename,
            cleaned_text
        )

        dates = cls._extract_dates(cleaned_text)

        organisations = cls._extract_organisations(
            cleaned_text
        )

        version = cls._extract_version(cleaned_text)

        keywords = cls._extract_keywords(cleaned_text)

        return {
            "filename": filename,
            "file_extension": Path(filename).suffix.lower(),
            "document_type": document_type,
            "document_date": cls._extract_document_date(
                cleaned_text
            ),
            "dates_found": dates,
            "organisations": organisations,
            "version": version,
            "keywords": keywords,
            "metadata_status": "extracted"
        }

    @classmethod
    def _extract_document_type(
        cls,
        filename: str,
        text: str
    ) -> str:
        """
        Classify documents using filename and text indicators.
        """

        combined_text = (
            filename + " " + text[:10000]
        ).lower()

        for document_type, indicators in cls.DOCUMENT_TYPE_RULES:
            if any(
                indicator in combined_text
                for indicator in indicators
            ):
                return document_type

        extension = Path(filename).suffix.lower()

        extension_types = {
            ".pptx": "presentation",
            ".xlsx": "spreadsheet"
        }

        return extension_types.get(
            extension,
            "unknown"
        )

    @classmethod
    def _extract_dates(cls, text: str) -> list:
        """
        Return unique date strings found in the text.

        Dates retain their original written format.
        """

        matches = cls.DATE_PATTERN.findall(text)

        unique_dates = []
        seen = set()

        for value in matches:
            normalized = value.strip().lower()

            if normalized not in seen:
                seen.add(normalized)
                unique_dates.append(value.strip())

        return unique_dates

    @classmethod
    def _extract_document_date(
        cls,
        text: str
    ) -> str | None:
        """
        Extract a date only when it appears beside
        a recognised document-date label.
        """

        labelled_pattern = re.compile(
            r"^\s*(?:document\s+date|invoice\s+date|"
            r"issue\s+date|issued\s+on|created\s+on|"
            r"effective\s+date|date)\s*[:\-]\s*(.*?)\s*$",
            re.IGNORECASE | re.MULTILINE
        )

        match = labelled_pattern.search(text)

        if not match:
            return None

        date_match = cls.DATE_PATTERN.search(
            match.group(1)
        )

        if date_match:
            return date_match.group(0).strip()

        return None

    @classmethod
    def _extract_organisations(
        cls,
        text: str
    ) -> list:
        """
        Extract organisation names from explicitly labelled lines.
        """

        matches = cls.ORGANISATION_LABEL_PATTERN.findall(text)

        organisations = []
        seen = set()

        for value in matches:
            name = value.strip().strip(" ,;.")

            if not name:
                continue

            key = name.casefold()

            if key not in seen:
                seen.add(key)
                organisations.append(name)

        return organisations

    @classmethod
    def _extract_version(
        cls,
        text: str
    ) -> str | None:
        """
        Extract a labelled document version or revision.
        """

        match = cls.VERSION_PATTERN.search(text)

        if match:
            return match.group(1)

        return None

    @classmethod
    def _extract_keywords(
        cls,
        text: str,
        limit: int = 10
    ) -> list:
        """
        Return frequently occurring meaningful words.

        This is a lightweight baseline keyword extractor,
        not an AI-generated summary.
        """

        words = re.findall(
            r"\b[a-zA-Z][a-zA-Z0-9_-]{2,}\b",
            text.lower()
        )

        filtered_words = [
            word for word in words
            if word not in cls.STOPWORDS
        ]

        counts = Counter(filtered_words)

        return [
            word
            for word, count in counts.most_common(limit)
        ]
