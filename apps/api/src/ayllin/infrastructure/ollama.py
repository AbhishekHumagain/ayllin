"""Bounded local Ollama chat adapter. Never pulls models or falls back to cloud inference."""

import ipaddress
import json
import os
import threading
from urllib.parse import urlsplit

import httpx

from ayllin.domain.errors import ApplicationError

_generation = threading.BoundedSemaphore(1)
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "source_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["answer", "source_ids"],
    "additionalProperties": False,
}


def settings():
    origin = os.environ.get("AYLLIN_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.environ.get("AYLLIN_OLLAMA_MODEL", "qwen3:4b").strip()
    parsed = urlsplit(origin)
    local = parsed.hostname in {
        "localhost",
        "127.0.0.1",
        "::1",
        "ayllin-ollama",
        "host.docker.internal",
    }
    try:
        local = local or ipaddress.ip_address(parsed.hostname or "").is_private
    except ValueError:
        pass
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or (parsed.scheme == "http" and not local)
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
        or not model
        or len(model) > 100
        or any(c.isspace() for c in model)
        or "cloud" in model.lower()
    ):
        raise ApplicationError("Check the server's local Ollama URL and model configuration.", 503)
    return origin, model


class OllamaModel:
    def __init__(self, transport=None):
        self.transport = transport

    def _request(self, method, path, body=None, timeout=5):
        origin, _ = settings()
        with httpx.Client(
            base_url=origin,
            transport=self.transport,
            timeout=httpx.Timeout(timeout, connect=3),
            follow_redirects=False,
            trust_env=False,
        ) as client:
            with client.stream(method, path, json=body) as response:
                if response.status_code != 200:
                    raise ApplicationError(
                        "Ollama could not answer. Check that the configured model is installed.",
                        503,
                    )
                chunks = bytearray()
                for chunk in response.iter_bytes():
                    chunks.extend(chunk)
                    if len(chunks) > 262144:
                        raise ApplicationError("Ollama response exceeded the size limit.", 502)
                return json.loads(chunks)

    def status(self):
        try:
            _, model = settings()
            result = self._request("GET", "/api/tags")
            installed = any(m.get("name") == model for m in result.get("models", []))
            return {
                "ready": installed,
                "model": model,
                "message": "Ollama is ready."
                if installed
                else "Install the configured model on the Ollama host.",
            }
        except (ApplicationError, httpx.HTTPError, ValueError, TypeError, AttributeError):
            return {
                "ready": False,
                "model": os.environ.get("AYLLIN_OLLAMA_MODEL", "qwen3:4b"),
                "message": "Ollama is unavailable. Check the server's Ollama configuration.",
            }

    def complete(self, messages, source_ids=None):
        if not _generation.acquire(blocking=False):
            raise ApplicationError(
                "Ayllin is answering another question. Please try again shortly.", 429
            )
        try:
            _, model = settings()
            schema = json.loads(json.dumps(ANSWER_SCHEMA))
            if source_ids is not None:
                schema["properties"]["source_ids"]["items"]["enum"] = source_ids
            result = self._request(
                "POST",
                "/api/chat",
                {
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "think": False,
                    "format": schema,
                    "keep_alive": "5m",
                    "options": {"temperature": 0.2, "num_ctx": 8192, "num_predict": 600},
                },
                timeout=75,
            )
            message = result.get("message", {})
            if (
                not result.get("done")
                or message.get("role") != "assistant"
                or message.get("tool_calls")
            ):
                raise ValueError("Unexpected model response")
            content = json.loads(message["content"])
            if not isinstance(content, dict):
                raise ValueError("Expected object")
            return content
        except httpx.TimeoutException:
            raise ApplicationError(
                "Ollama took too long. Try a shorter question or a smaller local model.", 504
            ) from None
        except httpx.HTTPError:
            raise ApplicationError(
                "Cannot reach Ollama. Check the local model service.", 503
            ) from None
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ApplicationError(
                "Ollama returned an invalid response. Please retry.", 502
            ) from None
        finally:
            _generation.release()
