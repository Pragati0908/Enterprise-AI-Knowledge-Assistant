
import pytest

from app.services.llm_service import LLMService


def test_llm_service_is_available():
    """Verify that the configured Ollama server is reachable."""

    assert LLMService.is_available(), (
        f"Ollama is unavailable at {LLMService.HEALTH_URL}. "
        "Start Ollama and verify its configured URL."
    )


def test_llm_service_generates_response():
    """Verify a real response from the configured Ollama model."""

    prompt = (
        "What is Artificial Intelligence? "
        "Answer in two concise sentences."
    )

    response = LLMService.generate_response(prompt)

    assert isinstance(response, str)
    assert response.strip(), "Ollama returned an empty response."