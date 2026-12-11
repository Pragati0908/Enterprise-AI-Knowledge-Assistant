
import json
from pathlib import Path

from app.schemas.document_extraction.schema_registry import (
    SCHEMA_REGISTRY,
)


# Repository root:
# C:\Projects\Enterprise-AI-Knowledge-Assistant
PROJECT_ROOT = Path(__file__).resolve().parents[2]


OUTPUT_DIR = (
    PROJECT_ROOT
    / "evaluation"
    / "datasets"
    / "week5"
    / "schemas"
)


OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


for document_type, schema_model in SCHEMA_REGISTRY.items():

    schema_json = schema_model.model_json_schema()

    output_path = (
        OUTPUT_DIR
        / f"{document_type}_v1.json"
    )

    output_path.write_text(
        json.dumps(
            schema_json,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(
        f"Generated schema: {output_path}"
    )


print(
    "\nWEEK 5 SCHEMA GENERATION: COMPLETED"
)
