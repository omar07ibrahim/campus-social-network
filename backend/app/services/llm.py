"""LLM adapter: the only code that talks to a language model (ADR-02).

Works with any OpenAI-compatible chat-completions API - LM Studio, Ollama's OpenAI
endpoint, or a hosted provider - configured by LLM_BASE_URL, LLM_MODEL and LLM_API_KEY.
Tests replace it with a fake through the ``get_llm_client`` dependency.
"""

from typing import Literal, Protocol

import httpx

from app.settings import get_settings


class LLMError(Exception):
    """The model could not produce an answer in time."""

    def __init__(self, kind: Literal["timeout", "unavailable"], detail: str):
        super().__init__(detail)
        self.kind = kind
        self.detail = detail


class LLMClient(Protocol):
    """What the summary service needs from a model."""

    model: str

    def complete(self, system: str, user: str) -> str:
        """Return the model's text answer, or raise ``LLMError``."""
        ...


class OpenAICompatibleClient:
    """Calls ``POST {base_url}/chat/completions`` with a hard timeout."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "",
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self._transport = transport  # tests inject a fake transport

    def complete(self, system: str, user: str) -> str:
        """Send one system + user message and return the reply text."""
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        try:
            with httpx.Client(timeout=self.timeout, transport=self._transport) as http:
                response = http.post(
                    f"{self.base_url}/chat/completions", json=payload, headers=headers
                )
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"]
        except httpx.TimeoutException as exc:
            raise LLMError("timeout", f"The model did not answer within {self.timeout:g}s") from exc
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            # Connection refused, 4xx/5xx, or a response without the expected shape.
            raise LLMError("unavailable", "The AI model is not reachable right now") from exc


def get_llm_client() -> LLMClient | None:
    """FastAPI dependency: the configured client, or ``None`` when AI is switched off."""
    settings = get_settings()
    if not (settings.llm_base_url and settings.llm_model):
        return None
    return OpenAICompatibleClient(
        settings.llm_base_url,
        settings.llm_model,
        settings.llm_api_key,
        settings.llm_timeout_seconds,
    )
