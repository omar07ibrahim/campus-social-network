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

    def complete(self, system: str, user: str, json_schema: dict | None = None) -> str:
        """Return the model's text answer, or raise ``LLMError``. ``json_schema`` asks the
        server to constrain the answer to that schema when it supports it."""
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

    def complete(self, system: str, user: str, json_schema: dict | None = None) -> str:
        """Send one system + user message and return the reply text.

        With ``json_schema`` the request uses OpenAI-style structured output
        (``response_format: json_schema``), which Ollama, LM Studio and OpenAI support.
        Small local models otherwise often return broken JSON. A server that rejects the
        option with 400 is asked once more without it.
        """
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload: dict = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": json_schema},
            }
        try:
            with httpx.Client(timeout=self.timeout, transport=self._transport) as http:
                url = f"{self.base_url}/chat/completions"
                response = http.post(url, json=payload, headers=headers)
                if response.status_code == 400 and "response_format" in payload:
                    payload.pop("response_format")
                    response = http.post(url, json=payload, headers=headers)
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                # Some servers send "content": null, e.g. when a reasoning model spends its whole
                # token budget thinking. Treat that as an empty reply, which the output check
                # rejects with a clear 502, instead of crashing later.
                return content if isinstance(content, str) else ""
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
