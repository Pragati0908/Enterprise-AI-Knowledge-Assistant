# ==============================================================
# ENTERPRISE AI KNOWLEDGE ASSISTANT
# MAIN STREAMLIT APPLICATION
# ==============================================================


# ==============================================================
# SECTION 01 - IMPORTS
# ==============================================================

import streamlit as st
import re

from components.auth import (
    initialize_auth_state,
    render_authentication
)

from components.sidebar import render_sidebar
from components.chat import render_chat_page
from components.search import render_search
from components.extraction import render_extraction
from components.comparison import (
    render_comparison_view,
)
from components.risk import render_risk_view

from api_client import (
    get_health,
    upload_file,
    get_documents,
    extract_ocr,
    generate_chunks,
    get_embedding_status,
    create_document_embeddings,
    search_embeddings
)


from api_client import (
    get_comparison_api_base_url,
    get_comparison_auth_headers,
)


# ==============================================================
# SECTION 02 - STREAMLIT PAGE CONFIGURATION
# ==============================================================

st.set_page_config(
    page_title="Enterprise AI Knowledge Assistant",
    page_icon="🤖",
    layout="wide"
)


# ==============================================================
# SECTION 03 - INITIALIZE AUTHENTICATION STATE
# ==============================================================

initialize_auth_state()


# ==============================================================
# SECTION 04 - AUTHENTICATION GATE
# ==============================================================
# If the user is not authenticated, display the authentication
# screen and stop execution of the remaining application.
# ==============================================================

if not st.session_state.authenticated:
    # Clear comparison data when an unauthenticated session is rendered.
    for state_key in list(st.session_state.keys()):
        if state_key.startswith("week6_"):
            st.session_state.pop(state_key, None)

    render_authentication()
    st.stop()


# ==============================================================
# SECTION 05 - LOAD APPLICATION CSS
# ==============================================================
# Loads the external styles.css file and applies additional
# application-specific Streamlit styling.
# ==============================================================

def load_css():

    custom_css = """
/* GLOBAL FONT SIZE */
.stApp {
    font-size: 18px;
}

.stMarkdown,
.stMarkdown p,
.stMarkdown li,
.stMarkdown span {
    font-size: 18px;
    line-height: 1.6;
}

[data-testid="stText"] {
    font-size: 18px;
    line-height: 1.6;
}

/* HEADINGS */
h1 {
    font-size: 34px !important;
}

h2 {
    font-size: 28px !important;
}

h3 {
    font-size: 23px !important;
}

/* INPUTS */
input,
textarea,
select {
    font-size: 17px !important;
}

[data-testid="stTextInput"] input {
    font-size: 17px !important;
}

[data-testid="stTextArea"] textarea {
    font-size: 17px !important;
    line-height: 1.6 !important;
}

[data-testid="stSelectbox"] div {
    font-size: 17px !important;
}

/* TEXT AREAS */
textarea {
    font-size: 17px !important;
    line-height: 1.6 !important;
}

/* LABELS */
label {
    font-size: 17px !important;
}

[data-testid="stWidgetLabel"] {
    font-size: 17px !important;
}

/* BUTTONS */
button {
    font-size: 16px !important;
}

/* ALERTS / INFO / WARNING / SUCCESS */
[data-testid="stAlert"] p {
    font-size: 17px !important;
    line-height: 1.6 !important;
}

/* CAPTIONS */
.stCaption,
[data-testid="stCaptionContainer"] {
    font-size: 15px !important;
}

/* METRICS */
[data-testid="stMetricValue"] {
    font-size: 28px !important;
}

[data-testid="stMetricLabel"] {
    font-size: 16px !important;
}

/* JSON DISPLAY */
[data-testid="stJson"] {
    font-size: 16px !important;
}

/* EXPANDERS */
[data-testid="stExpander"] {
    margin-bottom: 18px !important;
}

[data-testid="stExpander"] p,
[data-testid="stExpander"] li,
[data-testid="stExpander"] span {
    font-size: 17px;
    line-height: 1.6;
}

/* CHUNK / RESULT SPACING */
[data-testid="stVerticalBlock"] {
    row-gap: 0.75rem;
}

/* CHAT / SOURCE RESULT SPACING */
[data-testid="stChatMessage"] {
    margin-bottom: 18px !important;
}

/* DIVIDERS */
hr {
    margin-top: 18px !important;
    margin-bottom: 18px !important;
}
"""

    try:
        with open(
            "assets/styles.css",
            encoding="utf-8"
        ) as css_file:
            existing_css = css_file.read()

            st.markdown(
                f"<style>{existing_css}{custom_css}</style>",
                unsafe_allow_html=True
            )

    except FileNotFoundError:
        st.markdown(
            f"<style>{custom_css}</style>",
            unsafe_allow_html=True
        )


# ==============================================================
# SECTION 06 - APPLY APPLICATION CSS
# ==============================================================

load_css()


# ==============================================================
# SECTION 07 - RENDER SIDEBAR AND DETERMINE ACTIVE PAGE
# ==============================================================

page = render_sidebar()


# ==============================================================
# SECTION 08 - APPLICATION HEADER
# ==============================================================

st.title(
    "🤖 Enterprise AI Knowledge Assistant"
)

st.subheader(
    page
)


# ==============================================================
# SECTION 09 - HOME / DASHBOARD
# ==============================================================

if page == "Home":

    st.write(
        "### Dashboard"
    )

    try:
        health = get_health()

        st.success(
            "Backend connected successfully."
        )

        st.json(
            health
        )

    except Exception as error:
        st.error(
            "Cannot connect to FastAPI backend."
        )

        st.exception(
            error
        )


# ==============================================================
# SECTION 10 - DOCUMENT UPLOAD
# ==============================================================

elif page == "Upload Documents":

    st.header(
        "📂 Upload Documents"
    )

    uploaded_file = st.file_uploader(
        "Choose a document",
        type=[
            "pdf",
            "docx",
            "pptx",
            "xlsx"
        ],
        key="upload"
    )

    if uploaded_file:
        st.write(
            f"Selected File : {uploaded_file.name}"
        )

        if st.button(
            "Upload File"
        ):
            with st.spinner(
                "Uploading document..."
            ):
                result = upload_file(
                    uploaded_file
                )

            if result.get("duplicate"):
                st.warning(
                    result.get(
                        "message",
                        "Duplicate document detected. "
                        "The file was not uploaded again."
                    )
                )
            else:
                st.success(
                    "File uploaded successfully."
                )


# ==============================================================
# SECTION 11 - OCR TEXT EXTRACTION
# ==============================================================

elif page == "OCR":

    st.header(
        "📝 OCR Text Extraction"
    )

    uploaded_file = st.file_uploader(
        "Upload scanned PDF or Image",
        type=[
            "pdf",
            "png",
            "jpg",
            "jpeg"
        ],
        key="ocr"
    )

    if uploaded_file:
        st.write(
            f"Selected File : {uploaded_file.name}"
        )

        if st.button(
            "Extract Text"
        ):
            with st.spinner(
                "Running OCR..."
            ):
                result = extract_ocr(
                    uploaded_file
                )

            st.success(
                "OCR Completed Successfully"
            )

            st.text_area(
                "Extracted Text",
                result["text"],
                height=350,
                key="ocr_extracted_text"
            )


# ==============================================================
# SECTION 12 - CHUNK VIEWER
# ==============================================================

elif page == "Chunk Viewer":

    st.header(
        "📑 Chunk Viewer"
    )

    uploaded_file = st.file_uploader(
        "Upload document",
        type=[
            "pdf",
            "png",
            "jpg",
            "jpeg"
        ],
        key="chunk"
    )

    if uploaded_file:
        st.write(
            f"Selected File : {uploaded_file.name}"
        )

        if st.button(
            "Generate Chunks"
        ):
            with st.spinner(
                "Generating Chunks..."
            ):
                result = generate_chunks(
                    uploaded_file
                )

            chunks = result.get(
                "chunks",
                []
            )

            st.success(
                f"Generated {len(chunks)} chunks"
            )

            for chunk_index, chunk in enumerate(chunks):

                with st.expander(
                    f"📄 Chunk {chunk['chunk_id']}",
                    expanded=False
                ):
                    st.write(
                        f"**Source:** {chunk['source']}"
                    )

                    st.write(
                        f"**Start:** {chunk['start_index']}"
                    )

                    st.write(
                        f"**End:** {chunk['end_index']}"
                    )

                    st.write(
                        f"**Length:** {chunk['chunk_length']}"
                    )

                    chunk_key = (
                        f"chunk_"
                        f"{chunk_index}_"
                        f"{chunk['chunk_id']}"
                    )

                    st.text_area(
                        "Chunk Text",
                        chunk.get(
                            "text",
                            ""
                        ),
                        height=180,
                        key=chunk_key
                    )

                if chunk_index < len(chunks) - 1:
                    st.markdown(
                        "<div style='height:18px;'></div>",
                        unsafe_allow_html=True
                    )


# ==============================================================
# SECTION 13 - DOCUMENT LIST
# ==============================================================

elif page == "Documents":

    st.header(
        "📚 Uploaded Documents"
    )

    try:
        documents = get_documents()

        st.success(
            f"Retrieved {len(documents)} documents."
        )

        st.json(
            documents
        )

    except Exception as error:
        st.error(
            "Unable to fetch document list."
        )

        st.exception(
            error
        )


# ==============================================================
# SECTION 14 - EMBEDDING SERVICE STATUS
# ==============================================================

elif page == "Embedding Status":

    st.header(
        "🧠 Embedding Service Status"
    )

    if st.button(
        "Check Status"
    ):
        try:
            result = get_embedding_status()

            st.success(
                "Embedding service is available."
            )

            st.json(
                result
            )

        except Exception as error:
            st.error(
                "Unable to fetch embedding status."
            )

            st.exception(
                error
            )


# ==============================================================
# SECTION 15 - CREATE DOCUMENT EMBEDDINGS
# ==============================================================

elif page == "Create Embedding":

    st.header(
        "🧠 Index Uploaded Document"
    )

    st.info(
        "Index a document that has already been uploaded."
    )

    filename = st.text_input(
        "Document Name",
        placeholder="sample_chunk_testing.pdf",
        key="embedding_filename"
    )

    if st.button(
        "Create Embeddings",
        key="create_embeddings_button"
    ):

        if filename.strip() == "":

            st.warning(
                "Please enter the uploaded document name."
            )

        else:

            with st.spinner(
                "Creating embeddings..."
            ):

                result = create_document_embeddings(
                    filename
                )

            if result.get("duplicate"):

                st.warning(
                    "This document has already been indexed. "
                    "No new embeddings were created."
                )

            elif result.get("error"):

                st.error(
                    result.get(
                        "message",
                        "Unable to create embeddings for this document."
                    )
                )

            else:

                st.success(
                    result.get(
                        "message",
                        "Embeddings created successfully."
                    )
                )

                col1, col2 = st.columns(2)

                with col1:

                    st.metric(
                        "Chunks",
                        result["chunks"]
                    )

                    st.metric(
                        "Embedding Dimension",
                        result["embedding_dimension"]
                    )

                with col2:

                    st.metric(
                        "Stored Vectors",
                        result["faiss_vectors_after"]
                    )

                    st.write(
                        f"**Document:** "
                        f"{result['filename']}"
                    )


# ==============================================================
# SECTION 16 - SIMILARITY SEARCH
# ==============================================================

elif page == "Similarity Search":

    st.header("🔎 Similarity Search")

    st.info(
        "Search semantically similar chunks from all indexed documents."
    )

    # STEP 1 - Search inputs
    query = st.text_input(
        "Enter Search Query",
        placeholder="Machine Learning",
        key="similarity_query",
    )

    top_k = st.slider(
        "Top K Results",
        min_value=1,
        max_value=10,
        value=5,
        key="similarity_top_k",
    )

    # STEP 2 - Execute search
    if st.button("Search", key="similarity_search_button"):

        if not query.strip():
            st.warning("Please enter a query.")

        else:
            with st.spinner("Searching FAISS Vector Database..."):
                try:
                    results = search_embeddings(query.strip(), top_k)

                except Exception as error:
                    st.error("Similarity search failed.")
                    st.exception(error)
                    results = None

            # STEP 3 - Validate API response
            if results is not None:

                if not isinstance(results, dict):
                    st.error(
                        "The search API returned an unexpected response."
                    )

                elif results.get("detail"):
                    st.error(str(results["detail"]))

                else:
                    search_results = results.get("results", [])

                    if not isinstance(search_results, list):
                        st.error(
                            "The search API returned an invalid results format."
                        )
                        search_results = []

                    # STEP 4 - Prepare results without inventing boundaries
                    valid_results = []

                    for item in search_results:

                        if not isinstance(item, dict):
                            continue

                        text = str(item.get("text") or "").strip()

                        if not text:
                            continue

                        # Preserve existing line breaks.
                        text = (
                            text
                            .replace("\r\n", "\n")
                            .replace("\r", "\n")
                        )

                        # Normalize spaces within each line without
                        # joining separate lines or creating list boundaries.
                        text = "\n".join(
                            re.sub(r"[ \t]+", " ", line).strip()
                            for line in text.split("\n")
                        ).strip()

                        prepared_item = dict(item)
                        prepared_item["text"] = text

                        valid_results.append(prepared_item)

                    search_results = valid_results

                    # STEP 5 - Handle empty results
                    if not search_results:
                        st.warning(
                            "No matching chunks containing readable text were found."
                        )

                    else:
                        # STEP 6 - Summary metrics
                        unique_documents = {
                            str(item.get("document") or item.get("source"))
                            for item in search_results
                            if item.get("document") or item.get("source")
                        }

                        st.success(
                            "Similarity search completed successfully."
                        )

                        col1, col2 = st.columns(2)

                        with col1:
                            st.metric(
                                "Total Results",
                                len(search_results),
                            )

                        with col2:
                            st.metric(
                                "Documents Found",
                                len(unique_documents),
                            )

                        # STEP 7 - Retrieved documents
                        st.subheader("📚 Documents Retrieved")

                        for document in sorted(unique_documents):
                            st.write(f"📄 {document}")

                        # STEP 8 - Individual search results
                        st.subheader("🔎 Search Results")

                        for result_index, item in enumerate(
                            search_results,
                            start=1,
                        ):
                            document = (
                                item.get("document")
                                or item.get("source")
                                or "Unknown document"
                            )

                            chunk_id = item.get("chunk_id")
                            chunk_label = (
                                chunk_id
                                if chunk_id is not None
                                else "Not available"
                            )

                            with st.expander(
                                f"📄 Result {result_index}: "
                                f"{document} | Chunk {chunk_label}",
                                expanded=False,
                            ):
                                col1, col2 = st.columns(2)

                                # STEP 9 - Document metadata
                                with col1:
                                    st.write(f"**Document:** {document}")

                                    st.write(
                                        f"**Page:** "
                                        f"{item.get('page') if item.get('page') is not None else 'Not available'}"
                                    )

                                    st.write(
                                        f"**Source:** "
                                        f"{item.get('source') or document}"
                                    )

                                    st.write(
                                        f"**Chunk ID:** {chunk_label}"
                                    )

                                # STEP 10 - Chunk metadata
                                chunk_text = item["text"]

                                with col2:
                                    chunk_length = item.get("chunk_length")

                                    if chunk_length is None:
                                        chunk_length = len(chunk_text)

                                    st.write(
                                        f"**Characters:** {chunk_length}"
                                    )

                                    start_index = item.get("start_index")
                                    end_index = item.get("end_index")

                                    st.write(
                                        "**Start Index:** "
                                        + (
                                            str(start_index)
                                            if start_index is not None
                                            else "Not available"
                                        )
                                    )

                                    st.write(
                                        "**End Index:** "
                                        + (
                                            str(end_index)
                                            if end_index is not None
                                            else "Not available"
                                        )
                                    )

                                    distance = item.get("distance")

                                    try:
                                        distance = float(distance)

                                        st.write(
                                            f"**Distance:** {distance:.4f}"
                                        )

                                        similarity_score = max(
                                            0.0,
                                            min(1.0, 1.0 - distance / 2.0),
                                        )

                                    except (TypeError, ValueError):
                                        distance = None
                                        similarity_score = None

                                        st.write(
                                            "**Distance:** Not available"
                                        )

                                # STEP 11 - Citation information
                                citation = item.get("citation")
                                citation_document = item.get(
                                    "citation_document"
                                )
                                citation_page = item.get("citation_page")
                                citation_chunk = item.get("citation_chunk")

                                if citation:
                                    st.markdown("### 📌 Citation")
                                    st.info(str(citation))

                                elif any(
                                    value is not None
                                    for value in (
                                        citation_document,
                                        citation_page,
                                        citation_chunk,
                                    )
                                ):
                                    st.markdown("### 📌 Citation Details")

                                    if citation_document is not None:
                                        st.write(
                                            f"**Document:** {citation_document}"
                                        )

                                    if citation_page is not None:
                                        st.write(
                                            f"**Page:** {citation_page}"
                                        )

                                    if citation_chunk is not None:
                                        st.write(
                                            f"**Chunk:** {citation_chunk}"
                                        )

                                else:
                                    st.caption(
                                        "No citation metadata was returned "
                                        "for this chunk."
                                    )

                                # STEP 12 - Distance indicator
                                if similarity_score is not None:
                                    st.progress(similarity_score)

                                    st.caption(
                                        "Approximate distance-based indicator: "
                                        f"{similarity_score:.4f}. "
                                        "This is not a calibrated probability."
                                    )

                                # STEP 13 - Display original returned chunk text
                                st.text_area(
                                    "Chunk Text",
                                    value=chunk_text,
                                    height=260,
                                    key=(
                                        f"search_chunk_{result_index}_"
                                        f"{chunk_id}_{document}"
                                    ),
                                )

# ==============================================================
# SECTION 17 - RAG CHAT
# ==============================================================

elif page == "Chat":

    render_chat_page()


# ==============================================================
# SECTION 18 - INFORMATION EXTRACTION
# ==============================================================

elif page == "Information Extraction":

    render_extraction()


# ==============================================================
# SECTION 19 - DOCUMENT SEARCH
# ==============================================================

elif page == "Search":

    render_search()


# ==============================================================
# SECTION 20 - APPLICATION SETTINGS
# ==============================================================

elif page == "Settings":

    st.header(
        "⚙️ Settings"
    )

    st.info(
        "Application configuration and diagnostics."
    )


    # ==========================================================
    # SECTION 20.1 - BACKEND STATUS
    # ==========================================================

    st.subheader(
        "Backend Status"
    )

    try:
        health = get_health()

        st.success(
            "Backend is online."
        )

        st.json(
            health
        )

    except Exception as error:

        st.error(
            "Unable to connect to backend."
        )

        st.exception(
            error
        )


    # ==========================================================
    # SECTION 20.2 - EMBEDDING SERVICE
    # ==========================================================

    st.divider()

    st.subheader(
        "Embedding Service"
    )

    try:

        embedding_status = get_embedding_status()

        st.json(
            embedding_status
        )

    except Exception:

        st.warning(
            "Embedding service status unavailable."
        )


    # ==========================================================
    # SECTION 20.3 - APPLICATION INFORMATION
    # ==============================================================

    st.divider()

    st.subheader(
        "Application Information"
    )

    st.markdown("""
**Enterprise AI Knowledge Assistant**

### Current Modules

- ✅ Document Upload
- ✅ OCR
- ✅ Chunk Viewer
- ✅ Embedding Generation
- ✅ Similarity Search
- ✅ RAG Chat
- ✅ Citation Generation
- ✅ Source Tracking
- ✅ Multi-document Search
- ✅ Information Extraction
- ✅ User Authentication
- ✅ JWT Authentication
- ✅ Protected API Access
- ✅ Document Comparison
- ✅ Version Change Detection

### Backend

- FastAPI
- FAISS
- Ollama
- Streamlit
""")


# ==============================================================
# SECTION 21 - WEEK 6 - DOCUMENT COMPARISON
# ==============================================================

elif page == "Document Comparison":

    try:
        comparison_api_url = get_comparison_api_base_url()
        comparison_auth_headers = get_comparison_auth_headers()

    except RuntimeError as error:
        st.error(str(error))

    else:
        render_comparison_view(
            api_base_url=comparison_api_url,
            auth_headers=comparison_auth_headers,
        )

# ==============================================================
# SECTION 22 - RISK DETECTION
# ==============================================================

elif page == "Risk & Anomaly Detection":

    render_risk_view(

        get_comparison_api_base_url(),

        get_comparison_auth_headers(),
    )

# ==============================================================
# SECTION 23 - UNKNOWN PAGE HANDLER
# ==============================================================

else:

    st.error(
        f"Unknown page selected: {page}"
    )