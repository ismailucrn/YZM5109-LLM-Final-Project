"""Aramayi modelden bagimsiz olcer: dogru parca ilk k sonucta mi?

Kullanim (depo kokunden): python scripts/eval_search.py [--model bge-m3] [--misses] [--contextual]

- ytu: scripts/deneme_sorulari.jsonl. `evidence` listesindeki parcalardan herhangi biri yeterlidir.
- --contextual: yalnizca ytu, baglamsiz ve baglamli indeks yan yana. Sirasi degisen sorulari da yazar.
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
p.add_argument("--contextual", action="store_true", help="YTÜ'de bağlamlı ve bağlamsız aramayı karşılaştır")
args = p.parse_args()
embedder = Embedder(args.model)


def ranked(corpus, questions, contextual=False):
    retriever = load_retriever(corpus, args.model, embedder, contextual)
    known = {c.id for c in retriever.chunks}
    for q in questions:
        if unknown := set(q["evidence"]) - known:
            raise SystemExit(f"{q['id']}: olmayan parça {unknown}")
        yield q, [h.chunk.id for h in retriever.search(q["question"], len(retriever.chunks))]


def report(name, scores):
    print(f"{name:<24}" + "  ".join(f"@{k}: {100 * sum(s[k] for s in scores) / len(scores):5.1f}" for k in KS))


def first_rank(q, ids):
    return min(ids.index(e) for e in q["evidence"]) + 1


def eval_ytu(contextual=False):
    rows = list(ranked("ytu", read_jsonl(ROOT / "scripts/deneme_sorulari.jsonl"), contextual))
    ranks = {q["id"]: first_rank(q, ids) for q, ids in rows}
    report(f"ytu{', bağlamlı' if contextual else ''} ({len(rows)} soru)", [{k: r <= k for k in KS} for r in ranks.values()])
    if args.misses:
        for q, ids in rows:
            if ranks[q["id"]] > 5:
                print(f"  {q['id']} {q['question']}\n     beklenen {q['evidence']}, gelen {ids[:5]}")
    return rows, ranks


print(f"{args.model} (%)")
rows, plain = eval_ytu()
if args.contextual:
    _, contextual = eval_ytu(contextual=True)
    print("\nDoğru parçanın sırası, bağlamsız -> bağlamlı (değişenler):")
    for q, _ in rows:
        if plain[q["id"]] != contextual[q["id"]]:
            print(f"  {plain[q['id']]:>3} -> {contextual[q['id']]:<3} {q['id']} {q['question']}")
    raise SystemExit

hotpot = [{**q, "evidence": sorted({s["doc_id"] for s in q["supporting_facts"]})}
          for q in read_jsonl(ROOT / "data/hotpotqa/questions.jsonl")]
rows = list(ranked("hotpotqa", hotpot))
report(f"hotpotqa ({len(rows)}), en az biri", [{k: bool(set(q["evidence"]) & set(ids[:k])) for k in KS} for q, ids in rows])
report("hotpotqa, ikisi de", [{k: set(q["evidence"]) <= set(ids[:k]) for k in KS} for q, ids in rows])
