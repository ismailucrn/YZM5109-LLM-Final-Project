"""SQL ve çok adımlı test sorularının hata dökümü (docs/hata-analizi-sql-cok-adimli.md). Modeli çalıştırmaz.

    PYTHONPATH=. python scripts/analiz_hata.py > data/runs/analiz-hata.txt

Doğru/yanlış kararı judge'ındır (data/judge/ayrinti-test-asil.jsonl). Hata nedenlerini Claude, cevapları ve adımları okuyarak
verdi, insan kontrolü yapılmadı. Kayıtlar: data/runs/{naive,advanced,agentic}-ytu-test-q4-s{0,1,2}.jsonl
"""
from collections import Counter

from rag.data import read_jsonl
from rag.runs import shown_ids

SYSTEMS = ("naive", "advanced", "agentic")
SQL_CAUSES = {
    "C": "doğru",
    "V": "süzgeç değeri veritabanındaki yazımla aynı değil",
    "W": "yanlış araç: SQL hiç çağrılmadı",
    "K": "değer yanlış sütunda arandı",
    "L": "sorgu çalıştı ama soruyu tam karşılamıyor (eksik sütun, yanlış tablo veya sıralama)",
    "E": "hata mesajından sonra çalışan sorguya ulaşamadı",
    "A": "gereken satırlar geldi, cevap yanlış veya eksik",
}
# Agentic, soru numarası: seed 0, 1, 2. Kategoriler Mert'in scripts/analiz_wp2.py dosyasındakilerdir, C kararı judge'ındır.
SQL = {
    "002": "WWL", "003": "CLL", "004": "ACC", "005": "CCV", "006": "VCC", "008": "LKL", "009": "LKV", "010": "VVV", "011": "VVV",
    "012": "KKK", "013": "CCC", "014": "AVC", "016": "CCC", "017": "WWL", "018": "WWW", "019": "ECE", "020": "KKK", "022": "VVV",
    "023": "CKC", "024": "CAV", "026": "VEC", "027": "CCC", "028": "VVV", "029": "ELL", "030": "WWW", "031": "CCW", "033": "CWC",
    "034": "VVV", "035": "CCC", "036": "WWV", "037": "EVE", "038": "KKK", "039": "CCV", "040": "WWW", "041": "VVV", "042": "AAA",
    "044": "WWW", "045": "WWW", "046": "VVV", "047": "EEE", "048": "LLL", "049": "VVV", "050": "EEV",
}
COK_CAUSES = {
    "a": "yanlış değer veya iki taraf karıştı",
    "b": "istenen bilgilerden biri eksik",
    "c": "belge elinde olduğu halde 'bilgi yok' dedi",
    "d": "parçalar okundu, karşılaştırma veya hesap yanlış",
    "j": "judge kararı tartışmalı, cevap özünde doğru",
}
# İki kanıt da modele ulaştığı halde doğru sayılmayan cevaplar. "." = bu grupta değil
COK = {
    "naive": {"006": "aaa", "008": "ddd", "012": "ccc", "018": ".aa", "021": "..a", "026": ".a.", "029": "aa.", "035": "..a",
              "040": "ccc", "042": "aaa", "047": "bbb"},
    "advanced": {"008": "ddd", "009": "..d", "023": "c.a", "025": ".b.", "027": "..c", "029": "aaa", "040": "ccc", "042": "dca",
                 "043": "jca", "047": "bbb", "050": ".j."},
    "agentic": {"006": ".da", "008": "d.d", "012": ".c.", "021": "..a", "038": ".a.", "047": "abb"},
}

test = {q["id"]: q for q in read_jsonl("data/questions/ytu_rag_qa.jsonl") if q["split"] == "test"}
runs = {(y, s, r["id"]): r for y in SYSTEMS for s in range(3) for r in read_jsonl(f"data/runs/{y}-ytu-test-q4-s{s}.jsonl")}
verdict = {(d["system"], d["seed"], d["id"]): d["label"] for d in read_jsonl("data/judge/ayrinti-test-asil.jsonl")}
of_type = lambda t: [i for i, q in test.items() if q["type"] == t]

ids = of_type("sql")
assert sorted(SQL) == sorted(i[4:] for i in ids)
print(f"== SQL, agentic: {len(ids)} soru, 3 seed")
for c, text in SQL_CAUSES.items():
    hit = [(i, s) for i in ids for s in range(3) if SQL[i[4:]][s] == c]
    assert all((verdict["agentic", s, i] == "dogru") == (c == "C") for i, s in hit)
    print(f"{text}: {len(hit)} cevap, {len({i for i, _ in hit})} soru, judge {dict(Counter(verdict['agentic', s, i] for i, s in hit))}")
for y in ("naive", "advanced"):
    print(y, dict(Counter(verdict[y, s, i] for i in ids for s in range(3))),
          "doğru:", sorted({i for i in ids for s in range(3) if verdict[y, s, i] == "dogru"}))

ids = of_type("cok")
count = lambda y, s, i: sum(e in shown_ids(runs[y, s, i]) for e in test[i]["evidence"])
print(f"\n== Çok adımlı: {len(ids)} soru, 3 seed")
for y in SYSTEMS:
    print(f"{y} (gelen kanıt, judge):", dict(sorted(Counter((count(y, s, i), verdict[y, s, i]) for i in ids for s in range(3)).items())))
    failed = {(i[4:], s) for i in ids for s in range(3) if count(y, s, i) == 2 and verdict[y, s, i] != "dogru"}
    assert failed == {(i, s) for i, v in COK[y].items() for s in range(3) if v[s] != "."}, y
    causes = Counter("".join(COK[y].values()))
    print("  iki kanıt da vardı, doğru değil:", {text: causes[c] for c, text in COK_CAUSES.items()})
    print("  üç seed'de de doğru:", sum(all(verdict[y, s, i] == "dogru" for s in range(3)) for i in ids),
          "| hiç doğru değil:", sum(all(verdict[y, s, i] != "dogru" for s in range(3)) for i in ids))
tools = lambda r: [x["tool"] for x in r["steps"] if x["type"] == "tool"]
print("agentic (araçlar, gelen kanıt, judge):", dict(sorted(Counter(
    ("+".join(sorted(set(tools(runs["agentic", s, i])))) or "yok", count("agentic", s, i), verdict["agentic", s, i])
    for i in ids for s in range(3)).items())))
print("agentic, birden çok search_docs:", sum(tools(runs["agentic", s, i]).count("search_docs") > 1 for i in ids for s in range(3)))
both = [(i, s) for i in ids for s in range(3) if count("naive", s, i) == count("agentic", s, i) == 2]
print("naive ve agentic'in ikisine de tam kanıt gelen:", len(both), "koşu,", len({i for i, _ in both}), "soru, doğru:",
      {y: sum(verdict[y, s, i] == "dogru" for i, s in both) for y in ("naive", "agentic")})
print("dokuz koşunun hiçbirinde doğru değil:", [i for i in ids if all(verdict[y, s, i] != "dogru" for y in SYSTEMS for s in range(3))])
