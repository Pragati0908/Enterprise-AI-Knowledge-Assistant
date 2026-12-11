import os
from urllib.parse import urlsplit, urlunsplit

import requests


class LLMService:
    """
    Handles communication with Ollama.

    Supports:
    - Windows Python: localhost
    - Docker Desktop on Windows: host.docker.internal fallback
    - GitHub Actions: localhost when Ollama runs on the runner
    - Other environments: configurable through environment variables

    Configuration:
    - OLLAMA_BASE_URL
    - OLLAMA_HEALTH_URL
    - OLLAMA_MODEL
    - OLLAMA_TIMEOUT
    - OLLAMA_CONNECT_TIMEOUT
    """

    # -------------------------------------------------------
    # Configuration
    # -------------------------------------------------------

    BASE_URL = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434/api/generate",
    ).strip()

    HEALTH_URL = os.getenv(
        "OLLAMA_HEALTH_URL",
        "http://localhost:11434",
    ).strip()

    MODEL = os.getenv(
        "OLLAMA_MODEL",
        "llama3.2",
    ).strip()

    # -------------------------------------------------------
    # Ollama timeout configuration
    # -------------------------------------------------------

    # Increased from 120 seconds to 300 seconds to allow
    # additional processing time for structured extraction
    # and longer document-specific prompts.

    TIMEOUT = int(
        os.getenv(
            "OLLAMA_TIMEOUT",
            "300",
        )
    )

    # Retain the existing connection timeout.
    # This controls connection establishment, not the
    # time allowed for LLM response generation.

    CONNECT_TIMEOUT = float(
        os.getenv(
            "OLLAMA_CONNECT_TIMEOUT",
            "3",
        )
    )

    # Used as fallbacks when the configured endpoint
    # is unreachable.

    FALLBACK_BASE_URLS = (
        "http://localhost:11434/api/generate",
        "http://host.docker.internal:11434/api/generate",
    )

    # -------------------------------------------------------
    # URL Helpers
    # -------------------------------------------------------

    @classmethod
    def _unique_urls(cls, urls):
        """
        Return non-empty URLs without duplicates,
        preserving order.
        """

        result = []

        for url in urls:
            if url and url not in result:
                result.append(url)

        return result

    @classmethod
    def _generate_urls(cls):
        """
        Return candidate Ollama generation endpoints.
        """

        urls = [
            cls.BASE_URL,
            *cls.FALLBACK_BASE_URLS,
        ]

        normalized = []

        for url in urls:

            if not url:
                continue

            url = url.rstrip("/")

            if not url.endswith("/api/generate"):
                url += "/api/generate"

            normalized.append(url)

        return cls._unique_urls(normalized)

    @classmethod
    def _health_urls(cls):
        """
        Return candidate Ollama server addresses.
        """

        urls = [cls.HEALTH_URL]

        for generate_url in cls._generate_urls():

            parsed = urlsplit(generate_url)

            path = parsed.path

            if path.endswith("/api/generate"):
                path = path[:-len("/api/generate")]

            root_url = urlunsplit(
                (
                    parsed.scheme,
                    parsed.netloc,
                    path.rstrip("/"),
                    "",
                    "",
                )
            )

            urls.append(root_url)

        return cls._unique_urls(urls)

    # -------------------------------------------------------
    # Generate Response
    # -------------------------------------------------------

    @classmethod
    def generate(cls, prompt: str) -> str:
        """
        Send a prompt to Ollama and return its
        generated response.

        Tries configured and fallback endpoints when
        a connection cannot be established.

        Connection timeout:
            Controls how long to wait while establishing
            a connection to Ollama.

        Read timeout:
            Controls how long to wait for response data
            from Ollama.
        """

        if not prompt or not prompt.strip():

            raise ValueError(
                "Prompt cannot be empty."
            )

        if not cls.MODEL:

            raise RuntimeError(
                "OLLAMA_MODEL is not configured."
            )

        payload = {
            "model": cls.MODEL,
            "prompt": prompt,
            "stream": False,
        }

        connection_errors = []

        for url in cls._generate_urls():

            try:

                response = requests.post(
                    url,
                    json=payload,
                    timeout=(
                        cls.CONNECT_TIMEOUT,
                        cls.TIMEOUT,
                    ),
                )

                response.raise_for_status()

                # -------------------------------------------
                # Parse Ollama response
                # -------------------------------------------

                try:

                    data = response.json()

                except ValueError as exc:

                    raise RuntimeError(
                        "Ollama returned an invalid JSON response."
                    ) from exc

                if not isinstance(data, dict):

                    raise RuntimeError(
                        "Ollama returned an unexpected "
                        "response format."
                    )

                result = data.get(
                    "response",
                    "",
                )

                if result is None:
                    result = ""

                return str(result).strip()

            # -----------------------------------------------
            # Connection timeout
            # -----------------------------------------------

            except requests.exceptions.ConnectTimeout as exc:

                connection_errors.append(
                    f"{url}: {exc}"
                )

            # -----------------------------------------------
            # Connection failure
            # -----------------------------------------------

            except requests.exceptions.ConnectionError as exc:

                connection_errors.append(
                    f"{url}: {exc}"
                )

            # -----------------------------------------------
            # Ollama response timeout
            # -----------------------------------------------

            except requests.exceptions.Timeout as exc:

                raise RuntimeError(
                    f"Ollama request timed out at {url}. "
                    f"Configured read timeout: "
                    f"{cls.TIMEOUT} seconds. "
                    "Increase OLLAMA_TIMEOUT if additional "
                    "model processing time is required."
                ) from exc

            # -----------------------------------------------
            # HTTP response error
            # -----------------------------------------------

            except requests.exceptions.HTTPError as exc:

                raise RuntimeError(
                    f"Ollama HTTP error at {url}: {exc}"
                ) from exc

            # -----------------------------------------------
            # Other request errors
            # -----------------------------------------------

            except requests.exceptions.RequestException as exc:

                raise RuntimeError(
                    f"Ollama request failed at {url}: {exc}"
                ) from exc

        # ---------------------------------------------------
        # All configured endpoints failed to connect
        # ---------------------------------------------------

        attempted = "; ".join(
            self_url
            for self_url in connection_errors
        )

        raise RuntimeError(
            "Cannot connect to Ollama. Tried these endpoints: "
            f"{attempted}. Ensure Ollama is running and reachable "
            "from the current environment. Configure "
            "OLLAMA_BASE_URL if needed."
        )

    # -------------------------------------------------------
    # Backward Compatibility
    # -------------------------------------------------------

    @classmethod
    def generate_response(
        cls,
        prompt: str,
    ) -> str:
        """
        Backward-compatible wrapper for existing callers.
        """

        return cls.generate(prompt)

    # -------------------------------------------------------
    # Health Check
    # -------------------------------------------------------

    @classmethod
    def is_available(cls) -> bool:
        """
        Return True if an Ollama server responds successfully.
        """

        for base_url in cls._health_urls():

            tags_url = (
                f"{base_url.rstrip('/')}/api/tags"
            )

            try:

                response = requests.get(
                    tags_url,
                    timeout=cls.CONNECT_TIMEOUT,
                )

                if response.status_code < 500:
                    return True

            except requests.exceptions.RequestException:

                continue

        return False