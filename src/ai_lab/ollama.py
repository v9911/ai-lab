"""Read-only diagnostics for a local Ollama server."""

from __future__ import annotations

import json
import socket
from dataclasses import dataclass
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class OllamaClientError(RuntimeError):
    """An Ollama endpoint could not be queried or returned invalid data."""


@dataclass(frozen=True, slots=True)
class OllamaStatus:
    version: str
    model_names: tuple[str, ...]


class OllamaClient:
    """Query Ollama's public version and installed-model endpoints."""

    def __init__(self, base_url: str = "http://127.0.0.1:11434", timeout: float = 3.0) -> None:
        self.base_url = self._normalize_base_url(base_url)
        if not 0.1 <= timeout <= 60:
            raise ValueError("timeout must be between 0.1 and 60 seconds")
        self.timeout = timeout

    @staticmethod
    def _normalize_base_url(base_url: str) -> str:
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base URL must be a non-empty HTTP(S) URL")
        parsed = urlsplit(base_url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("base URL must include an http:// or https:// host")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("base URL must not contain credentials, query parameters, or a fragment")
        return base_url.strip().rstrip("/")

    def _get_json(self, path: str) -> dict[str, Any]:
        request = Request(
            f"{self.base_url}{path}",
            headers={"Accept": "application/json", "User-Agent": "ai-lab-ollama-doctor/0.1"},
            method="GET",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                status = response.status
                body = response.read()
        except HTTPError as exc:
            raise OllamaClientError(f"Ollama returned HTTP {exc.code} for {path}") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise OllamaClientError(f"Timed out while requesting {path}") from exc
        except URLError as exc:
            reason = exc.reason
            if isinstance(reason, (TimeoutError, socket.timeout)):
                message = f"Timed out while requesting {path}"
            else:
                message = f"Could not connect to Ollama at {self.base_url}: {reason}"
            raise OllamaClientError(message) from exc
        except (OSError, HTTPException) as exc:
            raise OllamaClientError(f"Request to {path} failed: {exc}") from exc

        if not 200 <= status < 300:
            raise OllamaClientError(f"Ollama returned HTTP {status} for {path}")
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaClientError(f"Ollama returned invalid JSON for {path}") from exc
        if not isinstance(payload, dict):
            raise OllamaClientError(f"Ollama returned an unexpected response for {path}")
        return payload

    def inspect(self) -> OllamaStatus:
        version_payload = self._get_json("/api/version")
        tags_payload = self._get_json("/api/tags")

        version = version_payload.get("version")
        if not isinstance(version, str) or not version.strip():
            raise OllamaClientError("Ollama version response does not contain a valid version")

        models_payload = tags_payload.get("models")
        if not isinstance(models_payload, list):
            raise OllamaClientError("Ollama tags response does not contain a models list")

        model_names: list[str] = []
        for model in models_payload:
            if not isinstance(model, dict) or not isinstance(model.get("name"), str):
                raise OllamaClientError("Ollama tags response contains a model without a valid name")
            model_names.append(model["name"])

        return OllamaStatus(version=version, model_names=tuple(sorted(model_names)))
