"""Parcalari embedding'e cevirip data/index altina yazar.

Kullanim (depo kokunden): python scripts/build_index.py [ytu] [hotpotqa] [--model bge-m3]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.embedding import DEFAULT_MODEL, MODELS, Embedder
from rag.search import build_index

p = argparse.ArgumentParser()
p.add_argument("corpora", nargs="*", default=["ytu", "hotpotqa"])
p.add_argument("--model", choices=MODELS, default=DEFAULT_MODEL)
args = p.parse_args()
embedder = Embedder(args.model)
for corpus in args.corpora:
    print(corpus, "->", build_index(corpus, embedder))
