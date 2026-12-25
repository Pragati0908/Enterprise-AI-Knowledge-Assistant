"""Adapt existing Week 5 and Week 6 JSON results."""

from __future__ import annotations

from collections.abc import Mapping

from .schemas import (
    DocumentSnapshot,
    ComparisonChange,
    Evidence,
)


def get_path(data, path):

    """
    Resolve an explicit JSON path.

    Examples:

    []                       -> entire object
    ["fields"]               -> fields object
    ["results", 0, "fields"] -> first result fields
    """

    for key in path:

        if (
            not isinstance(key, (str, int))
            or isinstance(key, bool)
        ):
            raise ValueError(
                "JSON path keys must be strings "
                "or integer indices"
            )

        if isinstance(data, list):

            if (
                not isinstance(key, int)
                or key < 0
                or key >= len(data)
            ):
                raise ValueError(
                    f"Invalid array index {key!r} "
                    f"in {path!r}"
                )

            data = data[key]

        elif isinstance(data, Mapping):

            if key not in data:
                raise ValueError(
                    f"Missing JSON path {path!r} "
                    f"at {key!r}"
                )

            data = data[key]

        else:

            raise ValueError(
                f"Cannot resolve JSON path {path!r}"
            )

    return data


def snapshot_from_extraction(
    envelope,
    *,
    document_id,
    logical_document_id=None,
    aliases=None,
    evidence=(),
):

    """
    Convert an existing Week 5 extraction envelope
    into a canonical risk document snapshot.

    aliases maps canonical risk fields to actual
    extraction field names.
    """

    raw_fields = envelope.get("fields")

    raw_status = envelope.get("field_status")

    if (
        not isinstance(raw_fields, Mapping)
        or not isinstance(raw_status, Mapping)
    ):
        raise ValueError(
            "Expected Week 5 fields "
            "and field_status mappings"
        )

    fields = dict(raw_fields)

    status = dict(raw_status)

    for canonical, original in (
        aliases or {}
    ).items():

        if original not in raw_fields:

            raise ValueError(
                f"Configured alias {original!r} "
                "not found in fields"
            )

        fields[canonical] = raw_fields[original]

        status[canonical] = raw_status.get(
            original,
            "uncertain",
        )

    allowed = {
        "extracted",
        "missing",
        "invalid",
        "uncertain",
    }

    statuses = {

        key: (
            value
            if (
                isinstance(value, str)
                and value in allowed
            )
            else "uncertain"
        )

        for key, value in status.items()
    }

    for key in fields:

        statuses.setdefault(
            key,
            "uncertain",
        )

    return DocumentSnapshot(

        document_id=document_id,

        logical_document_id=logical_document_id,

        document_type=envelope["document_type"],

        source_document=envelope.get(
            "source_document"
        ),

        fields=fields,

        field_status=statuses,

        evidence=[
            Evidence.model_validate(item)
            for item in evidence
        ],
    )


def mapped_evidence(
    raw,
    *,
    document_id,
    field,
    field_paths,
):

    """
    Map actual upstream evidence into the Week 7 schema.

    Never invent page numbers, offsets, chunk IDs
    or verification flags.
    """

    allowed = (
        set(Evidence.model_fields)
        - {"document_id", "field"}
    )

    if set(field_paths) - allowed:

        raise ValueError(
            "Unsupported evidence mapping key"
        )

    data = {

        key: get_path(raw, path)

        for key, path in field_paths.items()
    }

    return Evidence(

        document_id=document_id,

        field=field,

        **data,
    )


def comparison_from_week6(
    raw,
    *,
    baseline_id,
    target_id,
    field_paths,
    evidence=(),
):

    """
    Convert an existing Week 6 comparison finding
    into the canonical Week 7 comparison schema.
    """

    allowed = {

        "field",
        "change_type",
        "old_value",
        "new_value",
        "review_required",
    }

    if (
        set(field_paths) - allowed
        or not {
            "field",
            "change_type",
        } <= set(field_paths)
    ):
        raise ValueError(
            "Map field and change_type; "
            "optional old/new/review_required"
        )

    mapped = {

        key: get_path(raw, path)

        for key, path in field_paths.items()
    }

    return ComparisonChange(

        baseline_id=baseline_id,

        target_id=target_id,

        evidence=[
            Evidence.model_validate(item)
            for item in evidence
        ],

        **mapped,
    )