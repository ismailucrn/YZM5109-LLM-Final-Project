from scripts.eval_student import answers, compare
from scripts.student_questions import check, plain


def row(i="a", asil="Final kaç puan?", ogrenci="final kac pn", karar=""):
    return {"id": i, "asil": asil, "ogrenci": ogrenci, "karar": karar, "not": ""}


def test_plain_keeps_words_numbers_and_codes():
    assert plain("İYS'de Şubat ayı ÇIĞ gibi, saat 13.00'te mi?") == "iysde subat ayi cig gibi saat 13.00te mi"
    assert plain("Doğal Dil İşleme (YZM3011) 2026-2027 güz.") == "dogal dil isleme yzm3011 2026-2027 guz"


def test_check():
    assert check([row()], {"a": "Final kaç puan?"}) == []
    original = {"a": "2026'da kaç gün?"}
    bad = lambda **k: check([row(asil="2026'da kaç gün?", **k)], original)
    assert bad(ogrenci="2026da kac gun") == []
    assert "sayılar" in bad(ogrenci="2025te kac gun")[0]
    assert "Türkçe karakter" in bad(ogrenci="2026da kaç gun")[0]
    assert "karar" in bad(ogrenci="2026da kac gun", karar="belki")[0]
    assert "değişmiş" in check([row()], {"a": "Vize kaç puan?"})[0]
    assert "yok" in check([row()], {"a": "Final kaç puan?", "b": "?"})[0]


def test_compare_counts_broken_and_fixed():
    r = compare([1, 1, 1, 0], [1, 0, 0, 1], samples=200)
    assert (r["once"], r["sonra"], r["bozulan"], r["duzelen"]) == (75, 50, 2, 1)


def test_answers_splits_system_and_writing():
    d = [{"system": s, "seed": 0, "id": "x"} for s in ("naive", "naive-ogrenci", "advanced-karaktersiz")]
    assert {s: set(a) for s, a in answers(d).items()} == {"naive": {"asil", "ogrenci"}, "advanced": {"karaktersiz"}}
