
"""
Extraction Output Service.

Saves structured extraction results as JSON files.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class ExtractionOutputService:
    """
    Utility service for saving extraction results.
    """

    @staticmethod
    def _json_default(
        value: Any,
    ) -> Any:
        """
        Convert unsupported values to JSON-compatible data.
        """

        if hasattr(
            value,
            "model_dump",
        ):
            return value.model_dump(
                mode="json"
            )

        if isinstance(
            value,
            Path,
        ):
            return str(value)

        if hasattr(
            value,
            "isoformat",
        ):
            return value.isoformat()

        if hasattr(
            value,
            "__dict__",
        ):
            return value.__dict__

        return str(value)

    @classmethod
    def save_json(
        cls,
        output_path: str | Path,
        result: dict[str, Any],
    ) -> Path:
        """
        Save a structured extraction result to JSON.

        Parameters
        ----------
        output_path:
            Destination JSON file path.

        result:
            Extraction result envelope.

        Returns
        -------
        Path:
            Absolute path of the generated file.
        """

        if not isinstance(
            result,
            dict,
        ):
            raise TypeError(
                "result must be a dictionary."
            )

        output_path = Path(
            output_path
        )

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with output_path.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                result,
                file,
                indent=4,
                ensure_ascii=False,
                default=cls._json_default,
            )

            file.write("\n")

        return output_path.resolve()
