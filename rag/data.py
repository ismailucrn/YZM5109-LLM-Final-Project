"""Aranacak parcalari ve sorulari okur."""
import json
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPORA = {
    "ytu": ROOT / "data/processed/ytu_chunks.jsonl",
    "hotpotqa": ROOT / "data/hotpotqa/corpus.jsonl",
}
# Ayni parcalar ve her birine eklenen `baglam`. HotpotQA'da yok: her paragraf zaten tek basina bir belge.
CONTEXTUAL = {"ytu": ROOT / "data/processed/ytu_chunks_contextual.jsonl"}


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str  # modele giden metin. Baglamli aramada da degismez
    meta: dict = field(default_factory=dict, compare=False)
    context: str = ""  # contextual retrieval baglami, yalnizca aramada kullanilir

    @property
    def index_text(self):
        """Aranan metin: embedding ve BM25 bunu kullanmali."""
        return f"{self.context}\n{self.text}" if self.context else self.text


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_chunks(corpus, contextual=False):
    chunks = _load_plain(corpus)
    if not contextual:
        return chunks
    rows = read_jsonl(CONTEXTUAL[corpus])
    if [(r["chunk_id"], r["metin"]) for r in rows] != [(c.id, c.text) for c in chunks]:
        raise SystemExit(f"{CONTEXTUAL[corpus].name} ile {CORPORA[corpus].name} farklı veri sürümlerinden.")
    return [replace(c, context=r["baglam"]) for c, r in zip(chunks, rows)]


def _load_plain(corpus):
    rows = read_jsonl(CORPORA[corpus])
    if corpus == "hotpotqa":
        return [Chunk(r["doc_id"], f"{r['title']}\n{r['text']}", {"title": r["title"]}) for r in rows]
    return [Chunk(r["chunk_id"], r["metin"], {k: v for k, v in r.items() if k not in ("chunk_id", "metin")}) for r in rows]
