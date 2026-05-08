"""HTTP client for the local Ollama API only — no cloud fallback."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from core import config


class OllamaError(Exception):
    """Raised when Ollama returns an error or is unreachable."""

    pass


def _assert_local_base_url(base: str) -> None:
    if not config.LOCAL_ONLY:
        return
    from urllib.parse import urlparse

    parsed = urlparse(base)
    host = (parsed.hostname or "").lower()
    # Allow loopback for bare-metal runs and known private hostnames for
    # containerised setups (Docker Compose service name, Docker Desktop's
    # host gateway). These never leave the local machine / compose network.
    allowed = {"localhost", "127.0.0.1", "::1", "ollama", "host.docker.internal"}
    if host not in allowed:
        raise OllamaError(
            f"LOCAL_ONLY is enabled but OLLAMA_BASE_URL host is {host!r}; "
            f"expected one of {sorted(allowed)}."
        )


def _post_json(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    _assert_local_base_url(config.OLLAMA_BASE_URL)
    url = f"{config.OLLAMA_BASE_URL}{path}"
    body = json.dumps(payload).encode("utf-8")
    req = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(req, timeout=config.OLLAMA_REQUEST_TIMEOUT_SEC) as resp:
            raw = resp.read().decode("utf-8")
    except HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        raise OllamaError(
            f"Ollama HTTP error {e.code} at {url}. {detail or e.reason}"
        ) from e
    except URLError as e:
        raise OllamaError(
            f"Cannot reach Ollama at {config.OLLAMA_BASE_URL}. "
            "Start Ollama locally and ensure the URL in OLLAMA_BASE_URL is correct."
        ) from e
    except TimeoutError as e:
        raise OllamaError(
            f"Ollama request timed out after {config.OLLAMA_REQUEST_TIMEOUT_SEC}s."
        ) from e
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise OllamaError(f"Invalid JSON from Ollama: {raw[:500]}") from e


def chat_with_ollama(messages: list[dict], model: str | None = None) -> str:
    """
    Non-streaming chat. `messages` items must have 'role' and 'content'.
    Returns assistant plain text.
    """
    m = model or config.OLLAMA_CHAT_MODEL
    if not messages:
        raise OllamaError("No messages provided for chat.")
    data = _post_json(
        "/api/chat",
        {"model": m, "messages": messages, "stream": False},
    )
    msg = data.get("message") or {}
    content = msg.get("content")
    if content is None:
        raise OllamaError(f"Unexpected chat response shape from Ollama: {data!r}")
    return str(content).strip()


def embed_texts(texts: list[str], model: str | None = None) -> list[list[float]]:
    """Return one embedding vector per input string (dense floats)."""
    if not texts:
        return []
    m = model or config.OLLAMA_EMBED_MODEL
    data = _post_json("/api/embed", {"model": m, "input": texts})
    if "embeddings" in data:
        vecs = data["embeddings"]
        if not isinstance(vecs, list) or len(vecs) != len(texts):
            raise OllamaError(f"Ollama embeddings count mismatch: expected {len(texts)}, got {data!r}")
        return [list(map(float, v)) for v in vecs]
    if "embedding" in data:
        if len(texts) != 1:
            raise OllamaError("Single embedding returned but multiple texts were sent.")
        return [list(map(float, data["embedding"]))]
    raise OllamaError(f"Unexpected embed response from Ollama: {data!r}")
