from app.services.llm_service import LLMService


def generate(prompt: str) -> str:
    """
    Week 5 adapter for the existing Ollama-based LLM service.
    """
    return LLMService.generate(prompt)
