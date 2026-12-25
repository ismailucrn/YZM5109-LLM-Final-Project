"""Parcalari embedding'e cevirip data/index altina yazar.

Kullanim (depo kokunden): python scripts/build_index.py [ytu] [hotpotqa] [--model bge-m3] [--contextual]

--contextual: baglamli ytu indeksi (ytu_chunks_contextual.jsonl gerekir). Normal indeks yerinde kalir.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.embedding import DEFAULT_MODEL, MODELS, Embedder
from rag.search import build_index

p = argparse.ArgumentParser()
p.add_argument("corpora", nargs="*")
p.add_argument("--model", choices=MODELS, default=DEFAULT_MODEL)
p.add_argument("--contextual", action="store_true")
args = p.parse_args()
corpora = args.corpora or (["ytu"] if args.contextual else ["ytu", "hotpotqa"])
embedder = Embedder(args.model)
for corpus in corpora:
    print(corpus, "->", build_index(corpus, embedder, args.contextual))
