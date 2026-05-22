"""MiMo API client (OpenAI-compatible) — async wrapper used by all agents.

Provides a unified `chat(...)` coroutine returning {content, tokens, error}.
Exposes a deterministic mock fallback when running without an API key, so
unit tests and demos can run end-to-end without network calls.
"""

import asyncio
import hashlib
import json
import time
from typing import Optional

from openai import AsyncOpenAI


class MiMoClient:
    """Async client wrapping the MiMo (OpenAI-compatible) API."""

    def __init__(self, api_key: str, base_url: str, model: str, mock: bool = False):
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.mock = mock or api_key in ("", "demo-key", None)
        self._client: Optional[AsyncOpenAI] = None

    def _real(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(api_key=self.api_key, base_url=self.base_url)
        return self._client

    async def chat(
        self,
        messages: list[dict],
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 800,
        response_format: Optional[dict] = None,
    ) -> dict:
        """Run a chat completion and normalize the response.

        Returns: {"content": str, "tokens": {prompt,completion,total}, "error": str|None, "elapsed": float}
        """
        if self.mock:
            return self._mock(messages, system, max_tokens)

        msgs = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.extend(messages)

        start = time.time()
        try:
            kwargs = {
                "model": self.model,
                "messages": msgs,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if response_format:
                kwargs["response_format"] = response_format
            r = await self._real().chat.completions.create(**kwargs)
            content = r.choices[0].message.content or ""
            usage = r.usage
            return {
                "content": content,
                "tokens": {
                    "prompt": getattr(usage, "prompt_tokens", 0),
                    "completion": getattr(usage, "completion_tokens", 0),
                    "total": getattr(usage, "total_tokens", 0),
                },
                "error": None,
                "elapsed": round(time.time() - start, 3),
            }
        except Exception as e:
            return {
                "content": "",
                "tokens": {"prompt": 0, "completion": 0, "total": 0},
                "error": str(e),
                "elapsed": round(time.time() - start, 3),
            }

    def _mock(self, messages: list[dict], system: Optional[str], max_tokens: int) -> dict:
        """Deterministic fallback for offline runs.

        Returns plausibly-structured JSON if the system prompt asks for JSON,
        otherwise an opinionated paragraph. Hashes the input so the same case
        produces the same mock responses (handy for tests).
        """
        last_user = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"), ""
        )
        seed = int(hashlib.sha1((system or "" + last_user).encode()).hexdigest(), 16)
        wants_json = bool(system and "JSON" in system)

        if wants_json and "jurors" in (system or "").lower():
            jurors = []
            for i in range(12):
                jurors.append({
                    "id": f"J{i+1:02d}",
                    "name": f"Mock Juror {i+1}",
                    "age": 25 + (seed + i) % 50,
                    "profession": ["nurse","engineer","teacher","retail","artist","retired"][(seed+i)%6],
                    "ideology": ["progressive","conservative","libertarian","centrist","pragmatic","traditional"][(seed+i)%6],
                    "background": "Synthesized stub persona for offline mode.",
                    "bias_note": "May lean toward fairness over rules.",
                })
            payload = {"jurors": jurors}
            return {
                "content": json.dumps(payload),
                "tokens": {"prompt": 200, "completion": 600, "total": 800},
                "error": None,
                "elapsed": 0.01,
            }

        if wants_json and ("vote" in (system or "").lower() or "ballot" in (system or "").lower()):
            payload = {
                "verdict": "guilty" if seed % 2 == 0 else "not guilty",
                "confidence": 0.6 + (seed % 4) * 0.1,
                "reasoning": "Mock reasoning for offline mode.",
            }
            return {
                "content": json.dumps(payload),
                "tokens": {"prompt": 120, "completion": 80, "total": 200},
                "error": None,
                "elapsed": 0.01,
            }

        if wants_json and "verdict" in (system or "").lower():
            payload = {
                "majority_verdict": "not guilty",
                "majority_count": 8,
                "minority_count": 4,
                "majority_opinion": "Most jurors found the evidence insufficient and the harm theoretical.",
                "dissenting_opinion": "A vocal minority argued the precedent risk justifies a stricter ruling.",
                "key_turning_point": "Round 3 cross-examination on intent shifted three jurors.",
                "sentence_or_recommendation": "Recommend further public deliberation, no immediate action."
            }
            return {
                "content": json.dumps(payload),
                "tokens": {"prompt": 1500, "completion": 600, "total": 2100},
                "error": None,
                "elapsed": 0.02,
            }

        # Default: prose paragraph
        text = (
            "I have considered the case carefully. There are real arguments on "
            "both sides; my view leans toward caution while remaining open to "
            "shifting if the strongest opposing point can be answered."
        )
        return {
            "content": text,
            "tokens": {"prompt": 180, "completion": 120, "total": 300},
            "error": None,
            "elapsed": 0.01,
        }
