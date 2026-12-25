"""
===============================================================
Enterprise AI Knowledge Assistant

Main FastAPI Application
===============================================================
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.exceptions import global_exception_handler

from app.middleware.request_logger import RequestLoggerMiddleware


# ==========================================================
# Authentication Dependency
# ==========================================================

from app.auth.dependencies import get_current_user


# ==========================================================
# Database Imports
# ==========================================================

from app.db.database import (
    Base,
    engine,
)

from app.db import models


# ==========================================================
# API Routers
# ==========================================================

from app.api.endpoints.health import router as health_router
from app.api.endpoints.auth import router as auth_router
from app.api.endpoints.upload import router as upload_router
from app.api.endpoints.documents import router as documents_router
from app.api.endpoints.ocr import router as ocr_router
from app.api.endpoints.embeddings import router as embeddings_router
from app.api.endpoints.chat import router as chat_router
from app.api.endpoints.search import router as search_router
from app.api.endpoints.extraction import router as extraction_router
from app.api.endpoints.comparison import router as comparison_router

# Week 7 - Risk & Anomaly Detection
from app.api.endpoints.risk import build_risk_router


# ==========================================================
# Create Database Tables
# ==========================================================

Base.metadata.create_all(
    bind=engine
)


# ==========================================================
# FastAPI Application
# ==========================================================

app = FastAPI(
    title=settings.APP_NAME,
    description="Production Ready RAG Platform",
    version=settings.VERSION,
)


# ==========================================================
# Register Middleware
# ==========================================================

app.add_middleware(
    RequestLoggerMiddleware
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================================
# Register Global Exception Handler
# ==========================================================

app.add_exception_handler(
    Exception,
    global_exception_handler,
)


# ==========================================================
# Home Endpoint
# ==========================================================

@app.get("/")
def home():
    """
    Root endpoint used to verify that the API is running.
    """

    return {
        "message": "Enterprise AI Knowledge Assistant API",
        "status": "Running Successfully",
    }


# ==========================================================
# Settings Endpoint
# ==========================================================

@app.get("/settings")
def get_settings():
    """
    Return application configuration information.
    """

    return {
        "app_name": settings.APP_NAME,
        "version": settings.VERSION,
        "debug": settings.DEBUG,
        "host": settings.HOST,
        "port": settings.PORT,
        "log_level": settings.LOG_LEVEL,
    }


# ==========================================================
# Test Global Exception
# ==========================================================

@app.get("/error")
def test_error():
    """
    Test endpoint for the global exception handler.
    """

    raise Exception(
        "Testing error handler"
    )


# ==========================================================
# Register Existing Routers
# ==========================================================

app.include_router(
    health_router
)

app.include_router(
    auth_router
)

app.include_router(
    upload_router
)

app.include_router(
    documents_router
)

app.include_router(
    ocr_router
)

app.include_router(
    embeddings_router
)

app.include_router(
    chat_router
)

app.include_router(
    search_router
)

app.include_router(
    extraction_router
)


# ==========================================================
# Week 6 - Document Comparison & Change Detection
# ==========================================================

app.include_router(
    comparison_router
)


# ==========================================================
# Week 7 - Risk & Anomaly Detection
# ==========================================================

app.include_router(
    build_risk_router(
        auth_dependency=get_current_user
    )
)