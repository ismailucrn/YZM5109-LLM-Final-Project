"""Ham YTU verisini (data/raw/ytu) tek bir temiz metin dosyasina cevirir.

Kullanim (depo kokunden): python scripts/build_corpus.py [ham_klasor] [cikti.jsonl]
Gereksinim: pdfplumber, beautifulsoup4, pandoc; .doc dosyalari icin LibreOffice (soffice).
Ham dosyalar degistirilmez. Atlanan her dosya gerekcesiyle <cikti>_atlananlar.csv'ye yazilir.
"""
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urljoin

import pdfplumber
from bs4 import BeautifulSoup, Comment

GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AYLAR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
SAAT = re.compile(r"^(\d{2})[.:](\d{2})\s*[-–]\s*(\d{2})[-.:](\d{2})$")
DERS_KODU = re.compile(r"^[A-ZÇĞİÖŞÜ]{3}\s?\d{4}")
WS = re.compile(r"\s+")


def clean(text):
    text = text.replace("\xa0", " ").replace("\xad", "").replace("\r", "")
    text = re.sub("[\u200b-\u200f\u202a-\u202e\ufeff\ue000-\uf8ff]", "", text)  # gorunmez karakterler ve simge fontlari
    lines = [re.sub(r"[ \t]+", " ", x).strip() for x in text.split("\n")]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return re.sub(r"\n\n(?=- )", "\n", text)


def one_line(text):
    return WS.sub(" ", text or "").strip()


def lower_tr(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


# ---------- Ders ve sinav programlari ----------

def day_label(chars):
    """Gun sutunundaki (cogu dikey yazilmis) harflerden 'Pazartesi' veya '28 Aralık Pazartesi' uretir."""
    def key(s):
        return lower_tr(re.sub(r"\s", "", s))
    orders = [sorted(chars, key=lambda c: (round(c["x0"] / 6), -c["top"])),
              sorted(chars, key=lambda c: (round(c["x0"] / 6), c["top"])),
              sorted(chars, key=lambda c: (round(c["top"] / 4), c["x0"]))]
    for order in orders:
        s = key("".join(c["text"] for c in order))
        for g in sorted(GUNLER, key=len, reverse=True):
            if key(g) in s:
                m = re.search(r"(\d{1,2})([a-zçğıöşü]+?)" + key(g), s)
                if m:
                    return f"{m.group(1)} {m.group(2).capitalize()} {g}"
                return g
    # Harf sirasi bozuksa harf kumesinden bul
    letters = Counter(key("".join(c["text"] for c in chars if c["text"].isalpha())))
    exact = [g for g in GUNLER if Counter(key(g)) == letters]
    return exact[0] if exact else None


def timetable(page):
    """Izgara biciminde programi 'gun, saat, sinif: ders / ogretim uyesi / derslik' satirlarina cevirir."""
    words = page.extract_words(x_tolerance_ratio=0.15, y_tolerance=1)
    heads = [w for w in words if lower_tr(w["text"]) == "saat"]
    if not heads or sum(bool(SAAT.match(w["text"])) for w in words) < 10:
        return None
    hy = heads[0]["top"]
    heads = sorted((h for h in heads if abs(h["top"] - hy) < 6), key=lambda w: w["x0"])

    # Her SAAT sutunu icin zaman dilimleri (bazi programlarda her sinifin saatleri ayri)
    tracks = []
    for h in heads:
        tr = []
        for w in words:
            m = SAAT.match(w["text"])
            if m and w["x0"] < h["x1"] and w["x1"] > h["x0"] and w["top"] > hy:
                tr.append({"mid": (w["top"] + w["bottom"]) / 2, "x0": w["x0"], "x1": w["x1"],
                           "start": f"{m[1]}.{m[2]}", "end": f"{m[3]}.{m[4]}"})
        tracks.append(sorted(tr, key=lambda t: t["mid"]))
    main_tr = tracks[0]
    time_x0, time_x1 = min(t["x0"] for t in main_tr), max(t["x1"] for t in main_tr)
    gaps = sorted(b["mid"] - a["mid"] for a, b in zip(main_tr, main_tr[1:]))
    pitch = gaps[len(gaps) // 2]
    n = len(main_tr)
    for tr in tracks[1:]:
        if len(tr) != n:
            raise ValueError("SAAT sutunlari farkli uzunlukta")

    cols = []
    for w in sorted((w for w in words if abs(w["top"] - hy) < 6 and w["x0"] > time_x1), key=lambda w: w["x0"]):
        if w in heads:
            continue
        if cols and w["x0"] - cols[-1]["x1"] < 12:  # "1. YIL" iki kelime olabilir
            cols[-1]["text"] += " " + w["text"]; cols[-1]["x1"] = w["x1"]
        else:
            cols.append({"text": w["text"], "x0": w["x0"], "x1": w["x1"]})
    if not cols:  # tek sutunlu yuksek lisans programi: baslik farkli yukseklikte olabilir
        cols = [{"text": "DERSLER", "x0": time_x1, "x1": page.width}]
    for c in cols:
        c["mid"] = (c["x0"] + c["x1"]) / 2
        m = re.match(r"(\d)\.?\s*Y[Iİ]L", c["text"])
        c["text"] = f", {m[1]}. sınıf" if m else ""
        c["track"] = [t for h, t in zip(heads, tracks) if h["x0"] < c["mid"]][-1]

    # Saat geriye dondugunde yeni gun baslar
    days = []
    for i, t in enumerate(main_tr):
        if i == 0 or t["start"] <= main_tr[i - 1]["start"]:
            days.append([])
        days[-1].append(i)
    edges = [hy + 6] + [(main_tr[d[0] - 1]["mid"] + main_tr[d[0]]["mid"]) / 2 for d in days[1:]] + [main_tr[-1]["mid"] + pitch * 0.6]
    labels = [day_label([c for c in page.chars if c["x1"] < time_x0 + 1 and a <= (c["top"] + c["bottom"]) / 2 <= b and c["text"].strip()])
              for a, b in zip(edges, edges[1:])]

    img = page.to_image(resolution=72).original.convert("RGB")

    def fill(c, i):
        """Hucrenin baskin rengi; beyazsa None."""
        x, y = int(cols[c]["mid"]), cols[c]["track"][i]["mid"]
        box = (max(0, x - 25), max(0, int(y - pitch * 0.3)), min(img.width, x + 25), min(img.height, int(y + pitch * 0.3) + 1))
        px = max(img.crop(box).getcolors(100000))[1]
        return None if min(px) > 240 else px

    cells, holidays = {}, {}
    for w in words:
        mid = (w["top"] + w["bottom"]) / 2
        if w["x0"] <= time_x1 or mid <= hy + 6 or mid > edges[-1] or (len(heads) > 1 and SAAT.match(w["text"])):
            continue
        c = min(range(len(cols)), key=lambda k: abs(cols[k]["mid"] - (w["x0"] + w["x1"]) / 2))
        i = min(range(n), key=lambda k: abs(main_tr[k]["mid"] - mid))
        if lower_tr(w["text"]) == "tatil":
            holidays[next(k for k, d in enumerate(days) if i in d)] = w["text"]
        elif abs(main_tr[i]["mid"] - mid) < pitch * 0.6:
            cells.setdefault((c, i), []).append(w)
    out = []
    for di, d in enumerate(days):
        if di in holidays:
            out.append((di, "00", f"{labels[di]}: TATİL (tüm gün)"))
        for c, col in enumerate(cols):
            blocks = []
            for i in d:
                ws = sorted(cells.get((c, i), []), key=lambda w: (round(w["top"] / 3), w["x0"]))
                text = " ".join(w["text"] for w in ws)
                last = blocks[-1] if blocks else None
                touching = last is not None and last["end"] == i - 1
                if not text:
                    if touching and fill(c, i) and fill(c, i) == fill(c, i - 1):  # renkli blok bos satirla suruyor
                        last["end"] = i
                    continue
                new_course = DERS_KODU.match(text) and last and any(DERS_KODU.match(t) for t in last["texts"])
                if touching and text == last["texts"][-1]:
                    last["end"] = i
                elif touching and not new_course:
                    last["end"] = i; last["texts"].append(text)
                else:
                    blocks.append({"start": i, "end": i, "texts": [text]})
            for b in blocks:
                a, z = col["track"][b["start"]], col["track"][b["end"]]
                out.append((di, a["start"], f"{labels[di] or '?'} {a['start']}-{z['end']}{col['text']}: " + " / ".join(b["texts"])))
    out.sort(key=lambda x: (x[0], x[1]))
    lines = [x[2] for x in out]
    empty = [l or "?" for k, l in enumerate(labels) if not any(x[0] == k for x in out)]
    if empty:
        lines.append("Programda ders veya sınav görünmeyen günler: " + ", ".join(empty))
    title = page.crop((0, 0, page.width, hy - 1)).extract_text(x_tolerance_ratio=0.15) or ""
    foot = page.crop((0, min(edges[-1], page.height - 1), page.width, page.height)).extract_text(x_tolerance_ratio=0.15) or ""
    if None in labels:
        print("  UYARI: gun adi okunamadi", labels, file=sys.stderr)
    return clean("\n".join([re.sub(r"(?m)^DERSLER$", "", clean(title)), ""] + lines + ["", clean(foot)]))


# ---------- PDF ----------

def table_text(rows):
    lines = []
    for r in rows:
        cells = [one_line(c) for c in r]
        cells = [c for c in cells if c]
        if not cells:
            continue
        if len(r) == 1:
            lines.append(clean(r[0]))
        else:
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def calendar_rows(rows):
    """Akademik takvim: her satir tek basina anlasilir olsun."""
    out = []
    for r in rows[1:]:
        d = [one_line(c) for c in r]
        if len(d) == 6 and d[4]:
            out.append(f"{d[4]}: {d[1]}. {d[5]} (Dönem: {d[0]})")
        elif any(d):
            out.append(" | ".join(x for x in d if x))
    return "\n".join(out)


def cap_rows(rows):
    """Cift anadal protokolu: sol 11 sutun ikinci lisans, sag 11 sutun birinci lisans."""
    out = []
    for r in rows:
        left, right = ([one_line(c) for c in part if one_line(c)] for part in (r[:11], r[11:]))
        def fix(cells):  # dikey yazilmis sutun basliklari
            return ["Öncelik" if c.startswith("k ile") else "Dersin dili" if "iliD" in c else c for c in cells]
        left, right = fix(left), fix(right)
        if left and right and left[0].startswith("İkinci Lisans"):
            out.append(f"{' '.join(left)}\n{' '.join(right)}")
        elif left and right:
            out.append("İkinci lisans: " + " | ".join(left) + "  ⇔  Birinci lisans: " + " | ".join(right))
        elif left or right:
            out.append(" | ".join(left or right))
    return "\n".join(out)


def pdf_text(path):
    parts = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            t = timetable(page)
            if t:
                parts.append(t); continue
            tables = page.find_tables()
            if "staj-takvimi" in path.name:  # takvim izgarasi yerine alttaki tarih listesi
                full = page.extract_text()
                lines = [re.sub(r"^(?:[A-ZİI] )?(?=\d)", "", x) for x in full.split("\n")]
                parts.append("\n".join([x for x in lines if re.match(r"\d{1,2}(?:[-–. ]).*[A-Za-zçğıöşüÇĞİÖŞÜ]{4,}", x) and not re.search(r"(?:\d+ ){4}", x)
                                        or "STAJ TAKV" in x and not re.search(r"(?:\d+ ){4}", x)]))
                continue
            pos = 0
            for tb in sorted(tables, key=lambda t: t.bbox[1]):
                x0, top, x1, bot = tb.bbox
                if top > pos + 1:
                    parts.append(page.crop((0, pos, page.width, min(top, page.height))).extract_text() or "")
                rows = tb.extract()
                width = max(len(r) for r in rows)
                if "takvim-lisans" in path.name:
                    parts.append(calendar_rows(rows))
                elif "cap-protokolu" in path.name and width == 22:
                    parts.append(cap_rows(rows))
                else:
                    parts.append(table_text(rows))
                pos = max(pos, bot)
            if pos < page.height - 1:
                parts.append(page.crop((0, max(pos, 0), page.width, page.height)).extract_text() or "")
    text = clean("\n".join(parts))
    text = re.sub(r"(?m)^.*\.{6,}\s*\d+$\n?", "", text)            # icindekiler
    text = re.sub(r"(?m)^(?:Sayfa:? ?)?\d+ ?/ ?\d+$\n?", "", text)  # sayfa no
    text = re.sub(r"(?m)^Doküman No:.*Sayfa:? ?\d+ ?/ ?\d+$\n?|^Sayfa \d+ / \d+.*$\n?", "", text)
    text = re.sub(r"(?m)^İÇİNDEKİLER\n(?:(?!YILDIZ TEKNİK).*\n){0,6}?(?=YILDIZ TEKNİK)|^İçindekiler\n", "", text)
    return clean(text)


# ---------- Word ----------

def docx_text(path):
    html = subprocess.run(["pandoc", "-t", "html", "--wrap=none", str(path)],
                          capture_output=True, text=True, check=True).stdout
    return block_text(BeautifulSoup(html, "html.parser"))


def is_html(path):
    """mevzuat.gov.tr .doc uzantisiyla UTF-16 HTML veriyor."""
    return path.read_bytes()[:2] in (b"\xff\xfe", b"\xfe\xff")


def html_doc_text(path):
    soup = BeautifulSoup(path.read_bytes().decode("utf-16"), "html.parser")
    return block_text(soup.body or soup)


def docx_revision(path):
    dates = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if re.match(r"word/(footer|header)\d*\.xml", n):
                t = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", z.read(n).decode("utf-8")))
                dates += re.findall(r"Revizyon Tarihi:?\s*(\d{2})\.(\d{2})\.(\d{4})", t)
    return max((f"{y}-{m}-{d}" for d, m, y in dates), default=None)


# ---------- HTML ----------

def block_text(el, empty=""):
    for c in el.find_all(string=lambda x: isinstance(x, Comment)):
        c.extract()
    for node in el.find_all(string=True):  # kaynak koddaki satir sonlari anlam tasimaz
        node.replace_with(re.sub(r"\s+", " ", node))
    for bad in el.select("script,style,img,i,nav,.share-buttons,.print-none,.content-footer"):
        bad.decompose()
    for br in el.find_all("br"):
        br.replace_with("\n")
    for tr in el.find_all("tr"):
        cells = [one_line(c.get_text(" ")) for c in tr.find_all(["td", "th"])]
        tr.replace_with("\n" + (" | ".join(c or empty for c in cells if c or empty) if any(cells) else "") + "\n")
    for li in el.find_all("li"):
        ol = li.parent if li.parent and li.parent.name == "ol" else None
        kind = ol.get("type") if ol else None
        no = int(ol.get("start", 1)) + sum(1 for x in li.find_previous_siblings("li")) if ol else 0
        if kind in ("a", "A") and no <= 26:  # fikra harfleri metindeki atiflar icin gerekli
            label = f"{chr(ord(kind) + no - 1)}) "
        elif kind in ("i", "I"):
            label = ("i ii iii iv v vi vii viii ix x xi xii".split() + [str(no)] * 50)[no - 1] + ") "
        else:
            label = f"{no}. " if ol else "- "
        first = li.find("p")
        (first if first and not li.get_text("").lstrip().startswith("\n") else li).insert(0, label)
        li.insert_before("\n")
    for b in el.find_all(["p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "table", "button"]):
        b.append("\n")
    text = clean(re.sub(r"\n\s*\n+", "\n\n", el.get_text("")))
    return re.sub(r"(?m)^(.* \| .*)\n\n(?=.* \| )", r"\1\n", text)  # tablo satirlari arasindaki bosluk


def web_page(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    title = one_line((soup.title.get_text() if soup.title else "").split("| YTÜ")[0])
    main = soup.find("main") or soup
    tm = main.find("time")
    date = tm["datetime"][:10] if tm and tm.has_attr("datetime") else None
    links = [a["href"] for a in main.find_all("a", href=True) if not re.search(r"twitter|facebook|linkedin", a["href"])]
    col = main.select_one(".col-lg-9") or main
    text = re.sub(r"(?m)^(Geri|Paylaş|Önceki|Sonraki)$\n?", "", block_text(col))
    if "Link kopyalandı!" in text:  # haber sayfasi: paylasim dugmeleri ve diger haber basliklari
        text = re.split(r"(?m)^Önceki Haber", text)[0]
        m = re.search(r"(\d{1,2}) (\w+) (20\d{2}) \w+ \d{2}:\d{2}", text)
        if m and m[2] in AYLAR:
            date = f"{m[3]}-{AYLAR.index(m[2]) + 1:02d}-{int(m[1]):02d}"
        text = re.sub(r"(?m)^HABERLER .*$\n?|^.*Link kopyalandı!.*$\n?|^LinkedIn'de paylaş.*$\n?", "", text)
    return title, date, links, clean(text)


def course(path, url):
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser").find(id="content")
    head = soup.find(id="courseshortinfo_heading"), soup.find(id="courseshortinfo")
    keys, vals = ([one_line(c.get_text(" ")) for c in tr.find_all(["th", "td"])] for tr in head)
    info = dict(zip(keys, vals))
    name, code = info["Ders Adı"], info["Kodu"]
    lines = [f"{code} {name}"] + [f"{k}: {v}" for k, v in info.items() if k not in ("Ders Adı", "Kodu")]
    seen = set()
    for t in soup.find_all("table"):
        if t.find_parent("table") or t.get("id") == "course":
            continue
        for tr in t.find_all("tr"):
            if tr.find_parent("table") is not t:
                continue
            th, td = tr.find("th", recursive=False), tr.find("td", recursive=False)
            cells = [one_line(c.get_text(" ")) for c in tr.find_all(["th", "td"], recursive=False)]
            if th and td and len(cells) == 2 and "detail-view" in (t.get("class") or []):
                items = [one_line(li.get_text(" ")) for li in td.find_all("li")]
                val = "".join(f"\n- {i}" for i in items) if items else " " + cells[1]
                bos = cells[1] in ("", "Not set") or (cells[1] == "Yok" and cells[0] in ("Opsiyonel Program Bileşenleri", "Diğer Notlar"))
                if not bos:
                    lines.append(f"{one_line(cells[0])}:{val}")
    text_all = "\n".join(lines)
    extra = []
    for t in soup.find_all("table"):
        if "detail-view" in (t.get("class") or []) or t.get("id") == "course" or t.find("table"):
            continue
        rows = [[one_line(c.get_text(" ")) for c in tr.find_all(["th", "td"])] for tr in t.find_all("tr")]
        flat = " ".join(rows[0]) if rows else ""
        if "DÖÇ" in " ".join(sum(rows, [])) and "Hafta" not in flat:
            continue
        if "Konular" in flat:
            topics = [r for r in rows[1:] if len(r) > 1 and r[1]]
            if all(re.match(r"(Ara Sınav|Final|Yarıyıl Sonu)", r[1]) for r in topics):
                continue  # izlence doldurulmamis, yalnizca sinav haftalari var
            extra.append("Haftalık konular:")
            extra += [f"- {r[0]}. hafta: {r[1]}" + (f" (ön hazırlık: {r[2]})" if len(r) > 2 and r[2] else "")
                      for r in topics]
        elif "Katkı Payı" in flat:
            marks = ["- " + r[0] + (f": {r[1]} adet, %{r[2]}" if len(r) > 2 and r[1] else f": %{r[-1]}")
                     for r in rows[1:] if len(r) > 1 and r[-1] not in ("", "0") and r[0]]
            if any("TOPLAM" not in m for m in marks):
                extra += ["Değerlendirme sistemi (etkinlik, sayı, katkı payı %):"] + marks
        elif "Toplam İşyükü" in flat:
            continue
        else:
            extra += ["- " + " | ".join(c for c in r if c) for r in rows if any(r) and " ".join(r) not in seen]
    lists = []
    for h in soup.find_all(["h2", "h3", "h4", "p", "strong", "div"]):
        if one_line(h.get_text(" ")) == "Ders Öğrenim Çıktıları":
            nxt = h.find_next(["ul", "ol", "table"])
            if nxt:
                lists = [one_line(x.get_text(" ")) for x in nxt.find_all(["li", "td"]) if one_line(x.get_text(" "))]
            break
    if lists and lists[0] not in text_all:
        extra = ["Ders öğrenim çıktıları:"] + [f"- {x}" for x in lists] + extra
    return f"{code} {name}", clean("\n".join(lines + extra)), info


def program(path):
    c = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser").find(id="content")
    title = one_line((c.find(["h1", "h2"]) or c).get_text(" "))[:200]
    for a in c.find_all("a", href=re.compile("export_to_pdf")):
        a.decompose()
    for t in c.select("table.course-po"):
        t.decompose()
    return title, block_text(c, empty="-").split("Ders & Program Çıktıları Matrisi")[0].strip()


def period(s):
    """Metin/baslik/dosya adindan ogretim yili ve yariyil."""
    s = s.replace("–", "-").replace("_", "-")
    m = re.search(r"(20\d{2}) ?- ?(20\d{2})", s)
    y = f"{m[1]}-{m[2]}" if m and int(m[2]) == int(m[1]) + 1 else None
    if not y:
        m = re.search(r"(?<!\d)(2\d)-(2\d)(?!\d)", s)
        y = f"20{m[1]}-20{m[2]}" if m and int(m[2]) == int(m[1]) + 1 else None
    if not y:
        return None
    low = lower_tr(s)
    term = "Yaz" if "yaz okulu" in low or "yaz-okulu" in low else "Güz" if re.search(r"g[uü]z", low) else "Bahar" if "bahar" in low else None
    return f"{y} {term}" if term else y


def date_period(d):
    y, m = int(d[:4]), int(d[5:7])
    return f"{y}-{y+1}" if m >= 9 else f"{y-1}-{y}"


def main():
    raw = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw/ytu")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "data/processed/ytu_corpus.jsonl")
    docs, skipped = [], []

    def add(id, baslik, kategori, metin, dosya, url, donem=None, tarih=None, donem_kaynagi="belge"):
        docs.append({"id": id, "baslik": baslik, "kategori": kategori, "donem": donem,
                     "donem_kaynagi": donem_kaynagi if donem else None, "tarih": tarih,
                     "url": url, "dosya": str(dosya), "metin": metin})

    # 1) mevzuat
    here = Path(__file__).resolve().parent
    src = {r["doc_id"]: r for r in csv.DictReader(open(here / "ytu_sources.csv", encoding="utf-8"))}
    tmp = Path(tempfile.mkdtemp())
    try:
        files = {p.stem: p for p in sorted((raw / "mevzuat").glob("*")) if p.suffix in (".pdf", ".doc", ".docx")}
        old = [p for p in files.values() if p.suffix == ".doc" and not is_html(p)]
        if old:
            subprocess.run(["soffice", "--headless", "--convert-to", "docx", "--outdir", str(tmp), *map(str, old)],
                           check=True, capture_output=True, timeout=170)
        for id, meta in src.items():
            p = files.get(id)
            if p is None:
                skipped.append((f"mevzuat/{id}", "dosya yok")); continue
            html = p.suffix == ".doc" and is_html(p)
            q = tmp / (id + ".docx") if p.suffix == ".doc" and not html else p
            text = html_doc_text(p) if html else pdf_text(q) if q.suffix == ".pdf" else docx_text(q)
            tarih = docx_revision(q) if q.suffix == ".docx" else None
            if not tarih:
                m = re.search(r"(\d{2})\.(\d{2})\.(20\d{2})", text[:300])
                tarih = f"{m[3]}-{m[2]}-{m[1]}" if m else None
            if not tarih:  # Resmi Gazete degisiklik listesi
                rg = re.findall(r"(\d{1,2})/(\d{1,2})/(\d{4}) \| \d{5}", text)
                tarih = max((f"{y}-{int(a):02d}-{int(g):02d}" for g, a, y in rg), default=None)
            add(id, "YTÜ " + meta["baslik"].replace("YTÜ ", ""), meta["tur"], text, p.relative_to(raw), meta["url"],
                period(meta["baslik"]) if meta["tur"] == "takvim" else None, tarih)
    finally:
        shutil.rmtree(tmp)

    # 2) bolum sitesi
    web = raw / "yzvm-web"
    man, seen_files = [], set()
    for r in csv.DictReader(open(web / "manifest.csv", encoding="utf-8")):
        if r["durum"] == "ok" and r["dosya"] not in seen_files:
            seen_files.add(r["dosya"]); man.append(r)
    ref, n = {}, 0
    for r in (x for x in man if x["tur"] == "sayfa"):
        title, date, links, text = web_page(web / r["dosya"])
        for l in links:
            u = unquote(urljoin("https://ai.yildiz.edu.tr/", l)).replace("http://", "https://")
            if "/files/" in u:
                ref.setdefault(u, (title, date))
        path = re.sub(r"https://ai\.yildiz\.edu\.tr", "", r["url"])
        stripped = re.sub(r"\S+\.(pdf|docx?|xlsx?)\b", "", text)
        if re.match(r"^/?(duyurular|haberler|etkinlikler|node|bolum)?(\?.*)?$", path):
            skipped.append((r["dosya"], "liste/ana sayfa")); continue
        if len(one_line(stripped)) < 80:
            skipped.append((r["dosya"], "içerik yok, yalnızca başlık veya bağlantı: " + title)); continue
        n += 1
        kind = "haber" if "/personel/" in path and "idari" not in path else "duyuru" if date else "bolum-sayfasi"
        explicit = period(title) or period(text) if kind == "duyuru" else None
        donem = explicit or (date_period(date) if date else None)
        add("web-" + Path(r["dosya"]).stem[:6], title, kind, f"{title}\n\n{text}", Path("yzvm-web") / r["dosya"], r["url"], donem, date,
            "belge" if explicit else "yayin-tarihi")
    for r in (x for x in man if x["tur"] == "dosya"):
        p = web / r["dosya"]
        u = unquote(r["url"])
        name = Path(u).stem
        text = pdf_text(p) if p.suffix == ".pdf" else docx_text(p) if p.suffix == ".docx" else ""
        if len(text) < 80:
            skipped.append((r["dosya"], "metin çıkmadı (görsel)")); continue
        title, date = ref.get(u, (None, None))
        head = one_line(text[:350])
        kind = ("ders-programi" if re.search(r"ders-?_?prog", name) else "sinav-programi" if re.search(r"vize|final|butunleme|sinav-prog", name)
                else "bolum-belgesi")
        donem = period(name) or period(title or "") or period(head)
        term_head = period(head) or period(title or "")
        explicit = donem
        if kind != "bolum-belgesi" and term_head and donem and len(term_head) > len(donem) and term_head.startswith(donem):
            donem = term_head
        if kind == "bolum-belgesi" and not donem and date:
            donem = date_period(date)
        label = title or name
        if kind == "bolum-belgesi" or not title:
            label = f"{title} ({name})" if title else name
        elif "lisans" in name:
            label += " (Yüksek Lisans)" if "yuksek-lisans" in name else " (Lisans)"
        add("dosya-" + re.sub(r"[^\w]+", "-", name)[:60], label, kind, text, Path("yzvm-web") / r["dosya"], r["url"], donem, date,
            "belge" if explicit else "yayin-tarihi")

    # 3) Bologna
    bol = raw / "bologna-yzvm"
    base = "https://bologna.yildiz.edu.tr/index.php?r="
    if (bol / "ders-listesi.html").exists():
        lst = (bol / "ders-listesi.html").read_text(encoding="utf-8").replace("&amp;", "&")
        urls = {m[1]: m[0] for m in re.finditer(r"course/view&id=(\d+)&aid=181&pid=\d+", lst)}
        for p in sorted((bol / "courses").glob("*.html")):
            title, text, info = course(p, "")
            add(f"ders-{info['Kodu'].lower()}-{p.stem}", title, "ders", text, p.relative_to(raw), base + urls[p.stem])
        for p in sorted((bol / "programs").glob("*.html")):
            title, text = program(p)
            add(f"program-{p.stem}", title, "program", text, p.relative_to(raw), f"{base}program/view&id={p.stem}&aid=181")
        skipped += [("bologna-yzvm/birim.html", "bölüm sitesinde var"), ("bologna-yzvm/personel.html", "bölüm sitesinde var"),
                    ("bologna-yzvm/ders-listesi.html", "yalnızca liste")]

    ids = Counter(d["id"] for d in docs)
    assert max(ids.values()) == 1, [i for i, c in ids.items() if c > 1]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(out.with_name(out.stem + "_atlananlar.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["dosya", "neden"]); w.writerows(skipped)
    print(len(docs), "belge,", len(skipped), "atlanan |", dict(Counter(d["kategori"] for d in docs)))


if __name__ == "__main__":
    main()
