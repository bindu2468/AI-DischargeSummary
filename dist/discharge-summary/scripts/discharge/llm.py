# =============================================================================
#  Filename: llm.py
#
#  Short Description: Two interchangeable LLM backends: an offline mock with planted
#                     mistakes, and an OpenRouter client with zero data retention.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Two interchangeable LLM backends.

MockLLM is the default: deterministic, offline, no API key. Its draft for
Harold Brennan contains planted mistakes for your verifier to catch.

OpenRouterLLM is the stretch goal. Use it only with the synthetic charts in
this kit; never send real patient data to any model endpoint.
"""

import json
import os
import time
import urllib.request
from typing import Any, Protocol

from loguru import logger


class LLMResponseError(RuntimeError):
    """The model endpoint answered, but not with a usable completion."""


class LLM(Protocol):
    """Anything that turns a system prompt and a user prompt into text."""

    def complete(self, *, system: str, user: str) -> str:
        """Return the model's completion for the two prompts."""
        ...


_CANNED: dict[str, str] = {
    "RB-1042": (
        "The patient was admitted with acute decompensated heart failure and treated "
        "with IV furosemide, with good diuresis [N1][N3]. "
        "Ceftriaxone was started for possible pneumonia and stopped on hospital day 2 "
        "after a low procalcitonin and a clear chest X-ray [N2]. "
        "Lisinopril was held for an acute kidney injury, with creatinine peaking at 1.6 [N2]. "
        "He was transitioned to oral furosemide on the day of discharge and is euvolemic. "
        "Potassium was repleted orally for a level of 3.2 [N7]. "
        "He should continue ceftriaxone to complete a 5-day course [N4]. "
        "Lisinopril remains on hold until cardiology follow-up [N4]."
    ),
    "RB-2217": (
        "The patient was admitted with left lower-leg cellulitis and treated with "
        "IV cefazolin [N1]. "
        "Metformin was held for IV contrast and resumed at the home dose once creatinine "
        "was normal [N1][N3]. "
        "She was switched to oral cephalexin to complete 7 days of antibiotics in total [N3]. "
        "She will continue cephalexin along with her home metformin and amlodipine [N3]. "
        "She is walking without difficulty and is stable for discharge [N4]."
    ),
}


class MockLLM:
    """Return a fixed draft per patient. The patient id must appear in the user prompt."""

    def complete(self, *, system: str, user: str) -> str:
        """Return the canned draft for the patient named in the user prompt.

        Args:
            system: Ignored; present to satisfy the LLM protocol.
            user: The user prompt, which must contain a known patient id.

        Returns:
            The canned draft.

        Raises:
            KeyError: No canned draft exists for the patient in the prompt.
        """
        for patient_id, draft in _CANNED.items():
            if patient_id in user:
                return draft
        raise KeyError("MockLLM has no canned draft for this patient")


class OpenRouterLLM:
    """Chat-completions call through OpenRouter, with zero data retention requested.

    Needs OPENROUTER_API_KEY in the environment, and OPENROUTER_MODEL unless a
    model is passed in. Temperature and seed are explicit so runs can be compared.
    """

    URL = "https://openrouter.ai/api/v1/chat/completions"

    def __init__(
        self,
        *,
        model: str | None = None,
        timeout_s: float = 60.0,
        temperature: float = 0.0,
        seed: int | None = 0,
    ) -> None:
        """Configure the client.

        Args:
            model: OpenRouter model id; defaults to $OPENROUTER_MODEL.
            timeout_s: Seconds to wait for the endpoint.
            temperature: Sampling temperature; 0 for the most repeatable drafts.
            seed: Sampling seed, where the provider honors one; None to omit it.

        Raises:
            RuntimeError: The API key or the model id is missing.
            ValueError: timeout_s is not positive.
        """
        api_key = os.environ.get("OPENROUTER_API_KEY")
        chosen_model = model or os.environ.get("OPENROUTER_MODEL")
        if not api_key or not chosen_model:
            raise RuntimeError(
                "Set OPENROUTER_API_KEY and OPENROUTER_MODEL to use --llm openrouter"
            )
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        self.api_key: str = api_key
        self.model: str = chosen_model
        self.timeout_s = timeout_s
        self.temperature = temperature
        self.seed = seed

    def _body(self, *, system: str, user: str) -> dict[str, Any]:
        """Build the request body; zero data retention is not optional."""
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "provider": {"zdr": True, "data_collection": "deny"},
        }
        if self.seed is not None:
            body["seed"] = self.seed
        return body

    def complete(self, *, system: str, user: str) -> str:
        """Send the prompts to OpenRouter and return the completion.

        Args:
            system: The system prompt.
            user: The user prompt (synthetic charts only).

        Returns:
            The completion text, stripped.

        Raises:
            LLMResponseError: The response carries no completion.
        """
        request = urllib.request.Request(
            self.URL,
            data=json.dumps(self._body(system=system, user=user)).encode(),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
            payload: dict[str, Any] = json.load(response)
        logger.info(
            "openrouter model={} temperature={} seed={} latency_s={:.2f}",
            self.model,
            self.temperature,
            self.seed,
            time.perf_counter() - started,
        )
        try:
            content: str = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise LLMResponseError(f"no completion in the response: {payload!r}") from error
        return content.strip()
