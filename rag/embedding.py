"""Embedding modeli. Uc sistem de ayni modeli kullanir (DEFAULT_MODEL)."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ModelSpec:
    name: str
    revision: str  # Hugging Face commit'i: agirliklar sonradan degisirse sonuclar degismesin
    query_prefix: str = ""
    passage_prefix: str = ""


MODELS = {
    "bge-m3": ModelSpec("BAAI/bge-m3", "5617a9f61b028005a4858fdac845db406aefb181"),
    "e5-large": ModelSpec("intfloat/multilingual-e5-large", "3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3", "query: ", "passage: "),
}
DEFAULT_MODEL = "e5-large"


class Embedder:
    def __init__(self, key=DEFAULT_MODEL, device=None):
        from sentence_transformers import SentenceTransformer

        self.key, self.spec = key, MODELS[key]
        self.model = SentenceTransformer(self.spec.name, revision=self.spec.revision, device=device)
        self.device = str(self.model.device)

    def _encode(self, texts, **kwargs):
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, **kwargs), dtype=np.float32)

    def passages(self, texts, batch_size=8):
        return self._encode([self.spec.passage_prefix + t for t in texts], batch_size=batch_size, show_progress_bar=True)

    def query(self, text):
        return self._encode([self.spec.query_prefix + text], show_progress_bar=False)[0]
