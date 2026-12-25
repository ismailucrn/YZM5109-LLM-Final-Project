"""Advanced RAG'in arama parcalari: BM25, siralama birlestirme (RRF) ve cross-encoder.

Dense arama ortak koddan gelir (rag/search.py). Buradaki hicbir sey Naive RAG'i degistirmez.
"""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import log1p

import numpy as np

from rag.search import Hit

# Turkce ekler icin kelimenin ilk 5 harfi (F5). Kaba ama sozluk gerektirmez. Ingilizcede kapali.
STEM_LENGTH = {"ytu": 5, "hotpotqa": None}


def tokenize(text, corpus="ytu"):
    if corpus == "ytu":
        text = text.replace("İ", "i").replace("I", "ı")
    n = STEM_LENGTH[corpus]
    # Rakam iceren kelimeler (YZM5109, 2026) kesilmez, yoksa ders kodlari birbirine karisir.
    return [w if any(c.isdigit() for c in w) else w[:n] for w in re.findall(r"\w+", text.lower())]


class BM25:
    def __init__(self, texts, corpus="ytu", k1=1.5, b=0.75):
        self.corpus, self.k1, self.b, self.size = corpus, k1, b, len(texts)
        counts = [Counter(tokenize(t, corpus)) for t in texts]
        lengths = [sum(c.values()) for c in counts]
        mean = sum(lengths) / len(lengths)
        df = Counter(w for c in counts for w in c)
        self.postings = defaultdict(list)
        for i, (c, length) in enumerate(zip(counts, lengths)):
            for w, tf in c.items():
                idf = log1p((self.size - df[w] + 0.5) / (df[w] + 0.5))
                self.postings[w].append((i, idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / mean))))

    def search(self, query, k):
        """Ortak kelimesi olan parcalarin sira numaralari, en iyiden baslayarak."""
        scores = np.zeros(self.size)
        for w in set(tokenize(query, self.corpus)):
            for i, weight in self.postings.get(w, ()):
                scores[i] += weight
        return [int(i) for i in np.argsort(-scores, kind="stable")[:k] if scores[i] > 0]


def rrf(rankings, k=60):
    """Reciprocal Rank Fusion: puanlar degil siralar birlesir, olcekleri esitlemek gerekmez."""
    scores = defaultdict(float)
    for ranking in rankings:
        for rank, i in enumerate(ranking, 1):
            scores[i] += 1 / (k + rank)
    return sorted(scores.items(), key=lambda s: (-s[1], s[0]))


class HybridRetriever:
    """Dense ve BM25'ten `depth` parca alir, RRF ile birlestirir."""

    def __init__(self, dense, corpus="ytu", depth=50):
        self.dense, self.depth = dense, depth
        self.bm25 = BM25([c.index_text for c in dense.chunks], corpus)
        self.position = {c.id: i for i, c in enumerate(dense.chunks)}

    @property
    def settings(self):
        return {"depth": self.depth, "bm25": {"k1": self.bm25.k1, "b": self.bm25.b, "stem": STEM_LENGTH[self.bm25.corpus]}, "rrf_k": 60}

    def search(self, queries, k=20):
        """Bir veya birden cok sorgu. Her sorgunun dense ve BM25 siralamasi esit agirliktadir."""
        rankings = []
        for query in [queries] if isinstance(queries, str) else queries:
            rankings.append([self.position[h.chunk.id] for h in self.dense.search(query, self.depth)])
            rankings.append(self.bm25.search(query, self.depth))
        return [Hit(self.dense.chunks[i], score) for i, score in rrf(rankings)[:k]]


@dataclass(frozen=True)
class RerankerSpec:
    name: str = "BAAI/bge-reranker-v2-m3"  # cok dilli: YTÜ (Turkce) ve HotpotQA (Ingilizce) icin ayni model
    revision: str = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
    max_length: int = 1024  # en uzun YTÜ parcasi 372 kelime, 512 token'a sigmayabilir


class Reranker:
    def __init__(self, spec=RerankerSpec(), device=None):
        from sentence_transformers import CrossEncoder

        self.spec = spec
        self.model = CrossEncoder(spec.name, revision=spec.revision, max_length=spec.max_length, device=device)

    @property
    def settings(self):
        return {"model": self.spec.name, "revision": self.spec.revision, "max_length": self.spec.max_length}

    def rerank(self, question, hits, k):
        scores = self.model.predict([(question, h.chunk.index_text) for h in hits], batch_size=4, show_progress_bar=False)
        order = np.argsort(-np.asarray(scores), kind="stable")[:k]
        return [Hit(hits[i].chunk, float(scores[i])) for i in order]
