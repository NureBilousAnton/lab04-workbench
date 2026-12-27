import hashlib
import math
import re
from typing import Protocol

from google import genai
from google.genai import types


class Embedder(Protocol):
    name: str
    calls: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


def normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0

    return [x / norm for x in vector]


class GeminiEmbedder:
    def __init__(self, model: str, dim: int):
        self.model = model
        self.dim = dim
        self.name = f"{model}:{dim}"
        self.calls = 0

        retry = types.HttpRetryOptions(attempts=6, initial_delay=5, max_delay=60)
        self.client = genai.Client(http_options=types.HttpOptions(retry_options=retry))

    def embed(self, texts: list[str], task: str) -> list[list[float]]:
        self.calls += 1
        response = self.client.models.embed_content(
            model=self.model,
            contents=texts,
            config=types.EmbedContentConfig(task_type=task, output_dimensionality=self.dim),
        )

        # Only full-size vectors come normalized from the API.
        return [normalize(e.values) for e in response.embeddings]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self.embed([text], "RETRIEVAL_QUERY")[0]


class HashEmbedder:
    """Deterministic vectors of character trigrams: lexical similarity, no network."""

    def __init__(self, dim: int = 512):
        self.dim = dim
        self.name = f"hash-trigram:{dim}"
        self.calls = 0

    def vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for word in re.findall(r"\w+", text.lower()):
            padded = f"#{word}#"
            for i in range(len(padded) - 2):
                digest = hashlib.sha256(padded[i : i + 3].encode()).digest()
                vector[int.from_bytes(digest[:4]) % self.dim] += 1.0

        return normalize(vector)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1

        return [self.vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        self.calls += 1

        return self.vector(text)
