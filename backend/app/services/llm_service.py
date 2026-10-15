import os
import requests


class LLMService:
    """
    Handles communication with the local Ollama LLM.

    When running inside Docker, Ollama is accessed through
    host.docker.internal because localhost refers to the
    backend container itself.
    """

    # -------------------------------------------------------
    # Configuration
    # -------------------------------------------------------

    BASE_URL = os.getenv(
        "OLLAMA_BASE_URL",
        "http://host.docker.internal:11434/api/generate"
    )

    HEALTH_URL = os.getenv(
        "OLLAMA_HEALTH_URL",
        "http://host.docker.internal:11434"
    )

    MODEL = os.getenv(
        "OLLAMA_MODEL",
        "llama3.2"
    )

    TIMEOUT = 120

    # -------------------------------------------------------
    # Generate Response
    # -------------------------------------------------------

    @classmethod
    def generate(cls, prompt: str) -> str:
        """
        Send a prompt to Ollama and return the generated response.
        """

        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        payload = {
            "model": cls.MODEL,
            "prompt": prompt,
            "stream": False
        }

        try:

            response = requests.post(
                cls.BASE_URL,
                json=payload,
                timeout=cls.TIMEOUT
            )

            response.raise_for_status()

            data = response.json()

            result = data.get("response", "")

            if result is None:
                result = ""

            return str(result).strip()

        except requests.exceptions.ConnectionError:

            raise RuntimeError(
                "Cannot connect to Ollama. "
                "Make sure Ollama is installed and running on the host "
                "and that the Ollama service is accessible from Docker."
            )

        except requests.exceptions.Timeout:

            raise RuntimeError(
                "Ollama request timed out."
            )

        except requests.exceptions.HTTPError as e:

            raise RuntimeError(
                f"Ollama HTTP Error: {e}"
            )

        except requests.exceptions.RequestException as e:

            raise RuntimeError(
                f"LLM request failed: {e}"
            )

        except ValueError:

            raise RuntimeError(
                "Ollama returned an invalid JSON response."
            )

    # -------------------------------------------------------
    # Backward Compatibility
    # -------------------------------------------------------

    @classmethod
    def generate_response(cls, prompt: str) -> str:
        """
        Backward-compatible wrapper.

        Existing code can continue calling generate_response().
        """

        return cls.generate(prompt)

    # -------------------------------------------------------
    # Health Check
    # -------------------------------------------------------

    @classmethod
    def is_available(cls) -> bool:
        """
        Returns True if Ollama server is reachable.
        """

        try:

            response = requests.get(
                cls.HEALTH_URL,
                timeout=3
            )

            return response.status_code < 500

        except requests.exceptions.RequestException:

            return False