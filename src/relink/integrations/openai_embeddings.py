from __future__ import annotations

import json
import math
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from relink.kernel.ports import EmbeddingProviderError

class OpenAICompatibleEmbeddingProvider:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        opener: Callable[..., Any] = urlopen,
    ) -> None:
        self._endpoint = f"{base_url.rstrip('/')}/embeddings"
        self._api_key = api_key
        self.model = model
        self._opener = opener

    def embed(self, text: str) -> list[float]:
        if not text.strip():
            raise EmbeddingProviderError("embedding input must not be empty")

        request = Request(
            self._endpoint,
            data=json.dumps({"model": self.model, "input": text}).encode(),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "User-Agent": "Relink/0.0.1",
            },
            method="POST",
        )
        try:
            with self._opener(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            UnicodeDecodeError,
            json.JSONDecodeError,
        ) as exc:
            raise EmbeddingProviderError("embedding request failed") from exc

        try:
            values = payload["data"][0]["embedding"]
            if not isinstance(values, list) or not values:
                raise ValueError
            vector = [float(value) for value in values]
            if any(
                isinstance(value, bool) or not math.isfinite(value)
                for value in values
            ):
                raise ValueError
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise EmbeddingProviderError(
                "embedding response is invalid"
            ) from exc
        return vector
