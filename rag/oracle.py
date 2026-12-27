"""Hatanin kaynagini ayirir: modele arama sonucu yerine sorunun kanit parcalari ("dogru belge") verilir.

    python -m rag.oracle calistir --out data/runs/oracle-ytu-s0.jsonl
    python -m rag.judge puanla data/runs/naive-ytu-s0.jsonl data/runs/oracle-ytu-s0.jsonl
    python -m rag.judge rapor  data/runs/naive-ytu-s0.jsonl data/runs/oracle-ytu-s0.jsonl --details data/judge/ayrinti.jsonl
    python -m rag.oracle kaynak data/runs/naive-ytu-s0.jsonl --details data/judge/ayrinti.jsonl

Yalnizca kaniti olan sorular (tek, cok) kullanilir. Varsayilan olarak dev sorulari calisir, test icin `--split test` yazilir.
Model, ayarlar ve talimat Naive RAG ile aynidir. Bu bir sistem degil, tani testidir: dogru parca elle verilir.
"""
import argparse
import json
import time
from collections import Counter
from pathlib import Path

from rag.data import ROOT, load_chunks, read_jsonl
from rag.llm import LLM
from rag.prompts import answer_messages
from rag.runs import run_questions, shown_ids

QUESTIONS = ROOT / "data/questions/ytu_rag_qa.jsonl"
TYPES = ("tek", "cok")
# (kanit geldi mi, dogru belgeyle dogru mu) -> sistemin yanlis cevabinin kaynagi
SOURCES = {
    (False, True): "arama",
    (True, True): "karisma",
    (True, False): "model",
    (False, False): "arama+model",
}
MEANING = {
    "arama": "kanıt gelmedi, doğru belgeyle doğru",
    "karisma": "kanıt geldi, yalnız verilince doğru",
    "model": "kanıt geldi, yalnız verilince de yanlış",
    "arama+model": "kanıt gelmedi, doğru belgeyle de yanlış",
}


def needed(q):
    """Modele verilecek parcalar. `tek` turunde kimliklerden biri yeterlidir, ilki verilir. `cok` turunde hepsi gerekir."""
    return q["evidence"][:1] if q["type"] == "tek" else q["evidence"]


def found(q, hit_ids):
    """Modele giden parcalarda yeterli kanit var mi?"""
    return (any if q["type"] == "tek" else all)(e in hit_ids for e in q["evidence"])


class Oracle:
    name = "oracle"

    def __init__(self, chunks, questions, llm, corpus="ytu"):
        by_id = {c.id: c for c in chunks}
        self.evidence = {q["question"]: [by_id[e] for e in needed(q)] for q in questions}
        self.llm, self.corpus = llm, corpus

    @property
    def settings(self):
        return {"system": self.name, "corpus": self.corpus, "llm": self.llm.settings}

    def answer(self, question):
        start = time.perf_counter()
        chunks = self.evidence[question]
        messages = answer_messages(self.corpus, question, chunks)
        out = self.llm.chat(messages)
        return {
            "question": question,
            "answer": out.text,
            "input_tokens": out.input_tokens,
            "output_tokens": out.output_tokens,
            "latency_s": round(time.perf_counter() - start, 4),
            "steps": [
                {"type": "evidence", "ids": [c.id for c in chunks]},
                {"type": "llm", "messages": messages, "output": out.text, "input_tokens": out.input_tokens,
                 "output_tokens": out.output_tokens, "latency_s": round(out.latency_s, 4), "finish_reason": out.finish_reason},
            ],
        }


def compare(runs, details, questions, system="naive"):
    """Her (seed, soru) icin iki sistemin sonucu, kanitin gelip gelmedigi ve hatanin kaynagi."""
    judged = {(d["system"], d["seed"], d["id"]): d for d in details}
    rows = []
    for run in runs:
        q, seed = questions.get(run["id"]), run["settings"]["llm"]["seed"]
        if not q:
            continue
        a, b = judged.get((system, seed, q["id"])), judged.get((Oracle.name, seed, q["id"]))
        if not a or not b:
            raise SystemExit(f"{q['id']} (seed {seed}): {system if not a else Oracle.name} kararı --details dosyasında yok.")
        if a["answer"] != run["answer"]:
            raise SystemExit(f"{q['id']} (seed {seed}): --details başka bir çalıştırmanın cevaplarını puanlamış.")
        ok = found(q, shown_ids(run))
        rows.append({"id": q["id"], "seed": seed, "type": q["type"], "found": ok, "correct": a["correct"], "oracle_correct": b["correct"],
                     "source": None if a["correct"] else SOURCES[ok, b["correct"]],
                     "question": q["question"], "gold": q["answer"], "answer": a["answer"], "oracle_answer": b["answer"]})
    return rows


def report(rows, system="naive"):
    for t in TYPES + ("toplam",):
        part = [r for r in rows if t in (r["type"], "toplam")]
        if not part:
            continue
        n, count = len(part), lambda f: sum(map(f, part))
        wrong = Counter(r["source"] for r in part if r["source"])
        print(f"\n{t}: {n} cevap")
        print(f"  kanıt geldi          {count(lambda r: r['found'])}/{n}")
        print(f"  {system} doğru          {count(lambda r: r['correct'])}/{n}   (kanıt gelmeden doğru: {count(lambda r: r['correct'] and not r['found'])})")
        print(f"  doğru belgeyle doğru {count(lambda r: r['oracle_correct'])}/{n}   (yalnızca {system} doğru: {count(lambda r: r['correct'] and not r['oracle_correct'])})")
        print(f"  {system} hataları: {sum(wrong.values())}")
        for s in SOURCES.values():
            print(f"    {s:<12} {wrong[s]:>3}   {MEANING[s]}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["calistir", "kaynak"])
    p.add_argument("files", nargs="*", help="kaynak: bir sistemin kayıtları")
    p.add_argument("--split", choices=["dev", "test"], default="dev")
    p.add_argument("--out", help="calistir: kayıtlar. kaynak: isteğe bağlı, soru başına sonuç (hata analizi için)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--details", help="kaynak: `rag.judge rapor --details` çıktısı")
    p.add_argument("--system", default="naive", help="kaynak: --details içindeki sistem adı (naive, advanced, agentic)")
    args = p.parse_args()
    keep = lambda q: q["type"] in TYPES and q["split"] == args.split
    questions = [q for q in read_jsonl(QUESTIONS) if keep(q)]

    if args.command == "calistir":
        if not args.out:
            p.error("calistir için --out verin")
        run_questions(Oracle(load_chunks("ytu"), questions, LLM(seed=args.seed)), QUESTIONS, args.out, keep=keep)
        return
    if not args.files or not args.details:
        p.error("kaynak için bir sistemin kayıtlarını ve --details verin")
    rows = compare([r for f in args.files for r in read_jsonl(f)], read_jsonl(args.details), {q["id"]: q for q in questions}, args.system)
    report(rows, args.system)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
