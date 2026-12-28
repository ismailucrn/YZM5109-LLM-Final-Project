"""Soruların öğrenci diliyle yazılmış hallerini denetler ve üç sistemin okuyabileceği soru dosyalarına çevirir.

    python scripts/student_questions.py

Okur:  data/questions/ytu_rag_qa.jsonl ve data/questions/ogrenci_yazim.csv (id;tur;asil;ogrenci;karar;not)
Yazar: data/questions/ytu_rag_qa-karaktersiz.jsonl   küçük harf, Türkçe karakter ve noktalama yok. Otomatik
       data/questions/ytu_rag_qa-ogrenci.jsonl       elle yazılan hal: üsttekine ek olarak yazım hatası, kısaltma, konuşma dili

Yalnızca `question` değişir. Kimlik, doğru cevap, kanıt ve dev/test ayrımı aynı kaldığı için `rag.judge` ve `rag.oracle` olduğu gibi
çalışır: ikisi de asıl soru dosyasını okur, yani judge soruyu öğrenci diliyle değil asıl haliyle görür.
`karar` sütununa `ret` yazılan soru iki dosyaya da girmez. `ogrenci` sütunu düzeltilirse betik yeniden çalıştırılır.
"""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag.data import read_jsonl  # noqa: E402

FOLDER = ROOT / "data/questions"
QUESTIONS = FOLDER / "ytu_rag_qa.jsonl"
TRIAL = ROOT / "scripts/deneme_sorulari.jsonl"
SHEET = FOLDER / "ogrenci_yazim.csv"
WRITINGS = ("karaktersiz", "ogrenci")
FOLD = str.maketrans("çğıöşüâîûÇĞİIÖŞÜÂÎÛ", "cgiosuaiucgiiosuaiu")


def plain(text):
    """Telefonda aceleyle yazılmış gibi: Türkçe karakter, büyük harf ve noktalama yok. Kelimeler değişmez."""
    text = re.sub(r"['’\"“”]", "", text.translate(FOLD).lower())
    text = re.sub(r"[?!;:,()]|\.(?!\d)", " ", text)  # 13.00 ve 2.50 bozulmaz
    return " ".join(text.split())


def numbers(text):
    return Counter(re.findall(r"\d+", text))


def read_sheet(path=SHEET):
    with open(path, encoding="utf-8-sig", newline="") as f:
        head = f.readline()
        f.seek(0)
        return list(csv.DictReader(f, delimiter=";" if head.count(";") >= head.count(",") else ","))


def check(rows, originals):
    """`originals`: {kimlik: asıl soru}. Anlamı koruduğunu denetleyemez, onu insan kontrol eder."""
    errors, seen = [], Counter(r["id"] for r in rows)
    errors += [f"{i}: {n} kez yazılmış" for i, n in seen.items() if n > 1]
    errors += [f"{i}: öğrenci dili yok" for i in originals if i not in seen]
    for r in rows:
        i, new = r["id"], r["ogrenci"].strip()
        if i not in originals:
            errors.append(f"{i}: böyle bir soru yok")
            continue
        if r["asil"] != originals[i]:
            errors.append(f"{i}: asıl soru sonradan değişmiş, öğrenci dili de gözden geçirilmeli")
        if not new:
            errors.append(f"{i}: boş")
        if new != new.translate(FOLD).lower():
            errors.append(f"{i}: Türkçe karakter veya büyük harf var")
        if numbers(new) != numbers(originals[i]):
            errors.append(f"{i}: sayılar asıl soruyla aynı değil")
        if r["karar"].strip().lower() not in ("", "ok", "ret"):
            errors.append(f"{i}: karar boş, ok veya ret olmalı")
    return errors


def load_writings(sheet=SHEET, questions=QUESTIONS):
    """{kimlik: {"asil", "karaktersiz", "ogrenci"}}. Reddedilen sorular yoktur. Hata varsa durur."""
    originals = {q["id"]: q["question"] for q in read_jsonl(TRIAL) + read_jsonl(questions)}
    rows = read_sheet(sheet)
    errors = check(rows, originals)
    if errors:
        raise SystemExit("\n".join(f"HATA {e}" for e in errors))
    return {r["id"]: {"asil": r["asil"], "karaktersiz": plain(r["asil"]), "ogrenci": r["ogrenci"].strip()}
            for r in rows if r["karar"].strip().lower() != "ret"}


def main():
    writings, rows = load_writings(), read_sheet()
    questions = read_jsonl(QUESTIONS)
    for name in WRITINGS:
        out = QUESTIONS.with_name(f"{QUESTIONS.stem}-{name}.jsonl")
        kept = [{**q, "question": writings[q["id"]][name], "asil_soru": q["question"]} for q in questions if q["id"] in writings]
        out.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in kept), encoding="utf-8")
        print(f"{len(kept)} soru -> {out.relative_to(ROOT)}")
    same = sum(w["karaktersiz"] == w["ogrenci"] for w in writings.values())
    print(f"İnsan kontrolü bekleyen: {sum(not r['karar'].strip() for r in rows)}/{len(rows)}. Karaktersiz halinden farkı olmayan: {same}")


if __name__ == "__main__":
    main()
