import json
from pathlib import Path
from typing import Any, Dict, List, Optional


class MetadataStore:
    """
    Persistent metadata store for the shared FAISS vector index.

    Design:
    - Metadata position == FAISS vector position.
    - metadata[vector_id] belongs to FAISS vector_id.
    - Vector IDs are always assigned sequentially.
    - Existing metadata is preserved when new records are added.
    """

    def __init__(self, path: str = "vector_db/metadata.json"):

        self.path = Path(path)

        if not self.path.is_absolute():

            if Path("/backend").exists():

                self.path = (
                    Path("/backend")
                    / self.path
                )

        self.metadata: List[Dict[str, Any]] = []

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        if self.path.exists():

            self.load()

    # ------------------------------------------------------------------
    # ADD
    # ------------------------------------------------------------------

    def add(self, metadata: Dict[str, Any]) -> int:
        """
        Add one metadata record.

        The vector_id is always assigned from the current metadata
        position. Any vector_id supplied by the caller is ignored so
        that metadata order cannot accidentally become inconsistent.
        """

        vector_id = len(self.metadata)

        record = dict(metadata)
        record["vector_id"] = vector_id

        self.metadata.append(record)

        return vector_id

    def add_many(self, records: List[Dict[str, Any]]) -> List[int]:
        """
        Add multiple metadata records.

        Vector IDs are assigned sequentially and always correspond
        exactly to their positions in the metadata list.
        """

        start_vector_id = len(self.metadata)
        assigned_ids: List[int] = []

        for offset, metadata in enumerate(records):
            vector_id = start_vector_id + offset

            record = dict(metadata)
            record["vector_id"] = vector_id

            self.metadata.append(record)
            assigned_ids.append(vector_id)

        return assigned_ids

    # ------------------------------------------------------------------
    # GET
    # ------------------------------------------------------------------

    def get(self, vector_id: int) -> Optional[Dict[str, Any]]:
        """
        Return metadata for a FAISS vector ID.

        Because FAISS vector IDs are positional for IndexFlatL2,
        vector_id directly maps to the metadata list position.
        """

        if vector_id < 0:
            return None

        if vector_id >= len(self.metadata):
            return None

        record = self.metadata[vector_id]

        if record.get("vector_id") != vector_id:
            raise ValueError(
                f"Metadata alignment error: "
                f"metadata position {vector_id} contains "
                f"vector_id {record.get('vector_id')}."
            )

        return record

    def get_all(self) -> List[Dict[str, Any]]:
        """Return all metadata records."""

        return self.metadata

    def get_by_document(self, filename: str) -> List[Dict[str, Any]]:
        """
        Return all metadata records belonging to a document.

        Matching is case-insensitive and compares the stored
        document filename with the supplied filename.
        """

        if not filename:
            return []

        target = Path(filename).name.strip().lower()

        return [
            record
            for record in self.metadata
            if Path(str(record.get("document", ""))).name.strip().lower()
            == target
        ]

    # ------------------------------------------------------------------
    # COUNTS / VALIDATION
    # ------------------------------------------------------------------

    def total(self) -> int:
        """Return the number of metadata records."""

        return len(self.metadata)

    def exists(self, vector_id: int) -> bool:
        """Return True if a valid metadata record exists for vector_id."""

        if vector_id < 0 or vector_id >= len(self.metadata):
            return False

        return self.metadata[vector_id].get("vector_id") == vector_id

    def validate_alignment(self) -> bool:
        """
        Verify that metadata vector IDs are sequential and positional.

        Expected:

            metadata[0]["vector_id"] == 0
            metadata[1]["vector_id"] == 1
            metadata[2]["vector_id"] == 2
            ...

        Returns True when the complete metadata list is aligned.
        Raises ValueError when an inconsistency is found.
        """

        for expected_vector_id, record in enumerate(self.metadata):
            actual_vector_id = record.get("vector_id")

            if actual_vector_id != expected_vector_id:
                raise ValueError(
                    f"Metadata alignment error at position "
                    f"{expected_vector_id}: expected vector_id "
                    f"{expected_vector_id}, found {actual_vector_id}."
                )

        return True

    # ------------------------------------------------------------------
    # CLEAR
    # ------------------------------------------------------------------

    def clear(self) -> None:
        """
        Clear the in-memory metadata.

        This does NOT delete the metadata file until save() is called.
        """

        self.metadata = []

    # ------------------------------------------------------------------
    # SAVE / LOAD
    # ------------------------------------------------------------------

    def save(self) -> None:
        """
        Persist metadata to disk.

        Alignment is validated before writing.
        """

        self.validate_alignment()

        self.path.parent.mkdir(parents=True, exist_ok=True)

        with self.path.open("w", encoding="utf-8") as file:
            json.dump(
                self.metadata,
                file,
                indent=2,
                ensure_ascii=False,
            )

    def load(self) -> None:
        """
        Load metadata from disk and validate its structure and alignment.
        """

        if not self.path.exists():
            self.metadata = []
            return

        with self.path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError(
                f"Invalid metadata file: expected a JSON list, "
                f"found {type(data).__name__}."
            )

        validated_metadata: List[Dict[str, Any]] = []

        for index, record in enumerate(data):
            if not isinstance(record, dict):
                raise ValueError(
                    f"Invalid metadata record at position {index}: "
                    f"expected an object."
                )

            if "vector_id" not in record:
                raise ValueError(
                    f"Invalid metadata record at position {index}: "
                    f"missing vector_id."
                )

            if record["vector_id"] != index:
                raise ValueError(
                    f"Metadata alignment error at position {index}: "
                    f"expected vector_id {index}, "
                    f"found {record['vector_id']}."
                )

            validated_metadata.append(record)

        self.metadata = validated_metadata

        self.validate_alignment()