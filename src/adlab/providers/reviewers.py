"""The language models ``adlab review`` may ask: Anthropic's API, or an Ollama server (ADR-0050).

Each is one HTTPS request with the standard library. Neither gets a tool, so whatever a report tells
the model, the only thing it can do is answer.
"""

from __future__ import annotations

import json
import os
import ssl
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from ipaddress import ip_address
from typing import TYPE_CHECKING, TypeVar
from urllib.parse import urlsplit

from pydantic import BaseModel, ValidationError

from adlab.engine.ports import ModelAnswer
from adlab.errors import ProviderError
from adlab.validation.gates import keep_one_line

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

KEY_VARIABLE = "ADLAB_REVIEWER_KEY"
CLAUDE_HOST = "api.anthropic.com"
CLAUDE_VERSION = "2026-10-21"
# A report about attacks may be declined by the model's safeguards: the API then asks the model it
# recommends for that, in the same request.
CLAUDE_FALLBACK = "server-side-fallback-2026-07-01"
CLAUDE_WITHOUT_FALLBACK = "claude-haiku-"  # these models refuse the parameter
CLAUDE_FINISHED = "end_turn"
OLLAMA_FINISHED = "stop"
OLLAMA_CLOUD = "Ollama's cloud (ollama.com)"
MAX_ANSWER_TOKENS = 16_000  # what the model thinks counts too
CHARACTERS_PER_TOKEN = 3  # a careful guess, for text with many names and numbers
TIMEOUT_SECONDS = 600
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
HTTP_OK = 200

ResponseT = TypeVar("ResponseT", bound=BaseModel)


class _Block(BaseModel):
    type: str
    text: str = ""


class _ClaudeMessage(BaseModel):
    model: str
    stop_reason: str
    content: list[_Block]


class _ClaudeProblem(BaseModel):
    type: str
    message: str


class _ClaudeError(BaseModel):
    error: _ClaudeProblem


class _OllamaMessage(BaseModel):
    content: str


class _OllamaAnswer(BaseModel):
    model: str
    done_reason: str
    message: _OllamaMessage


class _OllamaError(BaseModel):
    error: str


class ClaudeReviewer:
    """A model behind Anthropic's Messages API."""

    recipient = f"Anthropic ({CLAUDE_HOST})"

    def __init__(
        self, model: str, key: str, connect: Callable[[], HTTPConnection] | None = None
    ) -> None:
        self._model = model
        self._connect = connect or _connect_to(f"https://{CLAUDE_HOST}")
        self._headers = {
            "Content-Type": "application/json",
            "x-api-key": key,
            "anthropic-version": CLAUDE_VERSION,
        }
        self._fallbacks: dict[str, object] = {}
        if not model.startswith(CLAUDE_WITHOUT_FALLBACK):
            self._headers["anthropic-beta"] = CLAUDE_FALLBACK
            self._fallbacks["fallbacks"] = "default"

    @classmethod
    def from_environment(cls, model: str) -> ClaudeReviewer:
        """Build the client with the reviewer's own key.

        Args:
            model: The model's id.

        Returns:
            The client.

        Raises:
            ProviderError: If the key is not in the environment.
        """
        key = os.environ.get(KEY_VARIABLE)
        if not key:
            msg = f"{KEY_VARIABLE} is not set; see docs/guides/command-line.md, the review"
            raise ProviderError(msg)
        return cls(model, key)

    def ask(self, instructions: str, material: str, schema: Mapping[str, object]) -> ModelAnswer:
        """Ask once, for JSON that follows a schema.

        Args:
            instructions: What the model has to do.
            material: What it has to look at.
            schema: The JSON Schema of the answer.

        Returns:
            The answer, and the model that wrote it.

        Raises:
            ProviderError: If the API cannot be reached or refuses, or the answer is not finished.
        """
        body = {
            "model": self._model,
            "max_tokens": MAX_ANSWER_TOKENS,
            "system": instructions,
            "messages": [{"role": "user", "content": material}],
            "output_config": {
                "effort": "medium",
                "format": {"type": "json_schema", "schema": dict(schema)},
            },
        } | self._fallbacks
        status, content = _post(self._connect, "/v1/messages", self._headers, body, self.recipient)
        if status != HTTP_OK:
            problem = _read(content, _ClaudeError, self.recipient, status).error
            raise _refuse(self.recipient, status, f"{problem.type}: {problem.message}")
        message = _read(content, _ClaudeMessage, self.recipient)
        _require_finished(message.stop_reason, CLAUDE_FINISHED)
        texts = [block.text for block in message.content if block.type == "text"]
        return ModelAnswer(texts[-1] if texts else "", message.model)


class OllamaReviewer:
    """A model behind an Ollama server."""

    def __init__(
        self, model: str, url: str, connect: Callable[[], HTTPConnection] | None = None
    ) -> None:
        self._model = model
        self._url = url
        self._connect = connect or _connect_to(url)

    @property
    def recipient(self) -> str:
        """Who outside the operator's network gets what it is sent; empty if nobody does."""
        # The server passes these on: only the model's name tells.
        if self._model.rpartition(":")[2].endswith("cloud"):
            return OLLAMA_CLOUD
        host = urlsplit(self._url).hostname or ""
        return "" if _is_at_home(host) else host

    def ask(self, instructions: str, material: str, schema: Mapping[str, object]) -> ModelAnswer:
        """Ask once, for JSON that follows a schema.

        Args:
            instructions: What the model has to do.
            material: What it has to look at.
            schema: The JSON Schema of the answer.

        Returns:
            The answer, and the model that wrote it.

        Raises:
            ProviderError: If the server cannot be reached or refuses, or the answer is not
                finished.
        """
        asked = (len(instructions) + len(material)) // CHARACTERS_PER_TOKEN
        body = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": material},
            ],
            "format": dict(schema),
            "stream": False,
            # By default the server forgets the start of what does not fit, and says nothing.
            "truncate": False,
            "shift": False,
            "options": {"num_ctx": asked + MAX_ANSWER_TOKENS, "temperature": 0},
        }
        server = f"the Ollama server at {urlsplit(self._url).hostname}"
        headers = {"Content-Type": "application/json"}
        status, content = _post(self._connect, "/api/chat", headers, body, server)
        if status != HTTP_OK:
            raise _refuse(server, status, _read(content, _OllamaError, server, status).error)
        answer = _read(content, _OllamaAnswer, server)
        _require_finished(answer.done_reason, OLLAMA_FINISHED)
        return ModelAnswer(answer.message.content, answer.model)


def _is_at_home(host: str) -> bool:
    """Tell whether an address is of this machine or of a private network."""
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_private
    except ValueError:
        return False  # a name may lead anywhere


def _connect_to(url: str) -> Callable[[], HTTPConnection]:
    address = urlsplit(url)
    host, port = address.hostname or "", address.port
    if address.scheme == "https":
        context = ssl.create_default_context()
        return lambda: HTTPSConnection(host, port, timeout=TIMEOUT_SECONDS, context=context)
    return lambda: HTTPConnection(host, port, timeout=TIMEOUT_SECONDS)


def _post(
    connect: Callable[[], HTTPConnection],
    path: str,
    headers: Mapping[str, str],
    body: Mapping[str, object],
    who: str,
) -> tuple[int, bytes]:
    try:
        connection = connect()
        try:
            connection.request("POST", path, json.dumps(body).encode(), dict(headers))
            response = connection.getresponse()
            return response.status, response.read(MAX_RESPONSE_BYTES)
        finally:
            connection.close()
    except TimeoutError as exc:
        msg = f"{who} did not answer within {TIMEOUT_SECONDS // 60} minutes"
        raise ProviderError(msg) from exc
    except (OSError, HTTPException) as exc:
        msg = f"cannot reach {who}: {exc}"
        raise ProviderError(msg) from exc


def _read(content: bytes, model: type[ResponseT], who: str, status: int = HTTP_OK) -> ResponseT:
    try:
        return model.model_validate_json(content)
    except ValidationError as exc:
        msg = f"{who} gave an unexpected answer (HTTP {status})"
        raise ProviderError(msg) from exc


def _refuse(who: str, status: int, reason: str) -> ProviderError:
    return ProviderError(f"{who} refused the request: {status} {keep_one_line(reason)}")


def _require_finished(reason: str, finished: str) -> None:
    """Refuse an answer that was cut or declined: half a review looks like a whole one."""
    if reason != finished:
        msg = f"the model did not finish the review ({keep_one_line(reason)}); try again"
        raise ProviderError(msg)
