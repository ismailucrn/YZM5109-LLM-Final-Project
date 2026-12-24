"""Aramayi modelden bagimsiz olcer: dogru parca ilk k sonucta mi?

Kullanim (depo kokunden): python scripts/eval_search.py [--model bge-m3] [--misses]

- ytu: scripts/deneme_sorulari.jsonl. `evidence` listesindeki parcalardan herhangi biri yeterlidir.
- hotpotqa: her sorunun iki dayanak paragrafi vardir. "ikisi de" ikisinin birden bulunma oranidir.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.data import ROOT, read_jsonl
from rag.embedding import DEFAULT_MODEL, MODELS, Embedder
from rag.search import load_retriever

KS = (1, 3, 5, 10, 20)

p = argparse.ArgumentParser()
p.add_argument("--model", choices=MODELS, default=DEFAULT_MODEL)
p.add_argument("--misses", action="store_true", help="ilk 5'te bulunamayan YTÜ sorularını yaz")
args = p.parse_args()
embedder = Embedder(args.model)


def ranked(corpus, questions):
    retriever = load_retriever(corpus, args.model, embedder)
    known = {c.id for c in retriever.chunks}
    for q in questions:
        if unknown := set(q["evidence"]) - known:
            raise SystemExit(f"{q['id']}: olmayan parça {unknown}")
        yield q, [h.chunk.id for h in retriever.search(q["question"], max(KS))]


def report(name, scores):
    print(f"{name:<22}" + "  ".join(f"@{k}: {100 * sum(s[k] for s in scores) / len(scores):5.1f}" for k in KS))


print(f"{args.model} (%)")
rows = list(ranked("ytu", read_jsonl(ROOT / "scripts/deneme_sorulari.jsonl")))
report(f"ytu ({len(rows)} soru)", [{k: bool(set(q["evidence"]) & set(ids[:k])) for k in KS} for q, ids in rows])
if args.misses:
    for q, ids in rows:
        if not set(q["evidence"]) & set(ids[:5]):
            print(f"  {q['id']} {q['question']}\n     beklenen {q['evidence']}, gelen {ids[:5]}")

hotpot = [{**q, "evidence": sorted({s["doc_id"] for s in q["supporting_facts"]})}
          for q in read_jsonl(ROOT / "data/hotpotqa/questions.jsonl")]
rows = list(ranked("hotpotqa", hotpot))
report(f"hotpotqa ({len(rows)}), en az biri", [{k: bool(set(q["evidence"]) & set(ids[:k])) for k in KS} for q, ids in rows])
report("hotpotqa, ikisi de", [{k: set(q["evidence"]) <= set(ids[:k]) for k in KS} for q, ids in rows])
