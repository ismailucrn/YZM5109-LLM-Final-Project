"""WP2 rapor bölümünün sayıları: ajanın araç kullanımı ve SQL sorularının hata dökümü. Modeli çalıştırmaz.

    PYTHONPATH=. python scripts/analiz_wp2.py [kayıt klasörü] > data/runs/analiz-wp2.txt

Kayıtlar Eren'in 4-bit koşularıdır: agentic-ytu-test-q4-s{0,1,2}.jsonl. SQL sorularında doğru/yanlış kararı judge'ındır,
hata nedenlerini Claude cevapları ve sorguları okuyarak verdi. İnsan kontrolü yapılmadı.
"""
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

from rag.data import read_jsonl
from rag.oracle import QUESTIONS
from rag.prompts import ABSTAIN
from rag.tools import DB_PATH, run_sql
from wp2_etiketler import CAUSES, FINAL, LABELS

RUNS = Path(sys.argv[1] if len(sys.argv) > 1 else "data/runs")

test = {q["id"]: q for q in read_jsonl(QUESTIONS) if q["split"] == "test"}
runs = [{r["id"]: r for r in read_jsonl(RUNS / f"agentic-ytu-test-q4-s{s}.jsonl")} for s in range(3)]
tools = lambda r: [s for s in r["steps"] if s["type"] == "tool"]
sql = lambda r: [s for s in tools(r) if s["tool"] == "sql_query"]
abstained = lambda r: ABSTAIN["ytu"].rstrip(".").lower() in r["answer"].lower()
per_seed = lambda f: [sum(f(i, s) for i in ids) for s in range(3)]

print("== Arac kullanimi, 3 seed")
for t in ("tek", "cok", "sql", "cevaplanamaz"):
    rows = [r[i] for r in runs for i, q in test.items() if q["type"] == t]
    first = Counter(tools(r)[0]["tool"] if tools(r) else "yok" for r in rows)
    print(f"{t:<13} {len(rows)} cevap, ilk arac {dict(first)}, birden cok arac {sum(len(tools(r)) > 1 for r in rows)}, "
          f"birden cok search_docs {sum(sum(s['tool'] == 'search_docs' for s in tools(r)) > 1 for r in rows)}, "
          f"iki arac turu birden {sum(len({s['tool'] for s in tools(r)}) > 1 for r in rows)}")
every = [r for run in runs for r in run.values()]
print("bitis:", dict(Counter(r["stop_reason"] for r in every)), "| model cagrisi:", dict(sorted(Counter(r["llm_calls"] for r in every).items())))
print("get_date cagrisi:", sum(s["tool"] == "get_date" for r in every for s in tools(r)))

for name, rows in (("aracsiz", [r for r in every if not tools(r)]), ("aracli", [r for r in every if tools(r)])):
    print(f"{name}: {len(rows)} cevap, {mean(r['input_tokens'] + r['output_tokens'] for r in rows):.0f} token, {mean(r['latency_s'] for r in rows):.2f} sn")
first_call = [next(s for s in r["steps"] if s["type"] == "llm")["input_tokens"] for r in every]
print(f"ilk model cagrisinin girdisi: ortalama {mean(first_call):.0f} token (talimat, arac tanimlari ve soru)")

ids = [i for i, q in test.items() if q["type"] == "sql"]
assert sorted(FINAL) == sorted(i.split("-")[1] for i in ids)
label = lambda i, s: FINAL[i.split("-")[1]][s]
for i in ids:  # etiketler kayitla celismesin
    for s in range(3):
        q = sql(runs[s][i])
        assert (label(i, s) == "W") == (not q), (i, s)
        assert (label(i, s) == "E") == bool(q and q[-1]["error"]), (i, s)
        assert label(i, s) not in "CA" or q[-1]["rows"], (i, s)

print(f"\n== SQL sorulari: {len(ids)} soru, 3 seed")
for c, text in CAUSES.items():
    n = per_seed(lambda i, s: label(i, s) == c)
    print(f"{c} {text}: {sum(n)}/{3 * len(ids)} (seed {n}), {sum(c in FINAL[i.split('-')[1]] for i in ids)} soruda, "
          f"'belgelerde yok' diyen {sum(abstained(runs[s][i]) for i in ids for s in range(3) if label(i, s) == c)}")
print("judge'dan once Claude'un okumasi: dogru", sum(v.count("C") for v in LABELS.values()), "| ayrilan cevap:",
      sum(a != b for i in FINAL for a, b in zip(LABELS[i], FINAL[i])), "(liste: docs/hata-analizi-sql-cok-adimli.md)")
print("uc seed'de de dogru:", sum(label(i, 0) + label(i, 1) + label(i, 2) == "CCC" for i in ids),
      "| hicbirinde dogru degil:", sum("C" not in FINAL[i.split("-")[1]] for i in ids))

calls = [s for i in ids for r in runs for s in sql(r[i])]
print("sorgu:", len(calls), "| hata:", sum(bool(s["error"]) for s in calls),
      dict(Counter("olmayan donem" if s["error"].startswith("donem") else s["error"].split(":")[1].strip() for s in calls if s["error"])))
failed = [r[i] for i in ids for r in runs if any(s["error"] for s in sql(r[i]))]
print("hata alan cevap:", len(failed), "| sonunda calisan sorgu:", sum(not sql(r)[-1]["error"] for r in failed),
      "| dogru:", sum(label(r["id"], r["settings"]["llm"]["seed"]) == "C" for r in failed))
empty = [(i, s, sql(runs[s][i])[-1]) for i in ids for s in range(3) if sql(runs[s][i]) and not sql(runs[s][i])[-1]["error"] and not sql(runs[s][i])[-1]["rows"]]
print("son sorgusu 0 satir donen:", len(empty), "| 'belgelerde yok':", sum(abstained(runs[s][i]) for i, s, _ in empty))
retry = sum(any(not a["error"] and not a["rows"] for a in sql(r[i])[:-1]) for i in ids for r in runs)
print("0 satirdan sonra yeni sorgu yazan:", retry)
groups = {"seviye = 'Lisansüstü'": lambda q: "'Lisansüstü'" in q, "ogretim_uyesi unvansiz": lambda q: "ogretim_uyesi = '" in q}
for name, has in groups.items():
    hit = [(i, s) for i in ids for s in range(3) if label(i, s) == "V" and has(sql(runs[s][i])[-1]["sql"])]
    print(f"V icinde {name}: {len(hit)} ({', '.join(sorted({i for i, _ in hit}))})")
fixed = [(i, s) for i in ids for s in range(3) if label(i, s) == "V" and "'Lisansüstü'" in sql(runs[s][i])[-1]["sql"]
         and run_sql(DB_PATH, sql(runs[s][i])[-1]["sql"].replace("'Lisansüstü'", "'Yüksek Lisans'"))[1]]
print("ayni sorgu 'Yüksek Lisans' ile calistirilinca satir donen:", len(fixed))
print("sorgu gosteren ama 'belgelerde yok' demeyen yanlislar (K, V, L, E):",
      Counter(label(i, s) for i in ids for s in range(3) if label(i, s) in "KVLE" and not abstained(runs[s][i])))
print("sorulara gore etiketler:", json.dumps({c: [f"{i.split('-')[1]}:{FINAL[i.split('-')[1]]}" for i in ids if c in FINAL[i.split('-')[1]]] for c in "WVKELA"}))

print("\n== Dogru cevap basina maliyet: ortalama maliyet / dogruluk. Dogruluklar judge'in, docs/wp1-report-draft.md tablosundan")
ACCURACY = {"naive": (48.6, 64.3), "advanced": (50.4, 66.7), "agentic": (41.2, 47.0), "naive-k7": (48.0, 63.8)}  # hepsi, SQL haric
for name, accuracy in ACCURACY.items():
    rows = [r for s in range(3) for r in read_jsonl(RUNS / f"{name}-ytu-test-q4-s{s}.jsonl")]
    for scope, acc, part in (("hepsi", accuracy[0], rows), ("SQL haric", accuracy[1], [r for r in rows if test[r["id"]]["type"] != "sql"])):
        tokens, latency = mean(r["input_tokens"] + r["output_tokens"] for r in part), mean(r["latency_s"] for r in part)
        print(f"{name:<9} {scope:<9} {len(part)} cevap, {tokens:.0f} token, {latency:.2f} sn | dogru basina {100 * tokens / acc:.0f} token, {100 * latency / acc:.1f} sn")
