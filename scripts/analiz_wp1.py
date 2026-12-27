"""WP1 rapor bölümünün judge gerektirmeyen sayıları: kanıt ve çekimserlik, tekrar tutarlılığı, bölüşüm. Modeli çalıştırmaz.

    PYTHONPATH=. python scripts/analiz_wp1.py > data/runs/analiz-wp1.txt

Kayıtlar Eren'in 4-bit koşularıdır: data/runs/{naive,advanced,agentic,naive-k7,oracle}-ytu-test-q4-s{0,1,2}.jsonl
"""
from collections import Counter
from pathlib import Path

from rag.data import read_jsonl
from rag.oracle import QUESTIONS, found
from rag.prompts import ABSTAIN
from rag.runs import shown_ids

RUNS = Path("data/runs")


def abstained(answer):
    """Eren'in raporundaki tanım: standart cümle cevapta geçiyor. Başka sözlerle verilen ret sayılmaz."""
    return ABSTAIN["ytu"].rstrip(".").lower() in answer.lower()


questions = read_jsonl(QUESTIONS)
test = {q["id"]: q for q in questions if q["split"] == "test"}
load = lambda system: [{r["id"]: r for r in read_jsonl(RUNS / f"{system}-ytu-test-q4-s{s}.jsonl")} for s in range(3)]
of_type = lambda t: [q for q in test.values() if q["type"] == t]

dev_evidence = {e for q in questions if q["split"] == "dev" for e in q["evidence"]}
print("test sorusu:", dict(Counter(q["type"] for q in test.values())))
print("dev ile aynı parçaya dayanan test sorusu:", sum(bool(dev_evidence & set(q["evidence"])) for q in test.values()))

naive, oracle = load("naive"), load("oracle")
print("\nNaive: (kanıt geldi, 'belgelerde yok') -> cevap sayısı, 3 seed")
for t in ("tek", "cok"):
    count = Counter((found(q, shown_ids(run[q["id"]])), abstained(run[q["id"]]["answer"])) for run in naive for q in of_type(t))
    print(f"  {t}: {dict(count)}")
print("  tek, kanıt gelmeyen (seed 0):", [q["id"] for q in of_type("tek") if not found(q, shown_ids(naive[0][q["id"]]))])
print("  cok, gelen kanıt sayısı (seed 0):", dict(Counter(sum(e in shown_ids(naive[0][q["id"]]) for e in q["evidence"]) for q in of_type("cok"))))
print("  üç seed'de birebir aynı cevap:", sum(len({run[i]["answer"].strip() for run in naive}) == 1 for i in test), "/", len(test))
print("doğru belge testi, üç seed'de de 'belgelerde yok':", [i for i in oracle[0] if all(abstained(run[i]["answer"]) for run in oracle)])

print("\nCevaplanamaz: standart cümlenin geçmediği cevaplar (elle okunur)")
for system in ("naive", "advanced", "agentic", "naive-k7"):
    rest = [f"{q['id']} s{s}" for s, run in enumerate(load(system)) for q in of_type("cevaplanamaz") if not abstained(run[q["id"]]["answer"])]
    print(f"  {system}: {len(rest)}/{3 * len(of_type('cevaplanamaz'))}  {', '.join(rest)}")
