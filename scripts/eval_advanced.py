"""Advanced RAG'in aramasini adim adim olcer: dense, BM25, hibrit, hibrit + cross-encoder. Model sunucusu gerekmez.

Kullanim (depo kokunden): python scripts/eval_advanced.py [ytu] [hotpotqa] [--contextual] [--out data/runs/arama.json]

Sorgu yeniden yazilmaz, asil soru aranir. ytu'da kanitlardan biri, hotpotqa'da iki dayanagin ikisi de aranir.
Cross-encoder ilk 20 adayi siralar, bu yuzden @20'si hibritle aynidir.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.data import ROOT, read_jsonl
from rag.embedding import Embedder
from rag.hybrid import HybridRetriever, Reranker
from rag.search import load_retriever

KS = (1, 3, 5, 10, 20)

p = argparse.ArgumentParser()
p.add_argument("corpora", nargs="*")
p.add_argument("--contextual", action="store_true", help="yalnızca ytu")
p.add_argument("--out", help="soru başına sıralamaların yazılacağı JSON dosyası")
args = p.parse_args()


def questions(corpus):
    if corpus == "ytu":
        return read_jsonl(ROOT / "scripts/deneme_sorulari.jsonl")
    return [{**q, "evidence": sorted({s["doc_id"] for s in q["supporting_facts"]})}
            for q in read_jsonl(ROOT / "data/hotpotqa/questions.jsonl")]


def found(corpus, evidence, ids):
    return bool(set(evidence) & set(ids)) if corpus == "ytu" else set(evidence) <= set(ids)


embedder, reranker, log = Embedder(), Reranker(), {}
for corpus in args.corpora or ["ytu", "hotpotqa"]:
    dense = load_retriever(corpus, embedder=embedder, contextual=args.contextual)
    hybrid, rows, rerank_s = HybridRetriever(dense, corpus), [], 0
    for q in questions(corpus):
        candidates = hybrid.search(q["question"], 20)
        start = time.perf_counter()
        reranked = reranker.rerank(q["question"], candidates, 20)
        rerank_s += time.perf_counter() - start
        rows.append({"id": q["id"], "evidence": q["evidence"], "rankings": {
            "dense": [h.chunk.id for h in dense.search(q["question"], 20)],
            "bm25": [dense.chunks[i].id for i in hybrid.bm25.search(q["question"], 20)],
            "hibrit": [h.chunk.id for h in candidates],
            "hibrit + cross-encoder": [h.chunk.id for h in reranked]}})
    print(f"\n{corpus}{', bağlamlı' if args.contextual else ''}: {len(rows)} soru (%), sıralama {rerank_s / len(rows):.2f} sn/soru")
    for name in rows[0]["rankings"]:
        rates = {k: 100 * sum(found(corpus, r["evidence"], r["rankings"][name][:k]) for r in rows) / len(rows) for k in KS}
        print(f"  {name:<24}" + "  ".join(f"@{k}: {v:5.1f}" for k, v in rates.items()))
    log[corpus] = {"settings": {"embedding": embedder.key, "device": embedder.device, "contextual": args.contextual,
                                "hybrid": hybrid.settings, "reranker": reranker.settings}, "rows": rows}
if args.out:
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
