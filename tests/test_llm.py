# =============================================================================
#  Filename: test_llm.py
#
#  Short Description: Checks on the two LLM backends. These pass from the
#                     start: llm.py is already built. No network is used.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""LLM-backend checks; run with uv run pytest tests/test_llm.py."""

import io
import json
import urllib.request
from collections.abc import Callable
from typing import Any

import pytest

from discharge.llm import LLMResponseError, MockLLM, OpenRouterLLM


class _FakeResponse(io.BytesIO):
    """A urlopen result that works as a context manager, as the real one does."""

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @staticmethod
    def urlopen(
        *, payload: dict[str, Any], sent: list[dict[str, Any]]
    ) -> Callable[..., "_FakeResponse"]:
        """Stand in for urllib.request.urlopen and record the request body."""

        # Positional by urllib.request.urlopen: called as urlopen(request, timeout=...).
        def fake(request: urllib.request.Request, timeout: float) -> _FakeResponse:
            assert isinstance(request.data, bytes)
            sent.append(json.loads(request.data))
            return _FakeResponse(json.dumps(payload).encode())

        return fake


@pytest.fixture
def openrouter(*, monkeypatch: pytest.MonkeyPatch) -> OpenRouterLLM:
    """Return a client configured from a fake environment."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "test/model")
    return OpenRouterLLM(seed=7)


def test_mock_refuses_an_unknown_patient() -> None:
    with pytest.raises(KeyError):
        MockLLM().complete(system="s", user="Patient RB-0000")


def test_openrouter_needs_key_and_model(*, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    with pytest.raises(RuntimeError):
        OpenRouterLLM()


def test_openrouter_refuses_a_non_positive_timeout(*, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    with pytest.raises(ValueError, match="timeout"):
        OpenRouterLLM(model="test/model", timeout_s=0)


def test_openrouter_asks_for_zero_retention_and_sends_the_seed(
    *, openrouter: OpenRouterLLM, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[dict[str, Any]] = []
    payload = {"choices": [{"message": {"content": "  A draft [N1].  "}}]}
    opener = _FakeResponse.urlopen(payload=payload, sent=sent)
    monkeypatch.setattr(urllib.request, "urlopen", opener)
    assert openrouter.complete(system="s", user="u") == "A draft [N1]."
    assert sent[0]["provider"] == {"zdr": True, "data_collection": "deny"}
    assert sent[0]["seed"] == 7
    assert sent[0]["temperature"] == 0.0


def test_openrouter_omits_the_seed_when_none(*, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    client = OpenRouterLLM(model="test/model", seed=None)
    sent: list[dict[str, Any]] = []
    payload = {"choices": [{"message": {"content": "x"}}]}
    opener = _FakeResponse.urlopen(payload=payload, sent=sent)
    monkeypatch.setattr(urllib.request, "urlopen", opener)
    client.complete(system="s", user="u")
    assert "seed" not in sent[0]


def test_openrouter_without_a_completion_raises(
    *, openrouter: OpenRouterLLM, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[dict[str, Any]] = []
    payload = {"error": {"message": "rate limited"}}
    opener = _FakeResponse.urlopen(payload=payload, sent=sent)
    monkeypatch.setattr(urllib.request, "urlopen", opener)
    with pytest.raises(LLMResponseError):
        openrouter.complete(system="s", user="u")
