"""prism.py - a small Python client for CoreSight Prism.

CoreSight Prism speaks the OpenAI chat-completions API, so this client only
needs `requests`. It gives you three things:

    client = PrismClient()                 # key from PRISM_API_KEY
    client.chat("Hello")                   # -> "Hi! How can I help you today?"
    for piece in client.stream("Hello"):   # -> yields text as it arrives
        print(piece, end="")
    client.models()                        # -> [{"id": "prism", ...}]

and a Chat object that remembers the conversation:

    chat = Chat()
    chat.ask("My name is Swapnendu")
    chat.ask("What is my name?")           # it remembers

Copy this one file into your project, or install the package:
    pip install git+https://github.com/dev-stack12692/prism-chat-sdk
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Iterable, Iterator, List, Optional, Union

import requests

__version__ = "0.1.0"

DEFAULT_BASE_URL = "https://prism-gateway-proxy.tegsg1965.workers.dev/v1"
DEFAULT_MODEL = "prism"
ENV_API_KEY = "PRISM_API_KEY"
ENV_BASE_URL = "PRISM_BASE_URL"

Message = Dict[str, str]
Messages = Union[str, Iterable[Message]]


class PrismError(Exception):
    """Base class for every error this client raises."""


class PrismAPIError(PrismError):
    """The gateway answered with an error status."""

    def __init__(self, status: int, message: str, code: Optional[str] = None,
                 body: Any = None) -> None:
        self.status = status
        self.code = code
        self.body = body
        super().__init__(self._pretty(status, message, code))

    @staticmethod
    def _pretty(status: int, message: str, code: Optional[str]) -> str:
        hint = ""
        if status == 401:
            hint = (" (check your API key: pass api_key= or set PRISM_API_KEY. "
                    "A revoked key returns 401 straight away.)")
        elif status == 404:
            hint = " (check base_url ends with /v1)"
        elif status == 429:
            hint = " (rate limited, wait a moment and retry)"
        elif status >= 500:
            hint = " (the model server had a problem, retry in a few seconds)"
        code_txt = " [%s]" % code if code else ""
        return "Prism API error %s%s: %s%s" % (status, code_txt, message, hint)


def _as_messages(messages: Messages, system: Optional[str] = None) -> List[Message]:
    """Turn a string, a single message dict, or a list into a message list."""
    if isinstance(messages, str):
        out: List[Message] = [{"role": "user", "content": messages}]
    elif isinstance(messages, dict):
        out = [dict(messages)]
    else:
        out = [dict(m) for m in messages]
    if system:
        out = [{"role": "system", "content": system}] + out
    if not out:
        raise ValueError("messages cannot be empty")
    return out


class PrismClient:
    """Client for the CoreSight Prism gateway."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: str = DEFAULT_MODEL,
        timeout: float = 180.0,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.api_key = api_key or os.environ.get(ENV_API_KEY) or ""
        self.base_url = (base_url or os.environ.get(ENV_BASE_URL)
                         or DEFAULT_BASE_URL).rstrip("/")
        self.model = model
        self.timeout = timeout
        self.session = session or requests.Session()

    # ------------------------------------------------------------------ core

    def _headers(self) -> Dict[str, str]:
        if not self.api_key:
            raise PrismError(
                "No API key. Pass api_key='sk-prism-...' or set the "
                "PRISM_API_KEY environment variable."
            )
        return {
            "Authorization": "Bearer %s" % self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _url(self, path: str) -> str:
        return "%s/%s" % (self.base_url, path.lstrip("/"))

    def _error(self, response: requests.Response) -> PrismAPIError:
        message, code, body = "HTTP %s" % response.status_code, None, None
        try:
            body = response.json()
        except ValueError:
            body = response.text
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict):
                message = err.get("message") or message
                code = err.get("code") or err.get("type")
            elif isinstance(err, str):
                message = err
            elif body.get("message"):
                message = body["message"]
        elif isinstance(body, str) and body.strip():
            message = body.strip()[:300]
        return PrismAPIError(response.status_code, message, code, body)

    def _payload(self, messages: Messages, system: Optional[str],
                 stream: bool, options: Dict[str, Any]) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": options.pop("model", None) or self.model,
            "messages": _as_messages(messages, system),
            "stream": stream,
        }
        for key, value in options.items():
            if value is not None:
                payload[key] = value
        return payload

    # ---------------------------------------------------------------- public

    def models(self) -> List[Dict[str, Any]]:
        """List the models the gateway serves. Returns a list of dicts."""
        response = self.session.get(self._url("models"), headers=self._headers(),
                                    timeout=self.timeout)
        if response.status_code >= 400:
            raise self._error(response)
        data = response.json()
        if isinstance(data, dict):
            return list(data.get("data") or [])
        return list(data or [])

    def model_ids(self) -> List[str]:
        """Just the model names, e.g. ['prism']."""
        return [str(m.get("id")) for m in self.models() if m.get("id")]

    def chat(
        self,
        messages: Messages,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **options: Any,
    ) -> str:
        """Send one request and return the reply text."""
        payload = self._payload(messages, system, False, dict(
            temperature=temperature, max_tokens=max_tokens, **options))
        response = self.session.post(self._url("chat/completions"),
                                     headers=self._headers(), json=payload,
                                     timeout=self.timeout)
        if response.status_code >= 400:
            raise self._error(response)
        data = response.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise PrismError("Unexpected response from gateway: %r" % (data,))

    def chat_full(self, messages: Messages, system: Optional[str] = None,
                  **options: Any) -> Dict[str, Any]:
        """Same as chat(), but returns the whole response dict."""
        payload = self._payload(messages, system, False, dict(options))
        response = self.session.post(self._url("chat/completions"),
                                     headers=self._headers(), json=payload,
                                     timeout=self.timeout)
        if response.status_code >= 400:
            raise self._error(response)
        return response.json()

    def stream(
        self,
        messages: Messages,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **options: Any,
    ) -> Iterator[str]:
        """Send one request and yield the reply in pieces as it is written."""
        payload = self._payload(messages, system, True, dict(
            temperature=temperature, max_tokens=max_tokens, **options))
        headers = self._headers()
        headers["Accept"] = "text/event-stream"
        with self.session.post(self._url("chat/completions"), headers=headers,
                               json=payload, timeout=self.timeout,
                               stream=True) as response:
            if response.status_code >= 400:
                raise self._error(response)
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                if isinstance(line, bytes):
                    line = line.decode("utf-8", "replace")
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                chunk = line[5:].strip()
                if not chunk or chunk == "[DONE]":
                    if chunk == "[DONE]":
                        return
                    continue
                try:
                    event = json.loads(chunk)
                except ValueError:
                    continue
                if isinstance(event, dict) and event.get("error"):
                    err = event["error"]
                    if isinstance(err, dict):
                        raise PrismAPIError(200, err.get("message", "stream error"),
                                            err.get("code"))
                    raise PrismAPIError(200, str(err))
                for choice in event.get("choices") or []:
                    delta = choice.get("delta") or {}
                    text = delta.get("content")
                    if text:
                        yield text

    def ask(self, text: str, **options: Any) -> str:
        """Shortcut for a single user question."""
        return self.chat(text, **options)


class Chat:
    """A conversation that remembers what was said."""

    def __init__(self, client: Optional[PrismClient] = None,
                 system: Optional[str] = None, model: Optional[str] = None) -> None:
        self.client = client or PrismClient(model=model or DEFAULT_MODEL)
        if model:
            self.client.model = model
        self.system = system
        self.messages: List[Message] = []
        if system:
            self.messages.append({"role": "system", "content": system})

    def add(self, role: str, content: str) -> "Chat":
        """Add a message by hand (role: system, user or assistant)."""
        self.messages.append({"role": role, "content": content})
        return self

    def ask(self, text: str, **options: Any) -> str:
        """Send a user message, store the reply, and return it."""
        self.add("user", text)
        reply = self.client.chat(self.messages, **options)
        self.add("assistant", reply)
        return reply

    def stream(self, text: str, **options: Any) -> Iterator[str]:
        """Send a user message and yield the reply pieces as they arrive.

        The full reply is stored in the history once the stream finishes.
        """
        self.add("user", text)
        parts: List[str] = []
        for piece in self.client.stream(self.messages, **options):
            parts.append(piece)
            yield piece
        self.add("assistant", "".join(parts))

    def reset(self, keep_system: bool = True) -> None:
        """Forget the conversation (keeps the system prompt by default)."""
        if keep_system and self.system:
            self.messages = [{"role": "system", "content": self.system}]
        else:
            self.messages = []

    def __len__(self) -> int:
        return len(self.messages)

    def __repr__(self) -> str:
        return "Chat(messages=%d, model=%r)" % (len(self.messages), self.client.model)


__all__ = ["PrismClient", "Chat", "PrismError", "PrismAPIError",
           "DEFAULT_BASE_URL", "DEFAULT_MODEL", "__version__"]
