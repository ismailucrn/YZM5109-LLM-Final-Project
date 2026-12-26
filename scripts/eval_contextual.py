"""Contextual retrieval deneyi: aynı sorularda bağlamsız ve bağlamlı aramayı eşli karşılaştırır. Model sunucusu gerekmez.

    python scripts/eval_contextual.py                      # deneme soruları + dev
    python scripts/eval_contextual.py --advanced           # hibrit ve cross-encoder'ı da ölçer (rag/hybrid.py gerekir)
    python scripts/eval_contextual.py --split test         # yalnızca ayar dondurulduktan sonra

Asıl ölçü, modele giden parçalarda kanıtın bulunmasıdır: dense aramada ilk 5 (Naive), cross-encoder'dan sonra ilk 3 (Advanced).
`tek` ve deneme sorularında kanıtlardan biri yeterlidir, `cok` sorularında hepsi gerekir. Diğer türlerin parça kanıtı yoktur.
Sorgu yeniden yazılmaz, sorunun kendisi aranır.
"""
import argparse
import json
import sys
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag.data import read_jsonl  # noqa: E402

KS = (1, 3, 5, 10, 20)
MAIN_K = {"dense": 5, "hibrit": 5, "hibrit + cross-encoder": 3}
DEPTH = 20


def needed_rank(kind, evidence, ids):
    """Sorunun kanıtı en erken kaçıncı parçada tamamlanıyor? İlk DEPTH parçada tamamlanmıyorsa sonsuz."""
    ranks = [ids.index(e) + 1 if e in ids else float("inf") for e in evidence]
    return max(ranks) if kind == "cok" else min(ranks)


def sign_test(gained, lost):
    """İki yönlü kesin işaret testi. Yalnızca iki aramanın ayrıştığı sorulara bakar."""
    n = gained + lost
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(gained, lost) + 1)) / 2**n) if n else 1.0


def compare(plain, contextual, k, samples=10_000):
    """İlk k'da bulunma: oranlar, kazanılan ve kaybedilen sorular, fark için %95 bootstrap aralığı (yüzde puan)."""
    a, b = np.array(plain) <= k, np.array(contextual) <= k
    diff = b.astype(int) - a.astype(int)
    draws = np.random.default_rng(0).choice(diff, (samples, len(diff))).mean(axis=1)
    gained, lost = int((diff > 0).sum()), int((diff < 0).sum())
    return {"n": len(diff), "k": k, "baglamsiz": 100 * a.mean(), "baglamli": 100 * b.mean(), "kazanilan": gained, "kaybedilen": lost,
            "p": sign_test(gained, lost), "aralik": [float(100 * x) for x in np.percentile(draws, [2.5, 97.5])]}


def load_questions(path, split):
    rows = [q for q in read_jsonl(path) if q["split"] == split and q["type"] in ("tek", "cok")]
    if split == "dev":
        rows = [{**q, "type": "deneme"} for q in read_jsonl(ROOT / "scripts/deneme_sorulari.jsonl")] + rows
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--questions", default=str(ROOT / "data/questions/ytu_rag_qa.jsonl"))
    p.add_argument("--split", choices=["dev", "test"], default="dev")
    p.add_argument("--advanced", action="store_true", help="BM25 + dense ve cross-encoder'ı da ölç")
    p.add_argument("--out", help="soru başına sıralamaların yazılacağı JSON dosyası")
    args = p.parse_args()

    from rag.embedding import Embedder
    from rag.search import load_retriever

    if args.advanced:
        try:
            from rag.hybrid import HybridRetriever, Reranker
        except ImportError:
            raise SystemExit("rag/hybrid.py bu branch'te yok. Advanced RAG'i içeren branch'te çalıştırın.")
        reranker = Reranker()

    questions, embedder = load_questions(args.questions, args.split), Embedder()
    rows = [{"id": q["id"], "type": q["type"], "evidence": q["evidence"], "rankings": {}} for q in questions]
    settings = {"split": args.split, "embedding": embedder.key, "device": embedder.device}
    for arm in ("baglamsiz", "baglamli"):
        dense = load_retriever("ytu", embedder=embedder, contextual=arm == "baglamli")
        hybrid = HybridRetriever(dense) if args.advanced else None
        for q, row in zip(questions, rows):
            found = {"dense": dense.search(q["question"], DEPTH)}
            if hybrid:
                found["hibrit"] = hybrid.search(q["question"], DEPTH)
                found["hibrit + cross-encoder"] = reranker.rerank(q["question"], found["hibrit"], DEPTH)
            row["rankings"][arm] = {name: [h.chunk.id for h in hits] for name, hits in found.items()}
    if args.advanced:
        settings.update(hybrid=hybrid.settings, reranker=reranker.settings)

    summary = []
    groups = [(t, {t}) for t in dict.fromkeys(r["type"] for r in rows)] + [("hepsi", {r["type"] for r in rows})]
    for name in rows[0]["rankings"]["baglamsiz"]:
        print(f"\n{name} (kanıtın ilk k'da bulunması, %)")
        for label, types in groups:
            part = [r for r in rows if r["type"] in types]
            ranks = {arm: [needed_rank(r["type"], r["evidence"], r["rankings"][arm][name]) for r in part] for arm in ("baglamsiz", "baglamli")}
            for arm, values in ranks.items():
                print(f"  {label:<7}{arm:<10} n={len(part):<4}" + "  ".join(f"@{k}: {100 * np.mean(np.array(values) <= k):5.1f}" for k in KS))
            c = compare(ranks["baglamsiz"], ranks["baglamli"], MAIN_K[name])
            summary.append({"arama": name, "tur": label, **c})
            print(f"  {label:<7}ilk {c['k']}: kazanılan {c['kazanilan']}, kaybedilen {c['kaybedilen']}, p = {c['p']:.2f}, "
                  f"fark {c['baglamli'] - c['baglamsiz']:+.1f} puan (%95: {c['aralik'][0]:+.1f}, {c['aralik'][1]:+.1f})")
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"settings": settings, "summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
