"""Ders, ders programi, sinav ve akademik takvim bilgisini SQLite veritabanina koyar.

Kullanim (depo kokunden): python scripts/build_db.py [klasor] [ham_klasor]
Girdi:  <klasor>/ytu_corpus.jsonl, <ham_klasor>/mevzuat/takvim-*.xlsx, scripts/sentetik_derslikler.csv
Cikti:  <klasor>/ytu.db
Derslik kapasiteleri disinda her deger resmi belgeden gelir; kapasiteler uydurmadir (kapasite_sentetik = 1).
"""
import csv
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

from build_corpus import AYLAR, GUNLER, calendar_events, lower_tr, one_line

CURRENT = "2026-2027"
SCHEMA = """
CREATE TABLE dersler (
  ders_id INTEGER PRIMARY KEY,      -- Bologna kayit numarasi; ayni kod iki farkli derse verilmis olabilir
  kod TEXT NOT NULL, ad TEXT NOT NULL,
  yerel_kredi REAL, akts REAL, ders_saati INTEGER, uygulama_saati INTEGER, lab_saati INTEGER,
  yariyil TEXT, dil TEXT, seviye TEXT, onkosul TEXT, koordinator TEXT, ogretim_uyesi TEXT,
  mufredatta INTEGER NOT NULL,      -- 1: guncel program sayfasindaki mufredatta bu ad ve kodla var
  url TEXT NOT NULL);
CREATE TABLE mufredat (
  id INTEGER PRIMARY KEY, program TEXT NOT NULL, seviye TEXT NOT NULL,
  bolum TEXT NOT NULL,              -- '1.Yıl - Güz Yarıyılı' veya secmeli grubu
  kod TEXT NOT NULL, ad TEXT NOT NULL, ders_saati INTEGER, uygulama_saati INTEGER, lab_saati INTEGER,
  yerel_kredi REAL, akts REAL, url TEXT NOT NULL);
CREATE TABLE derslikler (
  kod TEXT PRIMARY KEY, fakulte TEXT,
  kapasite INTEGER NOT NULL, kapasite_sentetik INTEGER NOT NULL DEFAULT 1);  -- 1: kapasite gercek degil
CREATE TABLE ders_programi (
  id INTEGER PRIMARY KEY,
  donem TEXT NOT NULL,              -- '2026-2027 Güz'
  donem_baslangic TEXT, donem_bitis TEXT,  -- derslerin ilk ve son gunu (YYYY-AA-GG), biliniyorsa
  seviye TEXT NOT NULL,             -- 'Lisans' veya 'Yüksek Lisans'
  sinif INTEGER, gun TEXT NOT NULL, gun_no INTEGER NOT NULL,  -- 1: Pazartesi ... 7: Pazar
  baslangic TEXT NOT NULL, bitis TEXT NOT NULL,               -- 'SS:DD'
  ders_kodu TEXT NOT NULL, sube TEXT, ders_adi TEXT NOT NULL,
  tur TEXT NOT NULL,                -- 'ders' veya 'uygulama/laboratuvar'
  ogretim_uyesi TEXT, derslik TEXT, cevrimici INTEGER NOT NULL, notlar TEXT,
  ders_id INTEGER REFERENCES dersler(ders_id), guncel INTEGER NOT NULL, belge TEXT NOT NULL, url TEXT NOT NULL);
CREATE TABLE sinavlar (
  id INTEGER PRIMARY KEY, donem TEXT NOT NULL, seviye TEXT NOT NULL,
  sinav_turu TEXT NOT NULL,         -- 'Vize', '2. Vize', 'Final', 'Bütünleme'
  tarih TEXT NOT NULL,              -- YYYY-AA-GG
  gun TEXT NOT NULL, baslangic TEXT NOT NULL, bitis TEXT NOT NULL,
  sinif INTEGER, ders_kodu TEXT, ders_adi TEXT NOT NULL,
  derslik TEXT,                     -- birden cok derslik virgulle ayrilir
  notlar TEXT, ders_id INTEGER REFERENCES dersler(ders_id), guncel INTEGER NOT NULL, belge TEXT NOT NULL, url TEXT NOT NULL);
CREATE TABLE derslik_kullanimi (    -- bir derslikteki her ders ve sinav icin bir satir
  derslik TEXT NOT NULL REFERENCES derslikler(kod), ders_programi_id INTEGER REFERENCES ders_programi(id),
  sinav_id INTEGER REFERENCES sinavlar(id));
CREATE TABLE akademik_takvim (
  id INTEGER PRIMARY KEY, donem TEXT NOT NULL, seviye TEXT NOT NULL,  -- 'Lisans' veya 'Lisansüstü'
  kategori TEXT NOT NULL,           -- 'ders-sinav', 'gecis-basvuru', 'tatil'
  surec TEXT, etkinlik TEXT NOT NULL,
  baslangic TEXT NOT NULL, baslangic_gun TEXT NOT NULL, bitis TEXT NOT NULL, bitis_gun TEXT NOT NULL,
  aciklama TEXT, url TEXT NOT NULL);
"""
ROOM = re.compile(r"\b([A-F])-?(B?)-?(\d{2,3})\b(?: ?\((\w+)\))?")
CODE = re.compile(r"\b([A-ZÇĞİÖŞÜ]{3}\d{4})(?:\.(\d+))?")
SERVICE = "Servis dersi: sınavın zaman ve derslik bilgisini ilgili bölüm yayımlar."
# Cizelge hucresi ile dipnotu farkli saat veren sinavlar: (belge, kod) -> (baslangic, bitis, not)
FOOTNOTES = {
    ("dosya-2026-2027-guz-vize-sinav-programi_2", "YZM1041"):
        ("09:30", None, "Dipnota göre sınav 09:30'da başlar; çizelgede 09:00-09:50 aralığında."),
    ("dosya-2025-2026-bahar-final-sinav-programi_0", "MDB1032"):
        ("10:30", "12:00", "Dipnota göre sınav 10:30-12:00 arasında; çizelgede 10:00-12:00."),
    ("dosya-2025-2026-bahar-final-sinav-programi_0", "MDB1052"):
        ("10:30", "12:00", "Dipnota göre sınav 10:30-12:00 arasında; çizelgede 10:00-12:00."),
}


def norm(s):
    return re.sub(r"\W+", " ", lower_tr(s)).strip()


def num(s):
    return float(s.replace(",", ".")) if s and re.fullmatch(r"[\d.,]+", s) else None


def parse_cell(text):
    """'YZM2061 İstatistik ve Olasılık / Doç. Dr. Figen Özen / B020 (EEF)' -> alanlar."""
    m = re.search(r"(?:^| / | - | )((?:Prof|Doç|Dr|Öğr|Arş)\. .*?)(?= / |$)", text)
    teacher = one_line(m[1]) if m else None
    rest = text.replace(m[1], " ") if m else text
    rooms = [(a + b + c, f) for a, b, c, f in ROOM.findall(rest)]
    rest = ROOM.sub(" ", rest)
    codes = CODE.findall(rest)
    rest = CODE.sub(" ", rest)
    g = re.search(r"\bGr\.? ?(\d+)", rest)
    online = bool(re.search(r"\bonline\b", rest, re.I))
    marks = "".join(c for c in "*†" if c in rest)
    rest = re.sub(r"\bGr\.? ?\d+|\(?\bonline\b\)?|[*†]|\(STAJ\)", " ", rest, flags=re.I)
    name = re.sub(r"^[\s/,-]+|[\s/,-]+$", "", one_line(re.sub(r"\s/\s", " ", rest)))
    if g:
        codes = [(c, g[1]) for c, _ in codes]
    return codes, name, teacher, rooms, online, marks


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "data/processed")
    raw = Path(sys.argv[2] if len(sys.argv) > 2 else "data/raw/ytu")
    docs = [json.loads(x) for x in open(folder / "ytu_corpus.jsonl", encoding="utf-8")]
    target = folder / "ytu.db"
    target.unlink(missing_ok=True)
    db = sqlite3.connect(target)
    db.executescript(SCHEMA)

    def insert(table, **row):
        cur = db.execute(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values()))
        return cur.lastrowid

    # Mufredat ve dersler
    planned = set()
    for d in (d for d in docs if d["kategori"] == "program"):
        level = "Lisans" if "Lisans Programı (%100" in d["baslik"] else "Yüksek Lisans" if "Yüksek Lisans" in d["baslik"] else "Doktora"
        section = ""
        for line in d["metin"].partition("\nMüfredat\n")[2].split("\n"):
            c = line.split(" | ")
            if len(c) == 8 and c[0] != "Kodu":
                planned.add((c[0], norm(c[2])))
                insert("mufredat", program=d["baslik"], seviye=level, bolum=section, kod=c[0], ad=c[2], ders_saati=num(c[3]),
                       uygulama_saati=num(c[4]), lab_saati=num(c[5]), yerel_kredi=num(c[6]), akts=num(c[7]), url=d["url"])
            elif line and c[0] != "Kodu" and "Toplam" not in line:
                section = line
    courses = {}
    for d in (d for d in docs if d["kategori"] == "ders"):
        f = dict(re.findall(r"(?m)^([^:\n]{3,40}): (.+)$", d["metin"]))
        code, name = d["baslik"].split(" ", 1)
        cid = int(d["id"].rsplit("-", 1)[1])
        insert("dersler", ders_id=cid, kod=code, ad=name, yerel_kredi=num(f.get("Yerel Kredi")), akts=num(f.get("AKTS")),
               ders_saati=num(f.get("Ders (saat/hafta)")), uygulama_saati=num(f.get("Uygulama (saat/hafta)")),
               lab_saati=num(f.get("Laboratuar (saat/hafta)")), yariyil=f.get("Yarıyıl"), dil=f.get("Dersin Dili"),
               seviye=f.get("Dersin Seviyesi"), onkosul=f.get("Önkoşullar"), koordinator=f.get("Dersin Koordinatörü"),
               ogretim_uyesi=f.get("Dersi Veren(ler)"), mufredatta=int((code, norm(name)) in planned), url=d["url"])
        courses.setdefault(code, []).append((cid, norm(name)))

    def course_id(code, name):
        found = courses.get(code, [])
        exact = [i for i, n in found if n == norm(name)]
        return exact[0] if exact else found[0][0] if len(found) == 1 else None

    # Akademik takvim
    span = {}
    for path in sorted((raw / "mevzuat").glob("takvim-*.xlsx")):
        level = "Lisansüstü" if "lisansustu" in path.name else "Lisans"
        url = next(d["url"] for d in docs if d["id"] == path.stem)
        for e in calendar_events(path):
            a, b = e["baslangic"], e["bitis"]
            insert("akademik_takvim", donem=e["donem"], seviye=level, kategori=e["kategori"], surec=e["grup"] or None, etkinlik=e["etkinlik"],
                   baslangic=a.isoformat(), baslangic_gun=GUNLER[a.weekday()], bitis=b.isoformat(), bitis_gun=GUNLER[b.weekday()],
                   aciklama=e["aciklama"] or None, url=url)
            low = lower_tr(e["etkinlik"])
            key = (e["donem"], "Lisans" if level == "Lisans" else "Yüksek Lisans")
            if re.fullmatch(r"(güz|bahar) yarıyılı (başlangıcı|derslerinin başlangıcı)|derslerin başlaması", low):
                span.setdefault(key, {})["a"] = a.isoformat()
            if re.fullmatch(r"(güz|bahar) (yarıyılı derslerinin son günü|dönemi derslerinin tamamlanması)", low):
                span.setdefault(key, {})["b"] = b.isoformat()

    # Ders ve sinav programlari
    rooms_seen, usage = {}, []
    line_re = re.compile(r"^(?:(\d{1,2}) (\w+) )?(" + "|".join(GUNLER) + r") (\d\d)\.(\d\d)-(\d\d)\.(\d\d)(?:, (\d)\. sınıf)?: (.+)$")
    for d in (d for d in docs if d["kategori"] in ("ders-programi", "sinav-programi")):
        exam = d["kategori"] == "sinav-programi"
        years = [int(x) for x in d["donem"][:9].split("-")]
        level = "Yüksek Lisans" if "Yüksek Lisans" in d["baslik"] else "Lisans"
        base = {"donem": d["donem"], "seviye": level}
        tail = {"guncel": int(d["donem"].startswith(CURRENT)), "belge": d["baslik"], "url": d["url"]}
        head = lower_tr(d["baslik"] + " " + d["metin"][:300])
        kind = ("2. Vize" if "ikinci vize" in head else "Vize" if "vize" in head else "Bütünleme" if "bütünleme" in head else "Final") if exam else None
        for line in d["metin"].split("\n"):
            m = line_re.match(line)
            if not m:
                if re.search(r"\d\d\.\d\d-\d\d\.\d\d", line) and not line.startswith("†"):
                    raise ValueError(f"okunamayan satir: {d['id']}: {line}")
                continue
            day, month, weekday, h1, m1, h2, m2, year, cell = m.groups()
            lab = cell.endswith("[uygulama/laboratuvar]")
            codes, name, teacher, rooms, online, marks = parse_cell(cell.removesuffix("[uygulama/laboratuvar]").strip())
            for code, fac in rooms:
                rooms_seen[code] = rooms_seen.get(code) or fac
            names = name.split("/") if len(codes) > 1 and "/" in name else [name] * max(1, len(codes))
            for n, (code, section) in enumerate(codes or [(None, "")]):
                title = one_line(names[n])
                own, notes = rooms, []
                if len({c for c, _ in codes}) == 1 and len(codes) > 1 and len(rooms) == len(codes):
                    own = [rooms[n]]
                    notes.append("Derslik, çizelgedeki şube sırasına göre eşleştirildi.")
                room_text = ", ".join(r for r, _ in own) or None
                common = {**base, "sinif": int(year) if year else None, "gun": weekday, "baslangic": f"{h1}:{m1}", "bitis": f"{h2}:{m2}",
                          "ders_kodu": code, "ders_adi": title, "derslik": room_text, "ders_id": course_id(code, title)}
                if exam:
                    mon = AYLAR.index(month) + 1
                    when = date(years[0] if mon >= 9 else years[1], mon, int(day))
                    if GUNLER[when.weekday()] != weekday:
                        raise ValueError(f"tarih ve gun uyusmuyor: {d['id']}: {line}")
                    if "*" in marks:
                        notes.append(SERVICE)
                    fix = FOOTNOTES.get((d["id"], code))
                    if fix:
                        common["baslangic"], common["bitis"] = fix[0], fix[1] or common["bitis"]
                        notes.append(fix[2])
                    rid = insert("sinavlar", **common, sinav_turu=kind, tarih=when.isoformat(), notlar=" ".join(notes) or None, **tail)
                    usage += [(r, None, rid) for r, _ in own]
                else:
                    if "*" in marks and code.startswith("FIZ"):
                        notes.append("Öğrenciler FIZ1001.46 veya FIZ1001.47 şubelerinden birine kaydolur.")
                    if "†" in marks:
                        notes.append("Derslik bilgisi Öğrenci Bilgi Sistemi'nden (OBS) kontrol edilmeli.")
                    s = span.get((d["donem"], level), {})
                    rid = insert("ders_programi", **common, donem_baslangic=s.get("a"), donem_bitis=s.get("b"), gun_no=GUNLER.index(weekday) + 1,
                                 sube=section or None, tur="uygulama/laboratuvar" if lab else "ders", ogretim_uyesi=teacher,
                                 cevrimici=int(online), notlar=" ".join(notes) or None, **tail)
                    usage += [(r, rid, None) for r, _ in own]

    with open(Path(__file__).with_name("sentetik_derslikler.csv"), encoding="utf-8") as f:
        capacity = {r["kod"]: int(r["kapasite"]) for r in csv.DictReader(f)}
    missing = set(rooms_seen) - set(capacity)
    assert not missing, f"sentetik_derslikler.csv icinde eksik derslik: {sorted(missing)}"
    for code, fac in sorted(rooms_seen.items()):
        insert("derslikler", kod=code, fakulte="Elektrik-Elektronik Fakültesi" if fac == "EEF" else None, kapasite=capacity[code], kapasite_sentetik=1)
    db.executemany("INSERT INTO derslik_kullanimi VALUES (?, ?, ?)", usage)
    db.commit()
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print({t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tables})
    db.close()


if __name__ == "__main__":
    main()
