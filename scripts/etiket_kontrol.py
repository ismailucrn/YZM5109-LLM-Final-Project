"""SQL hata etiketlerinin insan kontrolü: 20 cevaplık örneklem ve karşılaştırma. Modeli çalıştırmaz.

    PYTHONPATH=. python scripts/etiket_kontrol.py hazirla [kayıt klasörü]
    PYTHONPATH=. python scripts/etiket_kontrol.py karsilastir

Dosyada Claude'un etiketi yazmaz, kontrol eden onu görmeden karar verir. Dosya data/ altındadır, depoya girmez.
"""
import random
import re
import sys
from pathlib import Path

from rag.data import read_jsonl
from rag.oracle import QUESTIONS
from wp2_etiketler import CAUSES, FINAL, LABELS

OUT = Path("data/questions/sql_etiket_kontrol.md")
SAMPLE = {"C": 6, "V": 4, "W": 3, "K": 2, "E": 2, "A": 2, "L": 1}  # her etiketten en az bir cevap
GUIDE = """# SQL cevaplarının elle kontrolü

20 cevap var. Her birinde iki satırı doldur ve dosyayı kaydet:

- **Karar:** `dogru` veya `yanlis`. Cevap, sorunun istediği her şeyi doğru veriyorsa `dogru`. Eksik veya yanlış bilgi varsa `yanlis`.
  Yazım bozukluğu ve fazladan doğru bilgi tek başına yanlış yapmaz. "Belgelerde yok" bu sorularda `yanlis` sayılır, çünkü hepsinin cevabı var.
- **Neden:** yalnızca yanlışlarda, aşağıdan bir harf. Birden çok hata varsa cevabı ilk bozanı seç.

| Harf | Anlamı |
|---|---|
| W | Yanlış araç: SQL hiç çağrılmadı |
| V | Aranan değer veritabanında başka türlü yazılıyor (ör. ad, unvan, seviye, uydurma kod) |
| K | Değer yanlış sütunda arandı (ör. derslik kodu, ders kodu sütununda) |
| E | Sorgu hata verdi, çalışan bir sorguya ulaşamadı |
| L | Sorgu çalıştı ama başka bir şey sordu |
| A | Doğru satırlar geldi, cevap yanlış veya eksik |

Claude'un etiketleri burada yok. Bitirmeden `scripts/wp2_etiketler.py` dosyasına bakma, yoksa kontrolün anlamı kalmaz.
Emin olamadığın yerde not satırına yaz.

Kontrol eden:
"""


def prepare(runs):
    if OUT.exists():
        sys.exit(f"{OUT} zaten var, üzerine yazılmadı.")
    questions = {q["id"]: q for q in read_jsonl(QUESTIONS)}
    records = [{r["id"]: r for r in read_jsonl(Path(runs) / f"agentic-ytu-test-q4-s{s}.jsonl")} for s in range(3)]
    rng, used, chosen = random.Random(0), set(), []
    for cause in sorted(SAMPLE, key=lambda c: sum(c in v for v in LABELS.values())):  # az soruda gecen etiket once
        pool = [(i, s) for i, v in LABELS.items() for s in range(3) if v[s] == cause]
        rng.shuffle(pool)
        for i, s in pool:
            if i not in used and sum(c == cause for *_, c in chosen) < SAMPLE[cause]:  # her soru en cok bir kez
                used.add(i)
                chosen.append((i, s, cause))
    assert len(chosen) == sum(SAMPLE.values())
    rng.shuffle(chosen)
    parts = [GUIDE]
    for n, (i, s, _) in enumerate(chosen, 1):
        q, r = questions[f"sql-{i}"], records[s][f"sql-{i}"]
        parts.append(f"---\n\n## {n}. sql-{i}, seed {s}\n\n**Soru:** {q['question']}\n\n**Doğru cevap:** {q['answer']}\n\n**Ajanın adımları:**\n")
        for step in (x for x in r["steps"] if x["type"] == "tool"):
            args = step["arguments"]
            text = str(args.get("sql") or args.get("query") or args) if isinstance(args, dict) else str(args)
            output = step["output"] if len(step["output"]) < 1500 else step["output"][:1500] + "\n[... kısaltıldı]"
            parts.append(f"`{step['tool']}`\n\n```\n{text}\n```\n\nSonuç:\n\n```\n{output}\n```\n")
        parts.append("**Ajanın cevabı:**\n\n" + "\n".join("> " + line for line in r["answer"].splitlines()) + "\n\nKarar:\nNeden:\nNot:\n")
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(OUT, len(chosen), "cevap")


def compare():
    text = OUT.read_text(encoding="utf-8")
    rows = re.findall(r"^## \d+\. sql-(\d+), seed (\d)$.*?^Karar:(.*?)$\s*^Neden:(.*?)$", text, re.M | re.S)
    same = same_cause = both_wrong = same_judge = 0
    for i, s, verdict, cause in rows:
        verdict, cause, label = verdict.strip().lower().translate(str.maketrans("ığş", "igs")), cause.strip().upper(), LABELS[i][int(s)]
        if verdict not in ("dogru", "yanlis") or (verdict == "yanlis" and cause not in set(CAUSES) - {"C"}):
            sys.exit(f"sql-{i} seed {s}: Karar veya Neden eksik ya da hatalı.")
        agree = (verdict == "dogru") == (label == "C")
        same += agree
        same_judge += (verdict == "dogru") == (FINAL[i][int(s)] == "C")
        if verdict == "yanlis" and label != "C":
            both_wrong += 1
            same_cause += cause == label
        if not agree or (label != "C" and cause != label):
            print(f"farklı: sql-{i} seed {s}, insan {verdict} {cause}, Claude {label} ({CAUSES[label]})")
    print(f"karar Claude ile aynı: {same}/{len(rows)} | judge ile aynı: {same_judge}/{len(rows)} | ikisinin de yanlış dediği cevaplarda neden aynı: {same_cause}/{both_wrong}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["hazirla"]:
        prepare(sys.argv[2] if len(sys.argv) > 2 else "data/runs")
    elif sys.argv[1:] == ["karsilastir"]:
        compare()
    else:
        sys.exit(__doc__)
