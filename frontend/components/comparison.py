"""
Week 6 - Document Comparison Frontend.

Supports:
- Document version comparison
- Cross-document comparison
- Baseline-to-many comparison
- Field-level change detection
- Evidence traceability
- Business implications
- JSON and CSV exports
"""

from __future__ import annotations

import csv
import io
import json

from decimal import Decimal, InvalidOperation

import requests
import streamlit as st

from api_client import (
    get_comparison_documents,
    compare_documents,
)


# ==========================================================
# Configuration
# ==========================================================

RESULT_KEY = "week6_comparison_result"

REQUEST_KEY = "week6_comparison_request"

CATEGORIES = [
    "added",
    "removed",
    "modified",
    "unchanged",
    "contradiction",
    "uncertain",
]

MODE_LABELS = {
    "version": "Document Version Comparison",
    "cross_document": "Cross-Document Comparison",
}


# ==========================================================
# Formatting Helpers
# ==========================================================

def format_value(value):

    if value is None:
        return "Not available"

    if isinstance(value, bool):
        return "Yes" if value else "No"

    if isinstance(value, (dict, list)):
        return json.dumps(
            value,
            ensure_ascii=False,
        )

    return str(value)


def format_delta(value):

    if value is None:
        return "—"

    try:

        number = Decimal(str(value))

        if not number.is_finite():
            return str(value)

        if number > 0:
            return f"+{number:,.2f}"

        return f"{number:,.2f}"

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        return str(value)


def format_percentage(value):

    if value is None:
        return "—"

    try:

        number = Decimal(str(value))

        if not number.is_finite():
            return str(value)

        return f"{number:+.2f}%"

    except (
        InvalidOperation,
        ValueError,
        TypeError,
    ):

        return str(value)


def format_field_name(field_name):

    return str(
        field_name
    ).replace("_", " ").title()


def format_document_label(record):

    document_id = record.get(
        "document_id",
        "Unknown document",
    )

    version = record.get(
        "version",
        "Unknown",
    )

    return (
        f"{document_id} | Version {version}"
    )


# ==========================================================
# API Error Handling
# ==========================================================

def display_api_error(error):

    if isinstance(
        error,
        requests.HTTPError,
    ):

        response = error.response

        if response is not None:

            status_code = response.status_code

            if status_code in {401, 403}:

                st.error(
                    "Authentication failed or access "
                    "was denied. Please log in again."
                )

                return

            if status_code == 404:

                st.error(
                    "A selected document or extraction "
                    "file is unavailable."
                )

                return

            if status_code == 422:

                st.error(
                    "The comparison request failed "
                    "validation."
                )

                try:

                    detail = response.json().get(
                        "detail"
                    )

                    if detail:
                        st.write(detail)

                except ValueError:
                    pass

                return

            st.error(
                f"Comparison API returned "
                f"HTTP {status_code}."
            )

            return

    if isinstance(
        error,
        requests.Timeout,
    ):

        st.error(
            "The comparison request timed out."
        )

    elif isinstance(
        error,
        requests.ConnectionError,
    ):

        st.error(
            "Unable to connect to the FastAPI backend."
        )

    else:

        st.error(str(error))


# ==========================================================
# Eligible Target Selection
# ==========================================================

def get_eligible_targets(
    documents,
    baseline,
    mode,
):

    baseline_id = baseline["document_id"]

    eligible = []

    for document in documents:

        if document["document_id"] == baseline_id:
            continue

        if mode == "version":

            same_logical_document = (
                document.get("logical_document_id")
                == baseline.get("logical_document_id")
            )

            if not same_logical_document:
                continue

            try:

                newer_version = (
                    int(document["version"])
                    > int(baseline["version"])
                )

            except (
                KeyError,
                TypeError,
                ValueError,
            ):

                continue

            if not newer_version:
                continue

            # If document type is supplied by the catalog,
            # also enforce type compatibility.

            baseline_type = baseline.get(
                "document_type"
            )

            target_type = document.get(
                "document_type"
            )

            if (
                baseline_type
                and target_type
                and baseline_type != target_type
            ):

                continue

        eligible.append(document)

    return eligible


# ==========================================================
# Render Source Evidence
# ==========================================================

def render_evidence_records(
    title,
    evidence_records,
):

    st.markdown(f"**{title}**")

    if not evidence_records:

        st.caption(
            "No source evidence is available."
        )

        return

    for index, evidence in enumerate(
        evidence_records,
        start=1,
    ):

        st.markdown(
            f"Evidence {index}"
        )

        verified = evidence.get(
            "verified",
            False,
        )

        if verified:

            st.success(
                "Quotation verified against source text."
            )

        else:

            st.warning(
                "Quotation verification is incomplete."
            )

        st.write(
            "**Source document:**",
            format_value(
                evidence.get("source_document")
            ),
        )

        st.write(
            "**Document ID:**",
            format_value(
                evidence.get("document_id")
            ),
        )

        st.write(
            "**Evidence ID:**",
            format_value(
                evidence.get("evidence_id")
            ),
        )

        st.write(
            "**Chunk ID:**",
            format_value(
                evidence.get("chunk_id")
            ),
        )

        st.write(
            "**Page:**",
            format_value(
                evidence.get("page")
            ),
        )

        st.write(
            "**Vector ID:**",
            format_value(
                evidence.get("vector_id")
            ),
        )

        start = evidence.get(
            "start_index"
        )

        end = evidence.get(
            "end_index"
        )

        st.write(
            "**Start offset:**",
            format_value(start),
        )

        st.write(
            "**End offset:**",
            format_value(end),
        )

        st.write(
            "**Offset scope:**",
            format_value(
                evidence.get("offset_scope")
            ),
        )

        quotation = evidence.get(
            "quotation"
        )

        if quotation:

            st.markdown(
                "**Source quotation:**"
            )

            st.code(
                quotation,
                language=None,
            )

        else:

            st.caption(
                "No quotation was provided."
            )

        if index < len(evidence_records):
            st.divider()


# ==========================================================
# Render Field-Level Evidence
# ==========================================================

def render_change_evidence(
    change,
):

    field_name = format_field_name(
        change.get("field_name")
    )

    category = change.get(
        "category",
        "unknown",
    )

    with st.expander(
        f"{field_name} — {category.title()}",
        expanded=False,
    ):

        explanation = change.get(
            "explanation"
        )

        if explanation:

            st.write(
                "**Explanation:**",
                explanation,
            )

        st.write(
            "**Baseline field state:**",
            format_value(
                change.get("old_state")
            ),
        )

        st.write(
            "**Target field state:**",
            format_value(
                change.get("new_state")
            ),
        )

        if change.get("review_required"):

            st.warning(
                "This finding requires review."
            )

        review_reasons = change.get(
            "review_reasons",
            [],
        )

        if review_reasons:

            st.markdown(
                "**Review reasons:**"
            )

            for reason in review_reasons:

                st.write(f"- {reason}")

        left, right = st.columns(2)

        with left:

            render_evidence_records(
                title="Baseline Evidence",
                evidence_records=(
                    change.get("old_evidence")
                    or []
                ),
            )

        with right:

            render_evidence_records(
                title="Target Evidence",
                evidence_records=(
                    change.get("new_evidence")
                    or []
                ),
            )


# ==========================================================
# Render Summary Metrics
# ==========================================================

def render_summary_metrics(summary):

    row1 = st.columns(3)

    row1[0].metric(
        "Added",
        summary.get("added", 0),
    )

    row1[1].metric(
        "Removed",
        summary.get("removed", 0),
    )

    row1[2].metric(
        "Modified",
        summary.get("modified", 0),
    )

    row2 = st.columns(3)

    row2[0].metric(
        "Contradictions",
        summary.get("contradiction", 0),
    )

    row2[1].metric(
        "Unchanged",
        summary.get("unchanged", 0),
    )

    row2[2].metric(
        "Uncertain",
        summary.get("uncertain", 0),
    )


# ==========================================================
# Render Business Implications
# ==========================================================

def render_business_implications(
    implications,
):

    st.markdown(
        "### Business Implications"
    )

    if not implications:

        st.info(
            "No business implications were "
            "generated for this comparison."
        )

        return

    for implication in implications:

        description = implication.get(
            "description",
            "No description available.",
        )

        code = implication.get(
            "code",
            "UNSPECIFIED",
        )

        amount = implication.get(
            "amount"
        )

        currency = implication.get(
            "currency"
        )

        review_required = implication.get(
            "review_required",
            True,
        )

        if review_required:

            st.warning(description)

        else:

            st.info(description)

        st.caption(
            f"Implication code: {code}"
        )

        if amount is not None:

            st.write(
                "**Amount:**",
                f"{currency or ''} "
                f"{format_delta(amount)}",
            )

        related_fields = implication.get(
            "related_fields",
            [],
        )

        if related_fields:

            st.write(
                "**Related fields:**",
                ", ".join(
                    format_field_name(field)
                    for field in related_fields
                ),
            )

        st.divider()


# ==========================================================
# Build Change Table
# ==========================================================

def build_change_table(changes):

    rows = []

    for change in changes:

        rows.append(
            {
                "Field": format_field_name(
                    change.get("field_name")
                ),
                "Baseline": format_value(
                    change.get("old_value")
                ),
                "Target": format_value(
                    change.get("new_value")
                ),
                "Category": str(
                    change.get("category", "")
                ).title(),
                "Delta": format_delta(
                    change.get("delta")
                ),
                "Percentage": format_percentage(
                    change.get(
                        "percentage_change"
                    )
                ),
                "Review Required": (
                    "Yes"
                    if change.get(
                        "review_required"
                    )
                    else "No"
                ),
            }
        )

    return rows


# ==========================================================
# Render Individual Pairwise Comparison
# ==========================================================

def render_pairwise_comparison(
    comparison,
    selected_categories,
    review_only,
):

    baseline = comparison.get(
        "baseline",
        {},
    )

    target = comparison.get(
        "target",
        {},
    )

    baseline_id = baseline.get(
        "document_id",
        "Unknown baseline",
    )

    target_id = target.get(
        "document_id",
        "Unknown target",
    )

    st.subheader(
        f"{baseline_id} → {target_id}"
    )

    st.caption(
        f"Baseline version: "
        f"{baseline.get('version', '—')} | "
        f"Target version: "
        f"{target.get('version', '—')}"
    )

    summary = comparison.get(
        "summary",
        {},
    )

    render_summary_metrics(
        summary
    )

    changes = comparison.get(
        "changes",
        [],
    )

    filtered_changes = [
        change
        for change in changes
        if change.get("category")
        in selected_categories
    ]

    if review_only:

        filtered_changes = [
            change
            for change in filtered_changes
            if change.get("review_required")
        ]

    st.markdown(
        "### Field-Level Comparison"
    )

    st.caption(
        f"Showing {len(filtered_changes)} "
        f"of {len(changes)} fields."
    )

    if filtered_changes:

        rows = build_change_table(
            filtered_changes
        )

        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
        )

        st.markdown(
            "### Source Evidence"
        )

        for change in filtered_changes:

            render_change_evidence(
                change
            )

    else:

        st.info(
            "No findings match the selected filters."
        )

    render_business_implications(
        comparison.get(
            "implications",
            [],
        )
    )


# ==========================================================
# CSV Export
# ==========================================================

def create_csv_export(result):

    output = io.StringIO()

    fieldnames = [
        "baseline_document",
        "target_document",
        "field_name",
        "category",
        "old_value",
        "new_value",
        "delta",
        "percentage_change",
        "review_required",
        "explanation",
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=fieldnames,
    )

    writer.writeheader()

    for comparison in result.get(
        "comparisons",
        [],
    ):

        baseline_id = comparison.get(
            "baseline",
            {},
        ).get("document_id")

        target_id = comparison.get(
            "target",
            {},
        ).get("document_id")

        for change in comparison.get(
            "changes",
            [],
        ):

            row = {
                "baseline_document": baseline_id,
                "target_document": target_id,
                "field_name": change.get(
                    "field_name"
                ),
                "category": change.get(
                    "category"
                ),
                "old_value": change.get(
                    "old_value"
                ),
                "new_value": change.get(
                    "new_value"
                ),
                "delta": change.get(
                    "delta"
                ),
                "percentage_change": change.get(
                    "percentage_change"
                ),
                "review_required": change.get(
                    "review_required"
                ),
                "explanation": change.get(
                    "explanation"
                ),
            }

            # Prevent document-controlled text from
            # being interpreted as spreadsheet formulas.

            for key, value in row.items():

                if isinstance(value, str):

                    if value.lstrip().startswith(
                        ("=", "+", "-", "@")
                    ):

                        try:

                            Decimal(value)

                        except InvalidOperation:

                            row[key] = "'" + value

            writer.writerow(row)

    return output.getvalue()


# ==========================================================
# Main Streamlit Comparison Component
# ==========================================================

def render_comparison_view(
    api_base_url: str,
    auth_headers: dict,
):

    st.header(
        "Document Comparison"
    )

    st.caption(
        "Enterprise AI Decision Intelligence"
    )

    st.info(
        "Compare document versions or related "
        "enterprise documents using structured "
        "fields and source evidence."
    )

    if not auth_headers.get(
        "Authorization"
    ):

        st.error(
            "Authenticated API headers are unavailable. "
            "Please log in again."
        )

        return

    # ------------------------------------------------------
    # Load comparison catalog
    # ------------------------------------------------------

    try:

        documents = get_comparison_documents(
            api_base_url=api_base_url,
            auth_headers=auth_headers,
        )

    except (
        requests.RequestException,
        ValueError,
    ) as error:

        display_api_error(error)

        return

    if not documents:

        st.warning(
            "No documents are available for comparison."
        )

        return

    document_map = {
        record["document_id"]: record
        for record in documents
        if isinstance(record, dict)
        and record.get("document_id")
    }

    if not document_map:

        st.warning(
            "No valid comparison documents were found."
        )

        return

    documents = list(
        document_map.values()
    )

    st.caption(
        f"Available documents: {len(documents)}"
    )

    # ------------------------------------------------------
    # Comparison mode
    # ------------------------------------------------------

    mode = st.radio(
        "Comparison Mode",
        options=[
            "version",
            "cross_document",
        ],
        format_func=lambda value: (
            MODE_LABELS[value]
        ),
        horizontal=True,
        key="week6_comparison_mode",
    )

    if mode == "version":

        st.caption(
            "Compare a document with newer versions "
            "of the same logical document."
        )

    else:

        st.caption(
            "Compare related documents such as "
            "purchase orders, invoices, contracts "
            "and compliance policies."
        )

    # ------------------------------------------------------
    # Baseline document
    # ------------------------------------------------------

    baseline_id = st.selectbox(
        "Baseline Document",
        options=list(document_map),
        format_func=lambda value: (
            format_document_label(
                document_map[value]
            )
        ),
        key="week6_baseline_document",
    )

    baseline = document_map[
        baseline_id
    ]

    # ------------------------------------------------------
    # Target documents
    # ------------------------------------------------------

    eligible_targets = get_eligible_targets(
        documents=documents,
        baseline=baseline,
        mode=mode,
    )

    eligible_ids = [
        record["document_id"]
        for record in eligible_targets
    ]

    target_widget_key = (
        f"week6_targets_{mode}_{baseline_id}"
    )

    if not eligible_ids:

        st.session_state.pop(
            RESULT_KEY,
            None,
        )

        st.session_state.pop(
            REQUEST_KEY,
            None,
        )

        st.warning(
            "No eligible target documents are available "
            "for the selected baseline and mode."
        )

        return

    # Remove stale target selections if the catalog changed.

    if target_widget_key in st.session_state:

        st.session_state[target_widget_key] = [
            value
            for value in st.session_state[
                target_widget_key
            ]
            if value in eligible_ids
        ]

    target_ids = st.multiselect(
        "Target Documents",
        options=eligible_ids,
        format_func=lambda value: (
            format_document_label(
                document_map[value]
            )
        ),
        max_selections=20,
        key=target_widget_key,
    )

    current_request = {
        "mode": mode,
        "baseline_id": baseline_id,
        "target_ids": list(target_ids),
    }

    # ------------------------------------------------------
    # Invalidate stale comparison results
    # ------------------------------------------------------

    previous_request = st.session_state.get(
        REQUEST_KEY
    )

    if previous_request != current_request:

        st.session_state.pop(
            RESULT_KEY,
            None,
        )

    # ------------------------------------------------------
    # Execute comparison
    # ------------------------------------------------------

    if st.button(
        "Compare Documents",
        type="primary",
        key="week6_compare_button",
        disabled=not target_ids,
    ):

        st.session_state.pop(
            RESULT_KEY,
            None,
        )

        st.session_state.pop(
            REQUEST_KEY,
            None,
        )

        with st.spinner(
            "Comparing documents and verifying evidence..."
        ):

            try:

                result = compare_documents(
                    api_base_url=api_base_url,
                    auth_headers=auth_headers,
                    mode=mode,
                    baseline_id=baseline_id,
                    target_ids=target_ids,
                )

                st.session_state[
                    RESULT_KEY
                ] = result

                st.session_state[
                    REQUEST_KEY
                ] = current_request

            except (
                requests.RequestException,
                ValueError,
            ) as error:

                display_api_error(error)

    # ------------------------------------------------------
    # Retrieve current result
    # ------------------------------------------------------

    result = st.session_state.get(
        RESULT_KEY
    )

    if not result:
        return

    st.divider()

    st.header(
        "Comparison Results"
    )

    comparison_status = result.get(
        "comparison_status",
        "unknown",
    )

    if comparison_status == "success":

        st.success(
            "Comparison completed successfully."
        )

    elif comparison_status == "review_required":

        st.warning(
            "Comparison completed. One or more "
            "findings require human review."
        )

    else:

        st.info(
            f"Comparison status: {comparison_status}"
        )

    comparisons = result.get(
        "comparisons",
        [],
    )

    # ------------------------------------------------------
    # Aggregate summary
    # ------------------------------------------------------

    total_changes = sum(
        len(
            comparison.get("changes", [])
        )
        for comparison in comparisons
    )

    total_review_findings = sum(
        1
        for comparison in comparisons
        for change in comparison.get(
            "changes",
            [],
        )
        if change.get("review_required")
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Document Pairs",
        len(comparisons),
    )

    col2.metric(
        "Fields Evaluated",
        total_changes,
    )

    col3.metric(
        "Review Findings",
        total_review_findings,
    )

    # ------------------------------------------------------
    # Result filters
    # ------------------------------------------------------

    selected_categories = st.multiselect(
        "Filter Change Categories",
        options=CATEGORIES,
        default=[
            "added",
            "removed",
            "modified",
            "contradiction",
            "uncertain",
        ],
        key="week6_category_filter",
    )

    review_only = st.checkbox(
        "Show only findings requiring review",
        key="week6_review_filter",
    )

    # ------------------------------------------------------
    # Pairwise results
    # ------------------------------------------------------

    for comparison in comparisons:

        st.divider()

        render_pairwise_comparison(
            comparison=comparison,
            selected_categories=selected_categories,
            review_only=review_only,
        )

    # ------------------------------------------------------
    # Export results
    # ------------------------------------------------------

    st.divider()

    st.subheader(
        "Export Comparison Results"
    )

    st.caption(
        "Exports contain the complete result, "
        "regardless of the active display filters."
    )

    json_output = json.dumps(
        result,
        indent=4,
        ensure_ascii=False,
    )

    csv_output = create_csv_export(
        result
    )

    export_col1, export_col2 = st.columns(2)

    with export_col1:

        st.download_button(
            label="Download JSON",
            data=json_output,
            file_name=(
                "document_comparison_result.json"
            ),
            mime="application/json",
            key="week6_download_json",
        )

    with export_col2:

        st.download_button(
            label="Download CSV",
            data=csv_output,
            file_name=(
                "document_comparison_result.csv"
            ),
            mime="text/csv",
            key="week6_download_csv",
        )

    with st.expander(
        "View Complete JSON Response",
        expanded=False,
    ):

        st.json(result)