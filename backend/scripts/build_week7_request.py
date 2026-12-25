"""Build Week 7 risk requests from Week 5/6 artifacts."""

from __future__ import annotations

import argparse
import json
import sys

from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(BACKEND_ROOT),
)


from app.services.risk_detection.adapters import (
    get_path,
    snapshot_from_extraction,
    comparison_from_week6,
    mapped_evidence,
)

from app.services.risk_detection import (
    AssessmentRequest,
)


def load(path):

    return json.loads(
        path.read_text(
            encoding="utf-8-sig"
        )
    )


def build(manifest_path):

    manifest = load(manifest_path)

    base = manifest_path.parent

    def artifact(path, root):

        return get_path(
            load(base / path),
            root,
        )

    def evidence_items(items, raw):

        output = []

        for item in items:

            if "field_paths" not in item:

                # Already supplied in canonical legal
                # evidence format by the reviewer.
                output.append(item)

                continue

            row = get_path(
                raw,
                item.get("root", []),
            )

            evidence = mapped_evidence(

                row,

                document_id=item["document_id"],

                field=item["field"],

                field_paths=item["field_paths"],
            )

            output.append(
                evidence.model_dump(mode="json")
            )

        return output

    documents = []

    for spec in manifest["documents"]:

        raw = artifact(

            spec["extraction_path"],

            spec.get("root", []),
        )

        document = snapshot_from_extraction(

            raw,

            document_id=spec["document_id"],

            logical_document_id=spec.get(
                "logical_document_id"
            ),

            aliases=spec.get(
                "aliases",
                {},
            ),

            evidence=evidence_items(

                spec.get("evidence", []),

                raw,
            ),
        )

        documents.append(
            document.model_dump(mode="json")
        )

    comparisons = []

    for spec in manifest.get(
        "comparisons",
        [],
    ):

        raw = artifact(

            spec["comparison_path"],

            spec.get("root", []),
        )

        records = get_path(
            raw,
            spec["records_path"],
        )

        if not isinstance(records, list):

            raise ValueError(
                "Comparison records_path "
                "must resolve to a list"
            )

        for index, row in enumerate(records):

            comparison = comparison_from_week6(

                row,

                baseline_id=spec["baseline_id"],

                target_id=spec["target_id"],

                field_paths=spec["field_paths"],

                evidence=evidence_items(

                    spec.get(
                        "evidence_by_index",
                        {},
                    ).get(str(index), []),

                    row,
                ),
            )

            comparisons.append(
                comparison.model_dump(mode="json")
            )

    return AssessmentRequest(

        as_of_date=manifest["as_of_date"],

        documents=documents,

        links=manifest.get("links", []),

        comparisons=comparisons,
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--manifest",

        type=Path,

        required=True,
    )

    parser.add_argument(

        "--output",

        type=Path,

        required=True,
    )

    args = parser.parse_args()

    bundle = build(
        args.manifest.resolve()
    )

    args.output.parent.mkdir(

        parents=True,

        exist_ok=True,
    )

    args.output.write_text(

        bundle.model_dump_json(indent=2) + "\n",

        encoding="utf-8",
    )

    print(
        f"Built {len(bundle.documents)} documents, "
        f"{len(bundle.comparisons)} comparisons."
    )


if __name__ == "__main__":
    main()