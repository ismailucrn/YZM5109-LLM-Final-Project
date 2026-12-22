"""ytu_corpus.jsonl dosyasini temizler ve aramaya hazir parcalara (chunk) boler.

Kullanim (depo kokunden): python scripts/clean_corpus.py [klasor]   (varsayilan: data/processed)
Girdi:  <klasor>/ytu_corpus.jsonl, scripts/belge_kararlari.csv
Cikti:  <klasor>/ytu_clean.jsonl    temiz belgeler (guncel: true/false)
        <klasor>/ytu_chunks.jsonl   guncel belgelerin parcalari
        <klasor>/ytu_kararlar.csv   her belge icin karar ve neden
"""
import csv
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

TARGET, LIMIT = 250, 350  # parca basina hedef ve en fazla kelime (baslik satiri haric)
MADDE = re.compile(r"^((?:GEÇİCİ |EK )?)MADDE\s*(\d+)\s*(?:[-–—:]\s*|(?=\(1\)))", re.I)
BOLUM = re.compile(r"^(?:[A-ZÇĞİÖŞÜ]+(?: [A-ZÇĞİÖŞÜ]+)? BÖLÜM|BÖLÜM [IVX]+)$")
ITEM = re.compile(r"^(?:\(\d+\) ?(?![a-zçğıöşü])|[a-zçğıöşü]{1,3}\) |\d{1,2}[.)] ?(?=[A-ZÇĞİÖŞÜ(\"“])|[-•*●▪] ?|[IVX]+[.)] )")
NOTE = re.compile(
    r"\s*\(+\s*(?:Değişik|Ek|Mülga|Yeniden [Dd]üzenleme|Başlığı ile [Bb]irlikte [Dd]eğişik)[^():]{0,40}:[^()]*\)(?:\(\d+\))*"
    r"|\s*\(+[^()]*(?:[Ss]enato|RG-)[^()]*(?:değiş|eklen|kaldır)[^()]*\)+", re.S)


TITLES = {  # sitedeki sayfa adi belgeyi tam anlatmiyor
    "dosya-yl-program-bilgilendirme": "Yapay Zeka ve Veri Mühendisliği Tezli Yüksek Lisans Programı Tanıtım Kılavuzu",
    "dosya-adli_bilisim_program_tanitim_kilavuzu": "Adli Bilişim Tezsiz Yüksek Lisans Programı Tanıtım Kılavuzu",
    "dosya-eefstajuygulamailkeleri": "Elektrik-Elektronik Fakültesi Lisans Öğretimi Staj Uygulama İlkeleri",
    "dosya-cap-protokolu-ehm_0": "Çift Anadal Protokolü: Yapay Zeka ve Veri Müh. (ikinci lisans) ile Elektronik ve Haberleşme Müh. (birinci lisans)",
    "dosya-cap-protokolu-ist": "Çift Anadal Protokolü: Yapay Zeka ve Veri Müh. (ikinci lisans) ile İstatistik (birinci lisans)",
}


def words(s):
    return len(s.split())


# ---------- Temizlik ----------

def join_lines(text):
    """PDF'te satir sonunda bolunen cumleleri birlestirir; madde, liste, tablo ve basliklara dokunmaz."""
    lines = text.split("\n")
    long_ = sorted(len(x) for x in lines if len(x) > 40 and " | " not in x)
    width = long_[int(len(long_) * 0.75)] if long_ else 80
    out = []
    for n, line in enumerate(lines):
        prev = out[-1] if out else ""
        last_len = len(lines[n - 1])
        if not line or not prev or " | " in line or " | " in prev:
            out.append(line); continue
        tail = prev
        starts_lower = line[0].islower() and not ITEM.match(line)
        block = MADDE.match(line) or BOLUM.match(line) or (line.isupper() and tail.isupper() is False)
        if re.match(r"\d{1,2}\. ", line) and not re.search(r"[.:;!?]$", tail) and last_len > 0.75 * width:
            item = None  # "Kanununun / 14. ve Ek 23. maddeleri"
        else:
            item = ITEM.match(line)
        wrapped = last_len > 0.75 * width and not re.search(r"[.:;!?]$", tail)
        if not block and not item and (starts_lower or wrapped) and not (tail.isupper() and not line.isupper()):
            if tail.endswith("-") and not tail.endswith(" -"):
                keep = line[0].isupper() or line[0].isdigit() or re.search(r"(?i)(?:eğitim|lisans)-$", tail)
                out[-1] = prev + line if keep else prev[:-1] + line
            else:
                out[-1] = prev + " " + line
        else:
            out.append(line)
    return "\n".join(out)


def take_notes(text):
    """Degisiklik notlarini metinden ayirir; kaldirilmis hukumleri siler. (metin, notlar) dondurur."""
    notes, out = [], []
    for line in text.split("\n"):
        found = [m.group().strip() for m in NOTE.finditer(line)]
        if found:
            line = re.sub(r" {2,}", " ", NOTE.sub(" ", line)).strip()
            notes += [re.sub(r"\s+", " ", n) for n in found]
            if re.fullmatch(r"(?:MADDE \d+\s*[-–—]?)?\s*(?:\(\d+\)|\w{1,3}\)|\d+[.)])?\s*", line, re.I):
                continue  # hukmun tamami kaldirilmis
        out.append(line)
    return "\n".join(out), notes


EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


def clean_doc(d):
    text = unicodedata.normalize("NFC", d["metin"])
    text = EMOJI.sub("", text)
    if d["dosya"].endswith(".pdf"):
        text = join_lines(text)
    if d["id"] == "yo-075":  # EK-1..3 doldurulacak bos formlar
        text = re.split(r"(?m)^EK- ?1\b", text)[0]
    text = "\n".join(x for x in text.split("\n") if not re.search(r"[….]{6,}", x))
    text = re.sub(r"(?m)^.*@gmail\.com.*$\n?", "", text)  # kisisel adres
    text = re.sub(r"https?://\S*(?:zoom\.us|meet\.google|teams\.(?:microsoft|live))\S*", "", text)
    if d["kategori"] in ("program", "ders"):
        text = re.sub(r"(?m)^[^|\n]+ \| -$\n?", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"(?m)^ | $", "", text)).strip()


def has_content(d):
    return bool(re.search(r"(?m)^Dersin (?:Amacı|İçeriği):", d["metin"])) or len(re.findall(r"(?m)^- \d+\. hafta: (?!-$|Ara Sınav|Final)", d["metin"])) >= 5


def decide(d, manual):
    if d["id"] in manual:
        return manual[d["id"]]
    if d["kategori"] in ("ders-programi", "sinav-programi"):
        return "veritabani", "gün, saat ve derslik bilgisi ytu.db'de"
    if d["kategori"] == "ders" and not has_content(d):
        return "veritabani", "Bologna'da amaç, içerik ve haftalık konu yok; temel bilgiler ytu.db'de"
    return "tut", ""


# ---------- Parcalama ----------

def units(text):
    """Paragraf, fikra ve bentleri (metin, ust satirlar) olarak listeler; tablo basligi ilk satiriyla birlikte tutulur."""
    out, lead, bent, header = [], "", "", None
    for line in (x for x in text.split("\n") if x):
        if " | " in line:
            if header is None:
                header = line
                out.append((line, lead))
            elif out[-1][0] == header:
                out[-1] = (f"{header}\n{line}", lead)
            else:
                out.append((line, header if words(header) <= 40 else ""))
            continue
        header = None
        bullet, sub = re.match(r"[-•*●▪] ?", line), re.match(r"(?:[a-zçğıöşü]{1,3}|\d{1,2})\) ?", line)
        if bullet:
            out.append((line, " ".join(x for x in (lead, bent) if x)))
        elif sub:
            out.append((line, lead))
            bent = line if words(line) <= 30 else ""
        else:
            lead, bent = line if re.search(r"[:;]$", line) and words(line) <= 60 else "", ""
            out.append((line, ""))
    return out


def split_long(line):
    """Tek basina siniri asan paragrafi cumle sonlarindan boler."""
    parts, cur = [], ""
    for s in re.split(r"(?<=[a-zçğıöşü)”\"][.;:?!]) (?=[A-ZÇĞİÖŞÜ(“\"])", line):
        if cur and words(cur) + words(s) > TARGET:
            parts.append(cur); cur = s
        else:
            cur = f"{cur} {s}".strip()
    return parts + [cur]


def pack(text):
    """Metni LIMIT kelimeyi asmayan parcalara boler; bolunen listelerde ust cumleyi tekrarlar."""
    if words(text) <= LIMIT:
        return [text.strip()]
    parts, cur, count = [], [], 0
    for line, lead in units(text):
        for piece in split_long(line) if words(line) > LIMIT else [line]:
            w = words(piece)
            head = len(piece) < 90 and not re.search(r"[.;,|]", piece) and count > TARGET * 0.6  # baslik parcanin sonunda kalmasin
            if cur and (count + w > TARGET or head):
                parts.append("\n".join(cur))
                cur, count = ([f"[devam] {lead}"], words(lead) + 1) if lead else ([], 0)
            cur.append(piece); count += w
    if count < 40 and parts and words(parts[-1]) + count <= LIMIT:
        parts[-1] += "\n" + "\n".join(x for x in cur if not x.startswith("[devam]"))
    else:
        parts.append("\n".join(cur))
    return parts


def legal_sections(text):
    """Mevzuat: (kimlik, baslik, metin). Madde basligi maddeden onceki satirdadir."""
    lines = [x for x in text.split("\n") if x]
    secs, bolum, i = [], "", 0
    cur = {"id": "giris", "ad": "Giriş", "bolum": "", "satir": []}
    seen = Counter()
    while i < len(lines):
        x = lines[i]
        if BOLUM.match(x):
            name = lines[i + 1] if i + 1 < len(lines) and not MADDE.match(lines[i + 1]) else ""
            i += 2 if name else 1
            # Iki satira bolunmus bolum adi
            while name and i + 1 < len(lines) and not MADDE.match(lines[i]) and not MADDE.match(lines[i + 1]) and (
                    re.search(r"(?:,| VE| ve)$", name) or name.isupper() and lines[i].isupper()):
                name += " " + lines[i]
                i += 1
            bolum = f"{x} {name}".strip()
            continue
        m = MADDE.match(x)
        if m:
            secs.append(cur)
            title, prev = "", cur["satir"][-1] if cur["satir"] else ""
            if prev and words(prev) <= 14 and not re.search(r"[.:;,!?]$|^\(", prev) and " | " not in prev and not ITEM.match(prev):
                title = cur["satir"].pop()
            elif i and BOLUM.match(lines[i - 2] if i > 1 else ""):
                title = lines[i - 1]
            rest = x[m.end():]
            if not title and rest and words(rest) <= 6 and not rest.endswith(".") and not rest.startswith("("):
                title, rest = rest, ""  # "Madde 4: Yöntem"
            kind = {"": "m", "g": "gm", "e": "em"}[m[1][:1].lower()]
            key = kind + m[2]
            seen[key] += 1
            label = (m[1].title() + "Madde " + m[2]).replace("Geçi̇ci̇", "Geçici")
            cur = {"id": key + ("" if seen[key] == 1 else chr(96 + seen[key])), "ad": label + (f": {title}" if title else ""),
                   "bolum": bolum, "satir": [rest] if rest else []}
        elif re.match(r"^(?:_{4,}|Yönergede Değişiklik Yapılan|Yönetmeliğin Yayımlandığı|EK[- ]?\d+\b)", x) and secs:
            if cur["id"] != "ek":
                secs.append(cur)
                cur = {"id": "ek", "ad": "Ekler ve değişiklik tarihçesi", "bolum": "", "satir": []}
            if not x.startswith("__"):
                cur["satir"].append(x)
        else:
            cur["satir"].append(x)
        i += 1
    secs.append(cur)
    out = []
    for s in secs:
        part = re.sub(r"^(?:.*? BÖLÜM|BÖLÜM [IVX]+)\s*", "", s["bolum"])  # "ÜÇÜNCÜ BÖLÜM Çift Anadal" -> "Çift Anadal"
        name = f"{part} > {s['ad']}" if part and s["id"] not in ("giris", "ek") else s["ad"]
        if s["satir"]:
            out.append((s["id"], name, "\n".join(s["satir"])))
    return out


def numbered_sections(text):
    """DD-015 ve DD-042: '1.' ile baslayan ilkeler."""
    parts = re.split(r"(?m)^(?=\d{1,2}\. )", text)
    out = [("giris", "Giriş", parts[0].strip())] if parts[0].strip() else []
    return out + [("m" + re.match(r"\d+", p)[0], "Madde " + re.match(r"\d+", p)[0], p.strip()) for p in parts[1:]]


def is_heading(line, nxt):
    return (bool(line) and 1 <= words(line) <= 16 and not re.search(r"[.,;:|]$", line) and " | " not in line and "@" not in line
            and "http" not in line and not re.match(r"[-•*●▪(]", line) and line[0] in "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ0123456789"
            and bool(nxt) and (line.endswith("?") or bool(re.match(r"\d{1,2}\. (?:[A-ZÇĞİÖŞÜ]|yarıyıl$)", line)) or line.isupper()))


def heading_sections(d, text):
    """Web sayfasi, kilavuz ve takvim: basliklardan boler, kisa bolumleri birlestirir."""
    title = d["baslik"]
    blocks, cur = [], []
    if d["kategori"] == "takvim":
        blocks = [b.split("\n") for b in text.split("\n\n")][1:]
    else:
        lines = text.split("\n")
        for i, x in enumerate(lines):
            nxt = next((y for y in lines[i + 1:] if y), "")
            if is_heading(x, nxt) and cur:
                blocks.append(cur); cur = []
            cur.append(x)
        blocks.append(cur)
    out, buf = [], []
    for b in blocks:
        b = "\n".join(b).strip()
        if not b:
            continue
        single = re.search(r"\?$|^\d\. yarıyıl$", b.split("\n")[0]) or d["kategori"] == "takvim"  # her soru tek parca
        if buf and (single or words("\n".join(buf)) + words(b) > TARGET):
            out.append("\n".join(buf)); buf = []
        buf.append(b)
        if single and words(b) > 25:
            out.append("\n".join(buf)); buf = []
    if buf:
        out.append("\n".join(buf))
    secs = []
    for n, b in enumerate(out, 1):
        first = b.split("\n")[0]
        name = first.rstrip(":") if first != title and words(first) <= 20 and "\n" in b and not re.search(r"[.;,|]$", first) else ""
        secs.append((f"b{n}", name, b))
    return secs


def fmt_course(cells):
    """[kod, ad, dil, D, U, L, Kr, AKTS] hucrelerini aciklamali metne cevirir."""
    star = cells[0] == "*"
    cells = cells[1:] if star else cells
    if len(cells) == 7 and cells[2].isdigit():
        cells = cells[:2] + ["belirtilmemiş"] + cells[2:]  # staj satirlarinda dil bos
    if len(cells) != 8:
        return " | ".join(cells)
    c = [re.sub(r"(?<=\d) (?=\d)", " ve ", x) for x in cells]
    return (f"{cells[0]} {cells[1]} (dil {cells[2]}, ders {c[3]}, uygulama {c[4]}, laboratuvar {c[5]}, kredi {c[6]}, AKTS {c[7]}"
            + (", ortak ders bu programdan alınır" if star else "") + ")")


def cap_text(text):
    out = []
    for line in text.split("\n"):
        if re.match(r"(?:İkinci|Birinci) lisans: (?:Öncelik|D) \||\(Form No:|YTÜ$", line):
            continue  # sutun basliklari ve sayfa altligi
        if line.startswith("(1) Bu sütuna"):
            out += ["PROTOKOL NOTLARI"]
        if "⇔" in line:
            a, b = (re.sub(r"^\s*(?:İkinci|Birinci) lisans: ", "", x).strip().split(" | ") for x in line.split("⇔"))
            line = f"- İkinci lisans (Yapay Zeka ve Veri Müh.) dersi: {fmt_course(a)}. Birinci lisanstaki karşılığı: {fmt_course(b)}"
        elif re.match(r"(?:\* \| )?[A-ZÇĞİÖŞÜ]{3}[-\d]\S* \| ", line):
            line = "- Yalnızca ikinci lisans dersi: " + fmt_course(line.split(" | "))
        out.append(line)
    return "\n".join(out)


def program_sections(text):
    """Mufredat tablolari: yariyil basina bir bolum, her satirda sutun adlari."""
    head, _, plan = text.partition("\nMüfredat\n")
    secs = [("genel", "Genel bilgiler", head.split("\nProgram Çıktıları")[0].strip())]
    po = head.partition("Program Çıktıları\n")[2].strip()
    if po:
        secs.append(("ciktilar", "Program çıktıları", po))
    name, rows, n = "", [], 0
    def flush():
        nonlocal n
        if rows:
            n += 1
            secs.append((f"mufredat{n}", "Müfredat, " + name, "\n".join(rows)))
            rows.clear()
    for line in plan.split("\n"):
        c = line.split(" | ")
        if len(c) == 8 and c[0] != "Kodu":
            pre = f", önkoşul {c[1]}" if c[1] not in ("-", "") else ""
            rows.append(f"- {c[0]} {c[2]} (ders {c[3]}, uygulama {c[4]}, laboratuvar {c[5]}, yerel kredi {c[6]}, AKTS {c[7]}{pre})")
        elif re.match(r"\d+ Toplam:", line):
            rows.append("Yarıyıl toplam AKTS: " + line.split()[0])
        elif "Program Toplam AKTS" in line:
            flush(); name = "program toplamı"; rows.append("Program toplam AKTS: " + line.split()[0]); flush()
        elif line and c[0] != "Kodu":
            flush(); name = line
    flush()
    return secs


def course_sections(text):
    keys = [("bilgi", "Genel bilgiler, amaç ve içerik", r"\A"), ("kaynak", "Kaynaklar", r"Ders Kitabı / Malzemesi"),
            ("cikti", "Öğrenim çıktıları", r"Ders öğrenim çıktıları:"), ("hafta", "Haftalık konular", r"Haftalık konular:"),
            ("not", "Değerlendirme sistemi", r"Değerlendirme sistemi")]
    pos = sorted((m.start(), k, n) for k, n, r in keys if (m := re.search(r if r == r"\A" else "(?m)^" + r, text)))
    return [(k, n, text[a:b[0] if b else None].strip()) for (a, k, n), b in zip(pos, pos[1:] + [None])]


def chunk_doc(d):
    cat, text = d["kategori"], d["metin"]
    if cat == "ders":
        secs = course_sections(text)
    elif cat == "program":
        secs = program_sections(text)
    elif len(re.findall(r"(?m)^(?:MADDE|Madde) ?\d+ ?[-–—:]", text)) >= 3:
        secs = legal_sections(text)
    elif cat == "esas":
        secs = numbered_sections(text)
    else:
        secs = heading_sections(d, text)
    code = d["baslik"].split()[0] if cat == "ders" else None
    out = []
    for sid, name, body in secs:
        if name and body.split("\n")[0].rstrip(":") == name:
            body = body.partition("\n")[2].strip()  # baslik zaten ilk satirda
        if words(body) < 3 or body == d["baslik"]:
            continue
        legal = cat in ("yonetmelik", "yonerge", "esas", "bolum-belgesi")
        parts = pack(body)
        for n, part in enumerate(parts, 1):
            part, notes = take_notes(part) if legal else (part, [])
            if words(part) < 3:
                continue
            head = d["baslik"] + (f" ({d['donem']})" if d["donem"] and d["donem"][:9] not in d["baslik"] else "") + (f" > {name}" if name else "")
            cid = f"{d['id']}#{sid}" + (f"-{n}" if len(parts) > 1 else "")
            if part.startswith(d["baslik"] + "\n"):
                part = part[len(d["baslik"]):].strip()
            out.append({"chunk_id": cid, "doc_id": d["id"], "belge": d["baslik"], "bolum": name, "kategori": cat, "donem": d["donem"],
                        "tarih": d["tarih"], "ders_kodu": code, "url": d["url"], "degisiklik": notes, "metin": f"{head}\n{part}"})
    return out


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "data/processed")
    docs = [json.loads(x) for x in open(folder / "ytu_corpus.jsonl", encoding="utf-8")]
    with open(Path(__file__).with_name("belge_kararlari.csv"), encoding="utf-8") as f:
        manual = {r["id"]: (r["karar"], r["neden"]) for r in csv.DictReader(f)}
    unknown = set(manual) - {d["id"] for d in docs}
    assert not unknown, f"belge_kararlari.csv icinde bilinmeyen kimlik: {unknown}"
    clean, chunks, log = [], [], []
    for d in docs:
        karar, neden = decide(d, manual)
        log.append((d["id"], d["baslik"], d["kategori"], d["donem"] or "", karar, neden))
        if karar in ("cikar", "veritabani"):
            continue
        d = {**d, "metin": clean_doc(d), "guncel": karar == "tut"}
        if "cap-protokolu" in d["id"]:
            d["metin"] = cap_text(d["metin"])
        if d["id"] in TITLES:
            d["baslik"] = TITLES[d["id"]]
        elif d["kategori"] == "bolum-belgesi":
            d["baslik"] = re.sub(r" \([\w-]+\)$", "", d["baslik"])
        clean.append(d)
        if d["guncel"]:
            # Yalniz buyuk harfli belge adindan olusan girisler bilgi tasimaz
            chunks += [c for c in chunk_doc(d) if not (c["chunk_id"].endswith("#giris") and c["metin"].partition("\n")[2].isupper())]
    dup = [i for i, c in Counter(c["chunk_id"] for c in chunks).items() if c > 1]
    assert not dup, dup
    for name, rows in (("ytu_clean.jsonl", clean), ("ytu_chunks.jsonl", chunks)):
        with open(folder / name, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    with open(folder / "ytu_kararlar.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["id", "baslik", "kategori", "donem", "karar", "neden"]); w.writerows(log)
    print(len(docs), "belge:", dict(Counter(x[4] for x in log)), "|", len(chunks), "parça")


if __name__ == "__main__":
    main()
