import requests

# ==========================================================

# Configuration

# ==========================================================

BASE_URL = __import__("os").environ.get(
    "EA_API_BASE_URL",
    "http://127.0.0.1:8000"
).rstrip("/")

TIMEOUT = 120


# ==========================================================

# Authentication Headers

# ==========================================================

def get_auth_headers():

    import streamlit as st

    token = st.session_state.get(
        "access_token"
    )

    if not token:

        return {}

    return {
        "Authorization":
            f"Bearer {token}"
    }


# ==========================================================

# Common API Response Handler

# ==========================================================

def handle_api_response(
    response,
    default_message
):

    """
    Handle all successful and failed API responses.

    Returns JSON data for successful requests.

    Returns a friendly error dictionary for
    unsuccessful requests.
    """

    try:

        data = response.json()

    except ValueError:

        data = {}


    # ------------------------------------------------------
    # Successful Response
    # ------------------------------------------------------

    if response.ok:

        return data


    # ------------------------------------------------------
    # FastAPI Detail
    # ------------------------------------------------------

    detail = data.get(
        "detail"
    )

    # ------------------------------------------------------
    # Conflict
    # ------------------------------------------------------

    if response.status_code == 409:

        if isinstance(
            detail,
            dict
        ):

            message = detail.get(
                "message",
                "Duplicate document detected."
            )

        elif isinstance(
            detail,
            str
        ):

            message = detail

        else:

            message = (
                "Duplicate document detected."
            )

        return {
            "error": True,
            "duplicate": True,
            "status_code": 409,
            "message": message,
            "detail": detail
        }

    # ------------------------------------------------------
    # Detail Is a Dictionary
    # ------------------------------------------------------

    if isinstance(
        detail,
        dict
    ):

        message = detail.get(
            "message"
        )

        if message:

            return {
                "error": True,
                "status_code":
                    response.status_code,
                "message": message,
                "detail": message
            }


    # ------------------------------------------------------
    # Detail Is a String
    # ------------------------------------------------------

    if isinstance(
        detail,
        str
    ):

        return {
            "error": True,
            "status_code":
                response.status_code,
            "message": detail,
            "detail": detail
        }


    # ------------------------------------------------------
    # Validation Error
    # ------------------------------------------------------

    if response.status_code == 422:

        message = (
            "The information provided is not valid. "
            "Please check your input and try again."
        )

        return {
            "error": True,
            "status_code": 422,
            "message": message,
            "detail": message
        }


    # ------------------------------------------------------
    # Unauthorized
    # ------------------------------------------------------

    if response.status_code == 401:

        message = (
            "Your session has expired or you are "
            "not authorized. Please log in again."
        )

        return {
            "error": True,
            "status_code": 401,
            "message": message,
            "detail": message
        }


    # ------------------------------------------------------
    # Forbidden
    # ------------------------------------------------------

    if response.status_code == 403:

        message = (
            "You do not have permission to "
            "perform this operation."
        )

        return {
            "error": True,
            "status_code": 403,
            "message": message,
            "detail": message
        }


    # ------------------------------------------------------
    # Not Found
    # ------------------------------------------------------

    if response.status_code == 404:

        message = (
            "The requested resource was not found."
        )

        return {
            "error": True,
            "status_code": 404,
            "message": message,
            "detail": message
        }


    # ------------------------------------------------------
    # Server Error
    # ------------------------------------------------------

    if response.status_code >= 500:

        message = (
            "The backend service encountered an internal "
            "error. Please try again."
        )

        return {
            "error": True,
            "status_code":
                response.status_code,
            "message": message,
            "detail": message
        }


    # ------------------------------------------------------
    # Generic HTTP Error
    # ------------------------------------------------------

    return {
        "error": True,
        "status_code":
            response.status_code,
        "message": default_message,
        "detail": default_message
    }


# ==========================================================

# Common API Request Helper

# ==========================================================

def make_api_request(
    request_function,
    default_message
):

    """
    Execute an API request safely.

    All API functions use this helper so that
    raw HTTP errors and request exceptions do
    not reach Streamlit.
    """

    try:

        response = request_function()

        return handle_api_response(
            response,
            default_message
        )

    except requests.exceptions.Timeout:

        message = (
            "The request took too long to complete. "
            "Please try again."
        )

        return {
            "error": True,
            "status_code": 408,
            "message": message,
            "detail": message
        }

    except requests.exceptions.ConnectionError:

        message = (
            "Unable to connect to the backend service. "
            "Please make sure the FastAPI backend is running."
        )

        return {
            "error": True,
            "status_code": 503,
            "message": message,
            "detail": message
        }

    except requests.exceptions.RequestException:

        return {
            "error": True,
            "status_code": 500,
            "message": default_message,
            "detail": default_message
        }

    except Exception:

        return {
            "error": True,
            "status_code": 500,
            "message": default_message,
            "detail": default_message
        }


# ==========================================================

# Authentication API

# ==========================================================

def register_user(

    username,

    email,

    password

):

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/auth/register",

            json={

                "username":
                    username,

                "email":
                    email,

                "password":
                    password

            },

            timeout=TIMEOUT

        ),

        (
            "Registration could not be completed. "
            "Please check your information and try again."
        )

    )


# ==========================================================

# Login API

# ==========================================================

def login_user(

    username,

    password

):

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/auth/login",

            json={

                "username":
                    username,

                "password":
                    password

            },

            timeout=TIMEOUT

        ),

        (
            "Login failed. Please check your username "
            "and password and try again."
        )

    )


# ==========================================================

# Current User API

# ==========================================================

def get_current_user(

    token

):

    headers = {

        "Authorization":
            f"Bearer {token}"

    }

    return make_api_request(

        lambda: requests.get(

            f"{BASE_URL}/auth/me",

            headers=headers,

            timeout=TIMEOUT

        ),

        "Unable to retrieve the current user information."

    )


# ==========================================================

# Health API

# ==========================================================

def get_health():

    return make_api_request(

        lambda: requests.get(

            f"{BASE_URL}/health",

            timeout=TIMEOUT

        ),

        "Unable to connect to the FastAPI backend."

    )


# ==========================================================

# Upload API

# ==========================================================

def upload_file(file):

    files = {

        "file": file

    }

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/upload",

            files=files,

            timeout=TIMEOUT

        ),

        "Document upload failed. Please try again."

    )


# ==========================================================

# Documents API

# ==========================================================

def get_documents():

    return make_api_request(

        lambda: requests.get(

            f"{BASE_URL}/documents",

            timeout=TIMEOUT

        ),

        "Unable to retrieve the document list."

    )


# ==========================================================

# OCR Extract API

# ==========================================================

def extract_ocr(file):

    files = {

        "file": file

    }

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/ocr/extract",

            files=files,

            timeout=TIMEOUT

        ),

        (
            "OCR extraction failed. "
            "Please check the document and try again."
        )

    )


# ==========================================================

# OCR Chunk API

# ==========================================================

def generate_chunks(file):

    files = {

        "file": file

    }

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/ocr/chunk",

            files=files,

            timeout=TIMEOUT

        ),

        "Unable to generate document chunks."

    )


# ==========================================================

# Embedding Status API

# ==========================================================

def get_embedding_status():

    return make_api_request(

        lambda: requests.get(

            f"{BASE_URL}/embeddings/status",

            timeout=TIMEOUT

        ),

        "Unable to retrieve embedding service status."

    )


# ==========================================================

# Create Embeddings API

# ==========================================================

def create_document_embeddings(filename):

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/embeddings/create",

            params={

                "filename": filename

            },

            timeout=TIMEOUT

        ),

        "Unable to create embeddings for this document."

    )


# ==========================================================

# Embedding Search API

# ==========================================================

def search_embeddings(

    query,

    top_k=5

):

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/embeddings/search",

            params={

                "query": query,

                "top_k": top_k

            },

            timeout=TIMEOUT

        ),

        "Unable to perform similarity search."

    )


# ==========================================================

# Multi-document Search API

# ==========================================================

def search_documents(

    query,

    top_k=5

):

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/search",

            json={

                "query": query,

                "top_k": top_k

            },

            headers=get_auth_headers(),

            timeout=TIMEOUT

        ),

        "Unable to search the documents."

    )


# ==========================================================

# Chat Status API

# ==========================================================

def get_chat_status():

    return make_api_request(

        lambda: requests.get(

            f"{BASE_URL}/chat/status",

            timeout=TIMEOUT

        ),

        "Unable to retrieve the chat service status."

    )


# ==========================================================

# Ask Question API

# ==========================================================

def ask_question(

    question,

    top_k=3

):

    payload = {

        "question":
            question,

        "top_k":
            top_k

    }

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/chat/ask",

            json=payload,

            timeout=TIMEOUT

        ),

        (
            "Unable to process your question. "
            "Please try again."
        )

    )


# ==========================================================

# Document Summary API

# ==========================================================

def summarize_document(

    context

):

    payload = {

        "context":
            context

    }

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/chat/summary",

            json=payload,

            timeout=TIMEOUT

        ),

        "Unable to generate the document summary."

    )


# ==========================================================

# Generic Prompt API

# ==========================================================

def generate_response(

    prompt

):

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/chat/generate",

            params={

                "prompt":
                    prompt

            },

            timeout=TIMEOUT

        ),

        "Unable to generate a response."

    )


# ==========================================================

# Information Extraction API

# ==========================================================

def extract_information(

    text,

    extraction_type="all"

):

    return make_api_request(

        lambda: requests.post(

            f"{BASE_URL}/extraction",

            json={

                "text":
                    text,

                "extraction_type":
                    extraction_type

            },

            headers=get_auth_headers(),

            timeout=TIMEOUT

        ),

        "Unable to extract information from the text."

    )