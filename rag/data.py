"""Aranacak parcalari ve sorulari okur."""
import json
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPORA = {
    "ytu": ROOT / "data/processed/ytu_chunks.jsonl",
    "hotpotqa": ROOT / "data/hotpotqa/corpus.jsonl",
}


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str  # hem embedding'e hem modele giden metin
    meta: dict = field(default_factory=dict, compare=False)


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_chunks(corpus):
    rows = read_jsonl(CORPORA[corpus])
    if corpus == "hotpotqa":
        return [Chunk(r["doc_id"], f"{r['title']}\n{r['text']}", {"title": r["title"]}) for r in rows]
    return [Chunk(r["chunk_id"], r["metin"], {k: v for k, v in r.items() if k not in ("chunk_id", "metin")}) for r in rows]
