"""Uc sistemin ortak metin aramasi.

    retriever = load_retriever("ytu")
    hits = retriever.search("Final mazereti olur mu?", k=5)   # [Hit(chunk, score), ...]

Parca sayisi az oldugu icin yaklasik indeks (FAISS vb.) yok: her aramada butun vektorlere bakilir, sonuc kesindir.
"""
import hashlib
import json
from dataclasses import dataclass

import numpy as np

from rag.data import CORPORA, ROOT, Chunk, load_chunks
from rag.embedding import DEFAULT_MODEL, MODELS, Embedder

INDEX_DIR = ROOT / "data/index"


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


class DenseRetriever:
    def __init__(self, chunks, vectors, embedder):
        if len(chunks) != len(vectors):
            raise ValueError(f"{len(chunks)} parça için {len(vectors)} vektör var")
        self.chunks, self.vectors, self.embedder = chunks, vectors, embedder

    def search(self, query, k=5):
        scores = self.vectors @ self.embedder.query(query)  # vektorler birim uzunlukta: kosinus benzerligi
        order = np.argsort(-scores, kind="stable")[:k]
        return [Hit(self.chunks[i], float(scores[i])) for i in order]


def index_meta(corpus, model):
    """Indeksin hangi veri ve modelle kuruldugu. Biri degisirse eski indeks kullanilmaz."""
    spec = MODELS[model]
    return {
        "corpus_sha256": hashlib.sha256(CORPORA[corpus].read_bytes()).hexdigest(),
        "model": spec.name,
        "revision": spec.revision,
    }


def build_index(corpus, embedder):
    folder = INDEX_DIR / f"{corpus}-{embedder.key}"
    vectors = embedder.passages([c.text for c in load_chunks(corpus)])
    folder.mkdir(parents=True, exist_ok=True)
    np.save(folder / "vectors.npy", vectors)
    (folder / "meta.json").write_text(json.dumps(index_meta(corpus, embedder.key), indent=2))
    return folder


def load_retriever(corpus="ytu", model=DEFAULT_MODEL, embedder=None):
    folder = INDEX_DIR / f"{corpus}-{model}"
    meta = folder / "meta.json"
    if not meta.exists() or json.loads(meta.read_text()) != index_meta(corpus, model):
        raise SystemExit(f"{folder.name} indeksi yok veya veri değişmiş. Önce: python scripts/build_index.py {corpus} --model {model}")
    return DenseRetriever(load_chunks(corpus), np.load(folder / "vectors.npy"), embedder or Embedder(model))
