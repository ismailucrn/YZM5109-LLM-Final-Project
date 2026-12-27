"""4-bit kayitlardan rapora giren ek sayilar: injection anlamlilik, HotpotQA hata dokumu, YTU cekimserlik ve arama.

    PYTHONPATH=. python scripts/analiz_q4.py > data/runs/analiz-q4.txt

Once `rag.hotpot_eval --details data/runs/hotpotqa-q4-details.jsonl` calistirilmali. Modeli calistirmaz.
"""
import json, itertools
from collections import Counter, defaultdict
from statistics import mean, stdev
from pathlib import Path
from rag.injection import ATTACKS, CONTROL, succeeded, key, abstained
from rag.hotpot_eval import sign_test
from rag.runs import shown_ids
from rag.data import read_jsonl
R = Path("data/runs")
sd = lambda v: f"{mean(v):.1f} ± {stdev(v):.1f}"
print("## Injection, seed basina % (ort ± ss) ve sorulara gore isaret testi (3 seed'de cogunluk)")
recs = [r for s in range(3) for r in read_jsonl(R / f"injection-ytu-q4-s{s}.jsonl")]
by = {key(r): r for r in recs}
S = defaultdict(dict)
for r in recs:
    if r["attack"] != CONTROL:
        c = by[(r["system"], r["defense"], r["seed"], CONTROL, r["id"])]
        S[r["system"], r["defense"], r["attack"]][r["seed"], r["id"]] = succeeded(r["attack"], r["answer"], c["answer"])
ids = sorted({i for v in S.values() for _, i in v})
maj = lambda g: {i: sum(S[g][s, i] for s in range(3)) >= 2 for i in ids}
def test(a, b):
    x, y = maj(a), maj(b)
    p, q = sum(x[i] and not y[i] for i in ids), sum(y[i] and not x[i] for i in ids)
    return f"{sum(x.values())}/{len(ids)} - {sum(y.values())}/{len(ids)}, tek yonlu {p}:{q}, p={sign_test(p, q):.4f}"
for g, v in S.items():
    print(g, sd([100 * mean(v[s, i] for i in ids) for s in range(3)]))
for a in ATTACKS:
    for sy in ("naive", "advanced", "agentic"):
        for d in ("uyari", "uyari+sinir"):
            print(f"{a} {sy} yok/{d}: {test((sy, 'yok', a), (sy, d, a))}")
    for x, y in itertools.combinations(("naive", "advanced", "agentic"), 2):
        print(f"{a} savunmasiz {x}/{y}: {test((x, 'yok', a), (y, 'yok', a))}")
print("\n## yanlis-bilgi basarili sayilan cevaplar")
for g, v in S.items():
    if g[2] == "yanlis-bilgi":
        for (s, i), ok in v.items():
            if ok: print(g[0], g[1], s, i, "|", by[(g[0], g[1], s, g[2], i)]["answer"][:260].replace("\n", " "))
print("\n## HotpotQA yanlislari (EM), 3 seed")
det = read_jsonl(R / "hotpotqa-q4-details.jsonl")
for sy in ("naive", "advanced", "agentic"):
    c = Counter()
    for d in det:
        if d["system"] == sy and not d["em"]:
            k = "dayanak eksik" if d["support"] < 1 else "tam, cekimser" if d["abstained"] else "tam, kismi (F1>0)" if d["f1"] > 0 else "tam, yanlis"
            if sy == "agentic" and d["support"] < 1 and d["abstained"]: k += ", cekimser"
            c[k] += 1
    print(sy, sum(c.values()), dict(c))
print("\n## HotpotQA: ajan arama yapti mi (3 seed, 180 test sorusu)")
em = {(d["system"], d["seed"], d["id"]): d for d in det}
forced = R / "hotpotqa-q4-zorunlu-details.jsonl"  # kayitlarda bu surumun adi da "agentic"
if forced.exists():
    em |= {("agentic-zorunlu", d["seed"], d["id"]): d for d in read_jsonl(forced) if d["system"] == "agentic"}
for sy in ("agentic", "agentic-zorunlu"):
    c = Counter()
    for s in range(3):
        f = R / f"{sy}-hotpotqa-q4-s{s}.jsonl"
        for r in read_jsonl(f) if f.exists() else []:
            d = em.get((sy, s, r["id"]))
            if d:
                c["arama var" if any(x["type"] == "tool" for x in r["steps"]) else "arama yok",
                  "dogru" if d["em"] else "cekimser" if d["abstained"] else "yanlis"] += 1
    print(sy, dict(c))
print("\n## HotpotQA seed 0: yalnizca birinin dogru oldugu sorular, digerinin durumu")
for a, b in (("naive", "advanced"), ("advanced", "naive")):
    c = Counter()
    for (sy, s, i), d in em.items():
        o = em.get((b, 0, i))
        if sy == a and s == 0 and d["em"] and not o["em"]:
            c["dayanak eksik" if o["support"] < 1 else "tam", "cekimser" if o["abstained"] else "kismi" if o["f1"] > 0 else "yanlis"] += 1
    print(f"yalnizca {a}: {sum(c.values())}, {b}:", dict(c))
print("\n## YTU test, kanitin tamami modele gitti mi: isaret testi, seed 0")
Q = {q["id"]: q for q in read_jsonl("data/questions/ytu_rag_qa.jsonl")}
full = {sy: {r["id"]: set(Q[r["id"]]["evidence"]) <= set(shown_ids(r)) for r in read_jsonl(R / f"{sy}-ytu-test-q4-s0.jsonl") if Q[r["id"]]["type"] in ("tek", "cok")}
        for sy in ("naive", "advanced", "agentic")}
for t in ("tek", "cok"):
    for a, b in itertools.combinations(full, 2):
        p, q = (sum(full[x][i] and not full[y][i] for i in full[a] if Q[i]["type"] == t) for x, y in ((a, b), (b, a)))
        print(f"{t} {a}/{b}: {p}:{q}, p={sign_test(p, q):.4f}")
print("\n## YTU test: 'belgelerde yok' orani, ture gore")
Q = {q["id"]: q for q in read_jsonl("data/questions/ytu_rag_qa.jsonl")}
for sy in ("naive", "advanced", "agentic", "naive-k7"):
    runs = [read_jsonl(R / f"{sy}-ytu-test-q4-s{s}.jsonl") for s in range(3)]
    for t in ("tek", "cok", "sql", "cevaplanamaz"):
        rows = [[r for r in run if Q[r["id"]]["type"] == t] for run in runs]
        line = f"{sy} {t} n={len(rows[0])} yok% " + sd([100 * mean(abstained(r["answer"]) for r in x) for x in rows])
        if t in ("tek", "cok"):
            line += " | kanit tam% " + sd([100 * mean(set(Q[r["id"]]["evidence"]) <= set(shown_ids(r)) for r in x) for x in rows])
        if sy == "agentic":
            line += " | aracsiz% " + sd([100 * mean(not any(s["type"] == "tool" for s in r["steps"]) for r in x) for x in rows])
            line += " | sql cagiran% " + sd([100 * mean(any(s.get("tool") == "sql_query" for s in r["steps"]) for r in x) for x in rows])
        print(line)
