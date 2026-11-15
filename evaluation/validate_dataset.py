import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

DATASET = (
    ROOT
    / "evaluation"
    / "datasets"
    / "baseline_questions.jsonl"
)

SAMPLE_DATA_DIR = ROOT / "sample_data"


REQUIRED_FIELDS = {
    "id",
    "category",
    "question",
    "expected_answer",
    "expected_evidence",
    "source_documents",
}


def load_dataset():
    if not DATASET.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATASET}"
        )

    records = []

    with DATASET.open(
        "r",
        encoding="utf-8-sig"
    ) as file:

        for line_number, line in enumerate(file, start=1):

            if not line.strip():
                continue

            try:
                record = json.loads(line)

            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON at line {line_number}: {exc}"
                ) from exc

            if not isinstance(record, dict):
                raise ValueError(
                    f"Line {line_number} must contain a JSON object."
                )

            missing = REQUIRED_FIELDS - record.keys()

            if missing:
                raise ValueError(
                    f"Missing fields at line {line_number}: "
                    f"{sorted(missing)}"
                )

            for field in (
                "id",
                "category",
                "question",
                "expected_answer",
                "expected_evidence",
            ):
                if not isinstance(record[field], str):
                    raise ValueError(
                        f"Field '{field}' must be a string "
                        f"at line {line_number}."
                    )

                if not record[field].strip():
                    raise ValueError(
                        f"Field '{field}' cannot be empty "
                        f"at line {line_number}."
                    )

            if not isinstance(record["source_documents"], list):
                raise ValueError(
                    f"source_documents must be a list "
                    f"at line {line_number}."
                )

            if not record["source_documents"]:
                raise ValueError(
                    f"source_documents cannot be empty "
                    f"at line {line_number}."
                )

            records.append(record)

    return records


def validate_unique_ids(records):
    ids = [record["id"] for record in records]

    if len(ids) != len(set(ids)):
        raise ValueError(
            "Duplicate evaluation question IDs found."
        )


def validate_source_documents(records):
    missing_documents = []

    for record in records:

        for filename in record["source_documents"]:

            if not isinstance(filename, str) or not filename.strip():
                raise ValueError(
                    f"Invalid source document reference "
                    f"in question {record['id']}."
                )

            matches = list(
                SAMPLE_DATA_DIR.rglob(filename)
            )

            if not matches:
                missing_documents.append(
                    f"{record['id']}: {filename}"
                )

    if missing_documents:
        raise FileNotFoundError(
            "Referenced source documents not found:\n"
            + "\n".join(missing_documents)
        )


def main():
    print()
    print("BASELINE DATASET VALIDATION")
    print("---------------------------")

    records = load_dataset()

    validate_unique_ids(records)

    validate_source_documents(records)

    categories = sorted(
        {record["category"] for record in records}
    )

    print(f"Total questions: {len(records)}")
    print(f"Unique IDs: {len({r['id'] for r in records})}")
    print(f"Categories: {categories}")
    print("Source document validation: PASSED")
    print("Validation: PASSED")


if __name__ == "__main__":
    main()
