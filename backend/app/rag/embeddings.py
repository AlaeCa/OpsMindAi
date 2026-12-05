import hashlib
import math
import re
from abc import ABC, abstractmethod


class BaseEmbedder(ABC):
    """Embedding provider interface."""

    dimension: int = 384

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts into float vectors."""

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


class LocalHashEmbedder(BaseEmbedder):
    """Deterministic n-gram hash embedder for offline, CI, and reproducible RAG tests."""

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dimension
            tokens = re.findall(r"[a-z0-9_]+", text.lower())
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % self.dimension
                sign = 1.0 if (digest[4] % 2 == 0) else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            vectors.append([x / norm for x in vec])
        return vectors


def get_embedder(
    provider: str = "local_hash", model_name: str = "BAAI/bge-small-en-v1.5"
) -> BaseEmbedder:
    """Return configured embedder (defaults to deterministic local_hash)."""
    if provider == "huggingface":
        try:
            from sentence_transformers import SentenceTransformer

            st_model = SentenceTransformer(model_name)

            class HFEmbedder(BaseEmbedder):
                dimension = st_model.get_sentence_embedding_dimension() or 384

                def embed_texts(self, texts: list[str]) -> list[list[float]]:
                    return [v.tolist() for v in st_model.encode(texts, normalize_embeddings=True)]

            return HFEmbedder()
        except ImportError:
            pass
    return LocalHashEmbedder()
