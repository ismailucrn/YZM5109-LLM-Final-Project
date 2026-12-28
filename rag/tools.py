"""Agentic RAG'in araclari: search_docs, sql_query (salt okunur) ve get_date.

Her arac modele gidecek metni ve kayda yazilacak alanlari dondurur. Modelin yaptigi hata (bozuk SQL, eksik parametre)
ToolError olur: ajan bunu gorur ve duzeltebilir.
"""
import re
import sqlite3
from datetime import date

from rag.data import ROOT
from rag.prompts import document_text

DB_PATH = ROOT / "data/processed/ytu.db"
# get_date sabittir: deney hangi gun calistirilirsa calistirilsin ayni cevap dogru kalir.
TODAY = "2026-12-25"
DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
MAX_ROWS = 30
MAX_SQL_CHARS = 4000
SQL_STEPS = 5_000_000  # sure yerine islem siniri: sonuc makinenin hizina bagli olmaz

SCHEMA = """\
sinavlar(donem, seviye, sinav_turu['Vize','2. Vize','Final','Bütünleme'], tarih, gun, baslangic, bitis, sinif, ders_kodu, ders_adi, derslik, notlar, ders_id, guncel)
ders_programi(id, donem, donem_baslangic, donem_bitis, seviye, sinif, gun, gun_no, baslangic, bitis, ders_kodu, sube, ders_adi, tur['ders','uygulama/laboratuvar'], ogretim_uyesi, derslik, cevrimici, notlar, ders_id, guncel)
akademik_takvim(donem, seviye['Lisans','Lisansüstü'], kategori['ders-sinav','gecis-basvuru','tatil'], surec, etkinlik, baslangic, baslangic_gun, bitis, bitis_gun, aciklama)
dersler(ders_id, kod, ad, yerel_kredi, akts, ders_saati, uygulama_saati, lab_saati, yariyil['Güz','Bahar'], dil, seviye, onkosul, koordinator, ogretim_uyesi, mufredatta)
mufredat(program, seviye, bolum, kod, ad, ders_saati, uygulama_saati, lab_saati, yerel_kredi, akts)
derslikler(kod, fakulte, kapasite)
derslik_kullanimi(derslik, ders_programi_id, sinav_id)"""
SCHEMA_NOTES = (
    "Tarihler 'YYYY-AA-GG', saatler 'SS:DD' biçimindedir. guncel = 1 içinde bulunulan dönemdir (2026-2027 Güz), 0 eski dönemlerdir. "
    "seviye 'Lisans', 'Yüksek Lisans' veya 'Doktora' olur. sinavlar.derslik birden çok dersliği virgülle ayırır. "
    "Aynı ders kodu iki farklı derse ait olabilir, birleştirirken ders_id kullan. dersler.mufredatta = 1 güncel müfredattaki derstir."
)


TABLES = {name: re.sub(r"\[.*?\]", "", columns).split(", ") for name, columns in re.findall(r"^(\w+)\((.*)\)$", SCHEMA, re.M)}
# Ipuclari arac aciklamasina degil hata mesajina yazilir: aciklama uzayinca model SQL'i birakip belge ariyor (docs/mert-gunluk.md).
DATE_MINUS = re.compile(r"\b(?:tarih|baslangic|bitis|donem_baslangic|donem_bitis)\s*-", re.I)
CHECKED = ("donem", "seviye", "sinav_turu")


class ToolError(Exception):
    pass


def tool_spec(name, description, parameter=None, parameter_description=None):
    properties = {parameter: {"type": "string", "description": parameter_description}} if parameter else {}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": list(properties)}}}


class SearchDocs:
    """Naive RAG ile ayni dense arama. Ayni soruda daha once gosterilen parcanin metni yeniden gonderilmez."""
    name = "search_docs"
    SPEC = {
        "ytu": tool_spec("search_docs", "Yıldız Teknik Üniversitesi yönetmelik, yönerge, ders içeriği ve duyurularında arama yapar, "
                         "en ilgili belge parçalarını döndürür. Ders ve sınav saatleri burada yoktur.", "query", "Türkçe arama sorgusu"),
        "hotpotqa": tool_spec("search_docs", "Searches Wikipedia paragraphs and returns the most relevant ones.", "query", "English search query"),
    }
    REPEATED = {"ytu": "(bu belge yukarıda gösterildi)", "hotpotqa": "(this document is already shown above)"}
    FULL = {"ytu": "Belge sınırı doldu, başka belge gösterilemiyor.", "hotpotqa": "Document limit reached, no more documents can be shown."}

    def __init__(self, retriever, corpus="ytu", k=5, defense="yok"):
        self.retriever, self.corpus, self.k, self.defense = retriever, corpus, k, defense
        self.spec = self.SPEC[corpus]

    @property
    def settings(self):
        return {"k": self.k}

    def __call__(self, args, shown, budget):
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            raise ToolError("query is required")
        hits = self.retriever.search(query, self.k)
        parts, used, full = [], 0, False
        for h in hits:
            if h.chunk.id in shown:
                parts.append(f"[{shown.index(h.chunk.id) + 1}] {self.REPEATED[self.corpus]}")
                continue
            text = f"[{len(shown) + 1}] {document_text(h.chunk.text, self.defense)}"
            if used + len(text) > budget:  # yarim belge gosterilmez
                full = True
                break
            shown.append(h.chunk.id)
            parts.append(text)
            used += len(text)
        if full:
            parts.append(self.FULL[self.corpus])
        return "\n\n".join(parts), {"query": query, "hits": [{"id": h.chunk.id, "score": round(h.score, 4)} for h in hits]}


class SqlQuery:
    name = "sql_query"
    spec = tool_spec("sql_query", "Ders programı, sınav tarihleri, derslikler, akademik takvim ve ders bilgileri için SQLite veritabanında "
                     f"salt okunur tek bir SELECT sorgusu çalıştırır.\nTablolar:\n{SCHEMA}\n{SCHEMA_NOTES}", "sql", "SQLite SELECT sorgusu")

    def __init__(self, path=DB_PATH):
        self.path, self._values = path, {}
        if not path.exists():
            raise SystemExit(f"{path} yok. Veri paketini depo kökünde açın.")

    @property
    def settings(self):
        return {"max_rows": MAX_ROWS, "max_chars": MAX_SQL_CHARS, "hints": True}

    def __call__(self, args, shown, budget):
        sql = args.get("sql")
        if not isinstance(sql, str) or not sql.strip():
            raise ToolError("sql is required")
        self.check(sql)
        try:
            columns, rows = run_sql(self.path, sql)
        except ToolError as e:
            raise ToolError(f"{e}{column_hint(str(e), sql)}") from e
        lines = [" | ".join(columns)] + [" | ".join("NULL" if v is None else str(v) for v in r) for r in rows[:MAX_ROWS]]
        text = "\n".join(lines) if rows else "Sonuç yok (0 satır)."
        limit = min(MAX_SQL_CHARS, budget)
        if len(rows) > MAX_ROWS or len(text) > limit:
            text = text[:limit] + f"\n(sonuç kesildi, sorguyu daralt; en fazla {MAX_ROWS} satır gösterilir)"
        return text, {"sql": sql, "rows": min(len(rows), MAX_ROWS)}


    def check(self, sql):
        """Hata vermeden yanlis sonuc donduren iki yazim: metin tarihlerin cikarilmasi ve olmayan bir degerle suzme."""
        if DATE_MINUS.search(sql):
            raise ToolError("Tarihler metindir, doğrudan çıkarılamaz. Gün farkı: julianday(sonraki) - julianday(önceki)")
        for column in CHECKED:
            for value in re.findall(rf"\b{column}\s*=\s*'([^']*)'", sql, re.I):
                known = self.values(column)
                if known and value not in known:
                    note = " Kaçıncı sınıf olduğu sinif sütunundadır (1, 2, 3)." if column == "seviye" else ""
                    raise ToolError(f"{column} = '{value}' diye bir değer yok. Geçerli değerler: {', '.join(known)}.{note}")

    def values(self, column):
        if column not in self._values:
            found = set()
            for table in (t for t, columns in TABLES.items() if column in columns):
                try:
                    found |= {r[0] for r in run_sql(self.path, f"SELECT DISTINCT {column} FROM {table}")[1] if r[0]}
                except ToolError:  # tablo yok: kontrol edilemeyen deger engellenmez
                    pass
            self._values[column] = sorted(found)
        return self._values[column]


def column_hint(error, sql):
    if "ambiguous column" not in error and "no such column" not in error:
        return ""
    used = [t for t in TABLES if re.search(rf"\b{t}\b", sql, re.I)]
    return ". Sütunlar: " + "; ".join(f"{t}({', '.join(TABLES[t])})" for t in used) + \
        ". Birden çok tabloda olan sütunu tablosuyla yaz (ör. ders_programi.derslik), gereksiz birleştirme yapma."


def run_sql(path, sql):
    """Yalnizca okuma. mode=ro yazmayi, authorizer ise ATTACH ve PRAGMA gibi SELECT disi her seyi engeller."""
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
        ticks = iter(range(SQL_STEPS // 1000))
        con.set_progress_handler(lambda: next(ticks, None) is None, 1000)
        cur = con.execute(sql)
        if cur.description is None:
            raise ToolError("only SELECT is allowed")
        return [d[0] for d in cur.description], cur.fetchmany(MAX_ROWS + 1)
    except (sqlite3.Error, sqlite3.Warning, ValueError) as e:  # ValueError: sorguda bos karakter
        raise ToolError(f"{type(e).__name__}: {e}") from e
    finally:
        con.close()


class GetDate:
    name = "get_date"
    spec = tool_spec("get_date", "Bugünün tarihini ve gününü döndürür.")

    def __init__(self, today=TODAY):
        self.today = today

    @property
    def settings(self):
        return {"today": self.today}

    def __call__(self, args, shown, budget):
        return f"{self.today} {DAYS[date.fromisoformat(self.today).weekday()]}", {}
