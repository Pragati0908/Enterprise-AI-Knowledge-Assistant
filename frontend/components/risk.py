"""Week 7 risk assessment Streamlit interface."""

import csv
import hashlib
import io
import json

import requests
import streamlit as st


# -----------------------------------------------
# API integration
# -----------------------------------------------

def assess_risk(
    api_base_url,
    auth_headers,
    payload,
):

    response = requests.post(

        f"{api_base_url.rstrip('/')}/risk/assess",

        json=payload,

        headers=auth_headers,

        timeout=60,
    )

    response.raise_for_status()

    return response.json()


# -----------------------------------------------
# Safe CSV export
# -----------------------------------------------

def safe_csv_cell(value):

    text = str(value)

    if text.lstrip().startswith(
        ("=", "+", "-", "@", "\t", "\r")
    ):
        return "'" + text

    return text


def findings_csv(rows):

    result = io.StringIO()

    writer = csv.DictWriter(

        result,

        fieldnames=[
            "finding_id",
            "rule_id",
            "category",
            "severity",
            "confidence",
            "document_ids",
            "fields",
            "explanation",
            "recommended_action",
            "evidence_status",
        ],
    )

    writer.writeheader()

    for row in rows:

        writer.writerow({

            key: safe_csv_cell(

                "; ".join(row[key])

                if isinstance(row.get(key), list)

                else row.get(key, "")
            )

            for key in writer.fieldnames
        })

    return result.getvalue()


# -----------------------------------------------
# Risk assessment page
# -----------------------------------------------

def render_risk_view(
    api_base_url,
    auth_headers,
):

    st.header(
        "Risk & Anomaly Detection"
    )

    st.caption(
        "Assess an exported, normalized Week 5/6 "
        "document bundle. Findings require review."
    )

    source = st.file_uploader(

        "Assessment bundle (JSON)",

        type=["json"],

        key="week7_risk_bundle",
    )

    if source is None:

        st.session_state.pop(
            "week7_risk_result",
            None,
        )

        return

    raw = source.getvalue()

    digest = hashlib.sha256(

        raw

        + json.dumps(
            dict(auth_headers),
            sort_keys=True,
        ).encode()

        + api_base_url.encode()

    ).hexdigest()

    if (
        st.session_state.get("week7_risk_digest")
        != digest
    ):

        st.session_state.pop(
            "week7_risk_result",
            None,
        )

        st.session_state[
            "week7_risk_digest"
        ] = digest

    try:

        payload = json.loads(raw)

        if not isinstance(payload, dict):

            raise ValueError(
                "Expected a JSON object"
            )

    except (
        ValueError,
        UnicodeError,
    ):

        st.error(
            "Invalid assessment JSON."
        )

        return

    st.write(

        "Assessment date:",

        payload.get(
            "as_of_date",
            "Not supplied",
        ),
    )

    # -------------------------------------------
    # Execute risk assessment
    # -------------------------------------------

    if st.button(

        "Run risk assessment",

        type="primary",

        key="week7_run",
    ):

        st.session_state.pop(
            "week7_risk_result",
            None,
        )

        try:

            with st.spinner(
                "Evaluating risk rules..."
            ):

                st.session_state[
                    "week7_risk_result"
                ] = assess_risk(

                    api_base_url,

                    auth_headers,

                    payload,
                )

        except requests.HTTPError as exc:

            st.error(

                f"Risk API returned HTTP "
                f"{exc.response.status_code}. "
                "Check authorization "
                "or bundle validation."
            )

        except (
            requests.RequestException,
            ValueError,
        ):

            st.error(
                "Unable to reach the risk service "
                "or decode its response."
            )

    result = st.session_state.get(
        "week7_risk_result"
    )

    if result is None:
        return

    # -------------------------------------------
    # Severity summary
    # -------------------------------------------

    cols = st.columns(4)

    for col, severity in zip(

        cols,

        (
            "critical",
            "high",
            "medium",
            "low",
        ),
    ):

        col.metric(

            severity.title(),

            result["severity_counts"].get(
                severity,
                0,
            ),
        )

    st.caption(

        f'As of {result["as_of_date"]} • '

        f'{result["document_count"]} documents • '

        f'{result["rule_config_version"]}'
    )

    rows = result["findings"]

    if not rows:

        st.info(
            "No findings under the supplied data "
            "and configured rules. "
            "This is not clearance."
        )

    else:

        st.warning(
            "One or more findings "
            "require human review."
        )

    # -------------------------------------------
    # Risk filters
    # -------------------------------------------

    severities = st.multiselect(

        "Severity",

        [
            "critical",
            "high",
            "medium",
            "low",
        ],

        default=[
            "critical",
            "high",
            "medium",
            "low",
        ],

        key="week7_severity",
    )

    categories = sorted({

        row["category"]

        for row in rows
    })

    selected_categories = st.multiselect(

        "Category",

        categories,

        default=categories,

        key=(
            "week7_categories_"
            + digest[:12]
        ),
    )

    selected = [

        row

        for row in rows

        if (

            row["severity"] in severities

            and row["category"] in selected_categories
        )
    ]

    st.write(
        f"{len(selected)} of {len(rows)} findings"
    )

    # -------------------------------------------
    # Detailed risk findings
    # -------------------------------------------

    for row in selected:

        title = (

            f'{row["severity"].upper()} | '

            f'{row["rule_id"]} | '

            f'{", ".join(row["fields"])}'
        )

        with st.expander(title):

            st.write(

                "Documents:",

                ", ".join(
                    row["document_ids"]
                ),
            )

            st.write(
                row["explanation"]
            )

            st.write(

                "Severity rationale:",

                row["severity_reason"],
            )

            st.write(

                "Confidence:",

                row["confidence"],
            )

            st.write(

                "Recommended action:",

                row["recommended_action"],
            )

            st.json(
                row["values"]
            )

            st.write(

                "Evidence status:",

                row["evidence_status"],
            )

            for evidence in row["evidence"]:

                st.text(

                    f'{evidence["document_id"]} | '

                    f'{evidence["field"]} | '

                    f'page: {evidence.get("page")} | '

                    f'chunk: {evidence.get("chunk_id")}'
                )

                st.text(
                    evidence["quotation"]
                )

            if not row["evidence"]:

                st.caption(

                    "No source quotation was supplied. "
                    "Inspect the original document."
                )

            st.caption(

                "Expected evidence: "

                + ", ".join(
                    row["expected_evidence"]
                )
            )

    # -------------------------------------------
    # Assessment limitations
    # -------------------------------------------

    with st.expander(
        "Assessment limitations"
    ):

        for limitation in result["limitations"]:

            st.write(
                "• " + limitation
            )

    # -------------------------------------------
    # Export complete risk assessment
    # -------------------------------------------

    st.download_button(

        "Download full JSON",

        json.dumps(
            result,
            indent=2,
        ),

        file_name="risk_assessment.json",

        mime="application/json",
    )

    st.download_button(

        "Download filtered CSV",

        findings_csv(selected),

        file_name="risk_findings.csv",

        mime="text/csv",
    )