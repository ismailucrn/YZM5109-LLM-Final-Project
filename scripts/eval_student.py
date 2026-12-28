"""Öğrenci diliyle sorular hangi sistemi bozuyor? Aynı soruların üç yazımını (asil, karaktersiz, ogrenci) eşli karşılaştırır.

    python scripts/student_questions.py                                   # önce yazımlar (data/questions/ogrenci_yazim.csv)
    python scripts/eval_student.py arama --advanced --out data/runs/ogrenci-arama-dev.json
    python scripts/eval_student.py cevap data/judge/ayrinti.jsonl         # `rag.judge rapor --details` çıktısı
    python scripts/eval_student.py arac --out data/runs/ogrenci-ilk-arac.jsonl   # model sunucusu ve rag/agentic.py gerekir

`arama` model sunucusu istemez. Naive'in ilk 5'ini, --advanced ile Advanced'in ilk 3'ünü ölçer (rag/hybrid.py gerekir).
Advanced'in sorgu yeniden yazması ve ajanın kendi sorguları burada yoktur, onlar `cevap` kayıtlarındadır.
`arac`, SQL sorularında ajanın ilk çağırdığı aracı üç yazım ve üç seed ile sayar. Araçlar çalıştırılmaz.
`cevap` için sistemler judge'a `naive=...`, `naive-karaktersiz=...`, `naive-ogrenci=...` adlarıyla verilir. Örnek README'de.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from eval_contextual import DEPTH, MAIN_K, load_questions, needed_rank, sign_test  # noqa: E402

from rag.data import read_jsonl  # noqa: E402
from rag.judge import TYPES  # noqa: E402

ARMS = ("asil", "karaktersiz", "ogrenci")


def compare(before, after, samples=10_000):
    """Aynı soruların iki yazımdaki sonucu (doğru/yanlış): oranlar, bozulan ve düzelen sorular, fark için %95 bootstrap aralığı."""
    a, b = np.array(before, bool), np.array(after, bool)
    diff = b.astype(int) - a.astype(int)
    draws = np.random.default_rng(0).choice(diff, (samples, len(diff))).mean(axis=1)
    lost, gained = int((diff < 0).sum()), int((diff > 0).sum())
    return {"n": len(diff), "once": 100 * a.mean(), "sonra": 100 * b.mean(), "bozulan": lost, "duzelen": gained,
            "p": sign_test(gained, lost), "aralik": [float(100 * x) for x in np.percentile(draws, [2.5, 97.5])]}


def show(label, arm, r):
    print(f"  {label:<13}{arm:<12} %{r['once']:.1f} -> %{r['sonra']:.1f}   n={r['n']}, bozulan {r['bozulan']}, düzelen {r['duzelen']}, "
          f"p = {r['p']:.3f}, fark {r['sonra'] - r['once']:+.1f} puan [{r['aralik'][0]:+.1f}, {r['aralik'][1]:+.1f}]")


def groups(rows):
    kinds = list(dict.fromkeys(r["type"] for r in rows))
    return [(t, [r for r in rows if r["type"] == t]) for t in kinds] + ([("hepsi", rows)] if len(kinds) > 1 else [])


def search(args):
    from student_questions import load_writings

    from rag.embedding import Embedder
    from rag.search import load_retriever

    writings = load_writings(questions=args.questions)
    rows = [{"id": q["id"], "type": q["type"], "evidence": q["evidence"], "queries": writings[q["id"]], "rankings": {}}
            for q in load_questions(args.questions, args.split) if q["id"] in writings]
    embedder = Embedder()
    dense = load_retriever("ytu", embedder=embedder)
    settings = {"split": args.split, "embedding": embedder.key, "device": embedder.device}
    if args.advanced:
        try:
            from rag.hybrid import HybridRetriever, Reranker
        except ImportError:
            raise SystemExit("rag/hybrid.py bu branch'te yok. Advanced RAG'i içeren branch'te çalıştırın.")
        hybrid, reranker = HybridRetriever(dense), Reranker()
        settings.update(hybrid=hybrid.settings, reranker=reranker.settings)
    for i, row in enumerate(rows, 1):
        for arm in ARMS:
            query = row["queries"][arm]
            found = {"dense": dense.search(query, DEPTH)}
            if args.advanced:
                found["BM25"] = [dense.chunks[j] for j in hybrid.bm25.search(query, DEPTH)]
                found["hibrit"] = hybrid.search(query, DEPTH)
                found["hibrit + cross-encoder"] = reranker.rerank(query, found["hibrit"], DEPTH)
            row["rankings"][arm] = {name: [getattr(h, "chunk", h).id for h in hits] for name, hits in found.items()}
        print(f"{i}/{len(rows)} {row['id']}", file=sys.stderr, flush=True)

    summary = []
    for name in rows[0]["rankings"]["asil"]:
        k = MAIN_K.get(name, 5)
        print(f"\n{name}: gerekli kanıt ilk {k} parçada")
        for label, part in groups(rows):
            hit = {arm: [needed_rank(r["type"], r["evidence"], r["rankings"][arm][name]) <= k for r in part] for arm in ARMS}
            for arm in ARMS[1:]:
                summary.append({"arama": name, "k": k, "sorular": label, "yazim": arm, **compare(hit["asil"], hit[arm])})
                show(label, arm, summary[-1])
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps({"settings": settings, "summary": summary, "questions": rows}, ensure_ascii=False, indent=1), encoding="utf-8")


def answers(details):
    """{sistem: {yazim: {(seed, soru): sonuc}}}"""
    systems = {}
    for d in details:
        base, _, arm = d["system"].rpartition("-")
        if arm not in ARMS[1:]:
            base, arm = d["system"], "asil"
        systems.setdefault(base, {}).setdefault(arm, {})[d["seed"], d["id"]] = d
    return systems


def answer_report(details):
    for system, arms in answers(details).items():
        if "asil" not in arms:
            raise SystemExit(f"{system}: asıl sorularla alınmış cevaplar yok.")
        print(f"\n{system}: judge'a göre doğru cevap")
        for arm in [a for a in ARMS[1:] if a in arms]:
            both = [k for k in arms["asil"] if k in arms[arm]]
            rows = [{"type": arms["asil"][k]["type"], "a": arms["asil"][k], "b": arms[arm][k]} for k in both]
            rows.sort(key=lambda r: TYPES.index(r["type"]))
            for label, part in groups(rows):
                show(label, arm, compare([r["a"]["correct"] for r in part], [r["b"]["correct"] for r in part]))
            part = [r for r in rows if r["type"] != "cevaplanamaz"]
            count = [sum(r[s]["label"] == "yok" for r in part) for s in "ab"]
            print(f"  cevaplanabilir sorularda 'yok': {count[0]}/{len(part)} -> {count[1]}/{len(part)}")
            seeds = {seed for seed, _ in both}
            if len(seeds) > 1:
                print(f"  not: {len(seeds)} seed aynı soruların tekrarıdır, p ve aralık olduğundan iyimserdir")


def first_tool(args):
    try:
        from rag.agentic import AGENT
        from rag.prompts import system_prompt
        from rag.tools import GetDate, SearchDocs, SqlQuery
    except ImportError:
        raise SystemExit("rag/agentic.py bu branch'te yok. Agentic RAG'i içeren branch'te çalıştırın.")
    from student_questions import load_writings

    from rag.llm import LLM
    from rag.prompts import LABELS

    if Path(args.out).exists():
        raise SystemExit(f"{args.out} zaten var. Yeni bir --out dosyası verin.")
    writings = load_writings(questions=args.questions)
    ids = [q["id"] for q in read_jsonl(args.questions) if q["type"] == "sql" and q["split"] == args.split and q["id"] in writings]
    specs = [t.spec for t in (SearchDocs(None, "ytu", 5, "yok"), SqlQuery(), GetDate())]
    system = {"role": "system", "content": f"{system_prompt('ytu')} {AGENT['ytu']}"}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        for arm in ARMS:
            count = {}
            for seed in range(3):
                llm = LLM(seed=seed)
                for i in ids:
                    out = llm.chat([system, {"role": "user", "content": f"{LABELS['ytu'][1]}: {writings[i][arm]}"}], specs)
                    tool = out.tool_calls[0]["name"] if out.tool_calls else "araç yok"
                    count[tool] = count.get(tool, 0) + 1
                    f.write(json.dumps({"id": i, "yazim": arm, "seed": seed, "arac": tool, "llm": llm.settings,
                                        "cagrilar": [dict(c) for c in out.tool_calls], "metin": out.text}, ensure_ascii=False) + "\n")
                    f.flush()
            print(f"{arm:<12} {len(ids)} soru x 3 seed: {count}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["arama", "cevap", "arac"])
    p.add_argument("details", nargs="?", help="cevap: `rag.judge rapor --details` çıktısı")
    p.add_argument("--questions", default=str(ROOT / "data/questions/ytu_rag_qa.jsonl"))
    p.add_argument("--split", choices=["dev", "test"], default="dev", help="arama: dev, 42 deneme sorusunu da içerir")
    p.add_argument("--advanced", action="store_true", help="arama: BM25, hibrit ve cross-encoder'ı da ölç")
    p.add_argument("--out", help="arama: soru başına sıralamalar (JSON). arac: çağrılar (JSONL)")
    args = p.parse_args()
    if args.command == "arama":
        search(args)
    elif args.command == "arac":
        if not args.out:
            p.error("arac için --out verin")
        first_tool(args)
    elif args.details:
        answer_report(read_jsonl(args.details))
    else:
        p.error("cevap için ayrıntı dosyasını verin")


if __name__ == "__main__":
    main()
