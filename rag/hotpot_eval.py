"""HotpotQA kayitlarini puanlar: Exact Match, F1, cekimserlik, dayanaklarin modele ulasmasi, token ve sure.

    python -m rag.hotpot_eval data/runs/naive-hotpotqa-s*.jsonl data/runs/advanced-hotpotqa-s*.jsonl [--split test] [--details hata.jsonl]

Metin normallestirme ve F1, HotpotQA'nin resmi degerlendirme betigindeki gibidir (evet/hayir sorularinda kismi puan yok).
Ilk 20 soru dev'dir: talimatlar onlarla denenir, sonuclara katilmaz.
"""
import argparse
import json
import re
import string
from collections import Counter, defaultdict
from itertools import combinations
from math import comb
from statistics import mean, stdev

from rag.data import ROOT, read_jsonl
from rag.prompts import ABSTAIN

QUESTIONS = ROOT / "data/hotpotqa/questions.jsonl"
DEV_SIZE = 20


def split_ids(split):
    ids = [q["id"] for q in read_jsonl(QUESTIONS)]
    return set({"dev": ids[:DEV_SIZE], "test": ids[DEV_SIZE:], "all": ids}[split])


def normalize(text):
    text = "".join(c for c in text.lower() if c not in string.punctuation)
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", text).split())


def f1(prediction, gold):
    p, g = normalize(prediction), normalize(gold)
    if p != g and {p, g} & {"yes", "no", "noanswer"}:
        return 0.0
    p, g = p.split(), g.split()
    same = sum((Counter(p) & Counter(g)).values())
    return 2 * same / (len(p) + len(g)) if same else 0.0


def shown_ids(run):
    """Cevap yazan modele giden parcalar: son arama veya siralama adimi. Agentic birden cok arama yapar, hepsini `shown_ids` ile bildirir."""
    if "shown_ids" in run:
        return run["shown_ids"]
    return [h["id"] for h in [s for s in run["steps"] if "hits" in s][-1]["hits"]]


def score(run, q):
    gold = {s["doc_id"] for s in q["supporting_facts"]}
    return {"id": q["id"], "type": q["type"], "em": normalize(run["answer"]) == normalize(q["answer"]), "f1": f1(run["answer"], q["answer"]),
            "abstained": normalize(ABSTAIN["hotpotqa"]) in normalize(run["answer"]), "support": len(gold & set(shown_ids(run))) / len(gold),
            "tokens": run["input_tokens"] + run["output_tokens"], "latency_s": run["latency_s"]}


def sign_test(a, b):
    n = a + b
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(a, b) + 1)) / 2**n)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("runs", nargs="+")
    p.add_argument("--split", choices=["dev", "test", "all"], default="test")
    p.add_argument("--details", help="soru başına puanların yazılacağı JSONL")
    args = p.parse_args()
    questions, ids = {q["id"]: q for q in read_jsonl(QUESTIONS)}, split_ids(args.split)
    systems, details = defaultdict(dict), []
    for path in args.runs:
        runs = [r for r in read_jsonl(path) if r["id"] in ids]
        if len(runs) != len(ids):
            print(f"UYARI: {path} eksik, {len(runs)}/{len(ids)} soru")
        s = runs[0]["settings"]
        if s["llm"]["seed"] in systems[s["system"]]:
            raise SystemExit(f"{path}: {s['system']} için seed {s['llm']['seed']} iki kez verilmiş")
        systems[s["system"]][s["llm"]["seed"]] = {r["id"]: score(r, questions[r["id"]]) for r in runs}
        details += [{"system": s["system"], "seed": s["llm"]["seed"], "question": questions[r["id"]]["question"], "gold": questions[r["id"]]["answer"],
                     "answer": r["answer"], **score(r, questions[r["id"]])} for r in runs]
    for name, seeds in systems.items():
        rows = [list(v.values()) for v in seeds.values()]
        avg = lambda key, keep=lambda r: True: [100 * mean(r[key] for r in run if keep(r)) for run in rows]
        show = lambda v: f"{mean(v):.1f}" + (f" ± {stdev(v):.1f}" if len(v) > 1 else "")
        common = set.intersection(*(set(v) for v in seeds.values()))
        print(f"\n{name}: {len(rows[0])} soru, seed {sorted(seeds)}")
        print(f"  EM {show(avg('em'))}   F1 {show(avg('f1'))}   bütün seed'lerde EM {100 * mean(all(v[i]['em'] for v in seeds.values()) for i in common):.1f}")
        for t in ("bridge", "comparison"):
            print(f"  {t:<11} EM {show(avg('em', lambda r: r['type'] == t))}   F1 {show(avg('f1', lambda r: r['type'] == t))}")
        print(f"  'belgelerde yok' {show(avg('abstained'))}   iki dayanak da modelde {show([100 * mean(r['support'] == 1 for r in run) for run in rows])}")
        print(f"  dayanaklar tamken EM {show(avg('em', lambda r: r['support'] == 1))}")
        flat = [r for run in rows for r in run]
        print(f"  soru başına {mean(r['tokens'] for r in flat):.0f} token, {mean(r['latency_s'] for r in flat):.2f} sn")
    for (a, x), (b, y) in combinations(systems.items(), 2):
        for seed in sorted(set(x) & set(y)):
            both = set(x[seed]) & set(y[seed])
            only_a = sum(x[seed][i]["em"] and not y[seed][i]["em"] for i in both)
            only_b = sum(y[seed][i]["em"] and not x[seed][i]["em"] for i in both)
            print(f"\nseed {seed}: yalnızca {a} doğru {only_a}, yalnızca {b} doğru {only_b}, işaret testi p = {sign_test(only_a, only_b):.3f}")
    if args.details:
        with open(args.details, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(d, ensure_ascii=False) + "\n" for d in details)


if __name__ == "__main__":
    main()
