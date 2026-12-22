"""Islenmis veriyi denetler ve <klasor>/kalite_raporu.md dosyasini yazar. Hata varsa cikis kodu 1 olur.

Kullanim (depo kokunden): python scripts/check_data.py [klasor] [hotpotqa_klasoru]
"""
import csv
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from statistics import median

from build_corpus import GUNLER

DIRT = {
    "sayfa altlığı": r"Doküman No|Revizyon No ?:|\(Form No:",
    "HTML kalıntısı": r"</?(?:p|div|span|br|a|table|td|tr|strong|nowiki|ref|ruby)\b|&(?:amp|nbsp|quot|lt|gt|#\d+);",
    "bozuk karakter": "[\ufffd\u00ad\u200b\ufeff\ue000-\uf8ff]",
    "kişisel e-posta (gmail vb.)": r"@(?:gmail|hotmail|outlook|yahoo)\.",
    "11 haneli kimlik numarası": r"(?<![\d+])[1-9]\d{10}(?!\d)",
}
SOURCE_GAPS = {"yo-014": {14}, "yo-098": {15}}  # resmi belgenin kendi numaralama hatalari


def load(path):
    return [json.loads(x) for x in open(path, encoding="utf-8")]


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "data/processed")
    hotpot = Path(sys.argv[2] if len(sys.argv) > 2 else "data/hotpotqa")
    results = []

    def check(name, bad, total):
        bad = list(bad)
        results.append((name, total, bad))

    # Metin parcalari
    docs, chunks = load(folder / "ytu_clean.jsonl"), load(folder / "ytu_chunks.jsonl")
    by_id = {d["id"]: d for d in docs}
    sizes = [len(c["metin"].split()) for c in chunks]
    check("Parça kimlikleri benzersiz", [i for i, n in Counter(c["chunk_id"] for c in chunks).items() if n > 1], len(chunks))
    check("Her parçanın belgesi var ve belge güncel", [c["chunk_id"] for c in chunks if not by_id.get(c["doc_id"], {}).get("guncel")], len(chunks))
    check("Her güncel belgenin en az bir parçası var", {d["id"] for d in docs if d["guncel"]} - {c["doc_id"] for c in chunks}, sum(d["guncel"] for d in docs))
    check("Parça uzunluğu 8-400 kelime", [c["chunk_id"] for c, n in zip(chunks, sizes) if not 8 <= n <= 400], len(chunks))
    check("Her parça belge adıyla başlıyor", [c["chunk_id"] for c in chunks if not c["metin"].startswith(c["belge"])], len(chunks))
    check("Kaynak adresi dolu", [c["chunk_id"] for c in chunks if not (c["url"] or "").startswith("http")], len(chunks))
    check("Aynı metin iki parçada yok", [t[:60] for t, n in Counter(c["metin"] for c in chunks).items() if n > 1], len(chunks))
    for name, pattern in DIRT.items():
        check(f"Kalıntı yok: {name}", [c["chunk_id"] for c in chunks if re.search(pattern, c["metin"])], len(chunks))
    for d in (d for d in docs if d["guncel"] and d["kategori"] in ("yonetmelik", "yonerge")):
        found = {int(m[1]) for c in chunks if c["doc_id"] == d["id"] for m in [re.match(r".*#m(\d+)", c["chunk_id"])] if m}
        repealed = {int(x) for x in re.findall(r"(?i)madde (\d+)[^\n]{0,60}\((?:mülga|yürürlükten)", d["metin"])}
        gaps = set(range(1, max(found, default=0) + 1)) - found - repealed - SOURCE_GAPS.get(d["id"], set())
        if gaps or not found:
            results.append((f"Madde numaraları kesintisiz: {d['baslik']}", max(found, default=0), sorted(gaps) or ["madde bulunamadı"]))
    results.append(("Diğer yönetmelik ve yönergelerde madde numaraları kesintisiz", sum(d["guncel"] and d["kategori"] in ("yonetmelik", "yonerge") for d in docs), []))

    # Veritabani
    db = sqlite3.connect(f"file:{folder / 'ytu.db'}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    rows = {t: db.execute(f"SELECT * FROM {t}").fetchall() for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}
    exams, classes, events = rows["sinavlar"], rows["ders_programi"], rows["akademik_takvim"]

    def hours_ok(r):
        a, b = (datetime.strptime(r[k], "%H:%M") for k in ("baslangic", "bitis"))
        return a < b and a.hour >= 8 and b.hour <= 21

    check("Her sınavda ders, tarih, gün, başlangıç ve bitiş saati var",
          [r["id"] for r in exams if not all(r[k] for k in ("ders_adi", "tarih", "gun", "baslangic", "bitis", "donem"))], len(exams))
    check("Sınav tarihi ile haftanın günü uyuşuyor", [r["id"] for r in exams if GUNLER[date.fromisoformat(r["tarih"]).weekday()] != r["gun"]], len(exams))
    check("Her derste ders, gün, başlangıç ve bitiş saati var",
          [r["id"] for r in classes if not all(r[k] for k in ("ders_kodu", "ders_adi", "gun", "baslangic", "bitis", "donem"))], len(classes))
    check("Başlangıç saati bitişten önce, saatler 08-21 arasında", [r["id"] for r in [*exams, *classes] if not hours_ok(r)], len(exams) + len(classes))
    check("Dersliği olmayan her sınavın açıklaması var", [r["id"] for r in exams if not r["derslik"] and not r["notlar"]], len(exams))
    keys = Counter((r["donem"], r["sinav_turu"], r["ders_kodu"], r["ders_adi"], r["seviye"]) for r in exams)
    check("Bir dersin aynı dönemde aynı türden tek sınavı var", [k for k, n in keys.items() if n > 1], len(exams))
    same = Counter((r["donem"], r["seviye"], r["sinif"], r["gun"], r["baslangic"], r["ders_kodu"], r["sube"]) for r in classes)
    check("Ders programında yinelenen satır yok", [k for k, n in same.items() if n > 1], len(classes))
    known = {c["kod"] for c in rows["dersler"]}
    check("Bölüm dersleri (YZM) ders tablosuna bağlı",
          [f"{r['ders_kodu']} {r['ders_adi']}" for r in [*exams, *classes] if (r["ders_kodu"] or "") in known and not r["ders_id"]], len(exams) + len(classes))
    check("Takvimde tarih sırası ve gün adları doğru",
          [r["id"] for r in events if r["baslangic"] > r["bitis"] or any(GUNLER[date.fromisoformat(r[k]).weekday()] != r[k + "_gun"] for k in ("baslangic", "bitis"))], len(events))
    # Guncel sinavlar akademik takvimdeki sinav haftalarina dusmeli
    term = db.execute("SELECT DISTINCT donem FROM sinavlar WHERE guncel = 1").fetchall()
    outside, weeks = [], 0
    for r in (r for r in exams if r["guncel"]):
        level = "Lisans" if r["seviye"] == "Lisans" else "Lisansüstü"
        word = f"%{r['sinav_turu']} Sınav%"
        spans = db.execute("SELECT baslangic, bitis FROM akademik_takvim WHERE donem = ? AND seviye = ? AND kategori = 'ders-sinav' AND etkinlik LIKE ? AND etkinlik NOT LIKE '%Not Giriş%'",
                           (r["donem"], level, word)).fetchall()
        weeks += bool(spans)
        if spans and not any(a <= r["tarih"] <= b for a, b in spans):
            outside.append(f"{r['ders_kodu']} {r['sinav_turu']} {r['tarih']}")
    rooms = Counter()
    for r in (r for r in classes if r["guncel"] and r["derslik"]):
        for other in classes:
            if other["guncel"] and other["id"] > r["id"] and other["derslik"] == r["derslik"] and other["gun"] == r["gun"] \
                    and other["baslangic"] < r["bitis"] and r["baslangic"] < other["bitis"]:
                rooms[f"{r['derslik']} {r['gun']} {r['ders_kodu']}/{other['ders_kodu']}"] += 1
    check("Güncel ders programında aynı derslikte çakışan ders yok", rooms, sum(r["guncel"] for r in classes))
    check("Yabancı anahtarlar geçerli", [tuple(x) for x in db.execute("PRAGMA foreign_key_check")], sum(map(len, rows.values())))

    # HotpotQA
    questions, paragraphs = load(hotpot / "questions.jsonl"), {p["doc_id"]: p for p in load(hotpot / "corpus.jsonl")}
    check("HotpotQA: 200 soru, kimlikler benzersiz", [] if len({q["id"] for q in questions}) == 200 == len(questions) else [len(questions)], len(questions))
    check("HotpotQA: kanıt cümleleri var ve dolu",
          [q["id"] for q in questions for f in q["supporting_facts"]
           if f["doc_id"] not in q["context_ids"] or not "".join(paragraphs[f["doc_id"]]["sentences"][f["sent_id"]:f["sent_id"] + 1]).strip()], len(questions))
    check("HotpotQA: yanıt paragraflarda geçiyor (evet/hayır dışında)",
          [q["id"] for q in questions if q["answer"] not in ("yes", "no") and not any(
              q["answer"].lower() in (paragraphs[i]["title"] + " " + paragraphs[i]["text"]).lower() for i in q["context_ids"])], len(questions))
    check("HotpotQA: etiket kalıntısı yok", [p["doc_id"] for p in paragraphs.values() if re.search(DIRT["HTML kalıntısı"], p["text"])], len(paragraphs))

    failed = [r for r in results if r[2]]
    log = list(csv.DictReader(open(folder / "ytu_kararlar.csv", encoding="utf-8")))
    out = ["# Veri kalite raporu", "", "Bu dosyayı `scripts/check_data.py` üretir.", "", "## Sayılar", "",
           f"- Belgeler: {len(log)} toplam. " + ", ".join(f"{n} {k}" for k, n in Counter(
               {"tut": "metin aramasında", "arsiv": "arşivde", "veritabani": "yalnızca veritabanında", "cikar": "çıkarıldı"}[r["karar"]] for r in log).items()),
           f"- Parçalar: {len(chunks)} (ortanca {median(sizes):.0f}, en uzun {max(sizes)} kelime)",
           "- Parçalar, türe göre: " + ", ".join(f"{k} {n}" for k, n in Counter(c["kategori"] for c in chunks).most_common()),
           "- Veritabanı: " + ", ".join(f"`{t}` {len(r)}" for t, r in rows.items()),
           f"- HotpotQA: {len(questions)} soru, {len(paragraphs)} paragraf", "", "## Denetimler", "",
           f"{len(results) - len(failed)}/{len(results)} denetim geçti.", "", "| Denetim | Bakılan | Sonuç |", "|---|---|---|"]
    out += [f"| {n} | {t} | {'geçti' if not b else f'{len(b)} sorun: ' + ', '.join(map(str, b[:5]))} |" for n, t, b in results]
    out += ["", "## Sınav haftası karşılaştırması", "",
            f"Güncel sınavların {weeks} tanesi akademik takvimdeki sınav haftalarıyla karşılaştırıldı. Hafta dışında kalanlar (hata değildir, bölüm böyle ilan etmiştir): "
            + (", ".join(outside) or "yok") + ".", "", "## Kaynaktaki numara hataları", "",
            "- YÖ-014'te 14. madde yoktur, numara 13'ten 15'e atlar.", "- YÖ-098'de 15. madde yanlışlıkla 13 diye numaralanmıştır (`yo-098#m13b`).",
            "", "## Metin aramasına girmeyen belgeler", "", "| Belge | Karar | Neden |", "|---|---|---|"]
    out += [f"| {r['baslik']} | {r['karar']} | {r['neden']} |" for r in log if r["karar"] in ("cikar", "arsiv")]
    out += ["", "## Dosya özetleri (SHA-256)", ""]
    for p in (folder / "ytu_clean.jsonl", folder / "ytu_chunks.jsonl", hotpot / "questions.jsonl", hotpot / "corpus.jsonl"):
        out.append(f"- `{p.name}`: `{hashlib.sha256(p.read_bytes()).hexdigest()[:16]}`")
    dump = "\n".join(db.iterdump())
    out.append(f"- `ytu.db` (içerik): `{hashlib.sha256(dump.encode()).hexdigest()[:16]}`")
    (folder / "kalite_raporu.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(results) - len(failed)}/{len(results)} denetim geçti")
    for n, t, b in failed:
        print("HATA", n, b[:8])
    print("sinav haftasi disinda:", outside, "| karsilastirilan:", weeks, "| donem:", [t[0] for t in term])
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
