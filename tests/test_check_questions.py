import sqlite3

from rag.prompts import ABSTAIN
from scripts.check_questions import check

CHUNKS = {"a#m1", "b#m2"}


def row(**changes):
    base = {"id": "1", "type": "tek", "question": "Final ne zaman?", "answer": "Ocakta.", "evidence": ["a#m1"],
            "sql": "", "split": "dev", "writer": "x", "checker": ""}
    return {**base, **changes}


def messages(*rows, **kwargs):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE t (x)")
    db.execute("INSERT INTO t VALUES (1)")
    return [message for _, message in check(list(rows), CHUNKS, db, **kwargs)]


def test_valid_rows_pass():
    assert messages(
        row(),
        row(id="2", type="cok", question="İkisi?", evidence=["a#m1", "b#m2"]),
        row(id="3", type="sql", question="Kaç?", evidence=[], sql="SELECT x FROM t"),
        row(id="4", type="cevaplanamaz", question="Yok mu?", evidence=[], answer=ABSTAIN["ytu"]),
    ) == []


def test_broken_rows_are_reported():
    assert "parça yok: c#m9" in messages(row(evidence=["c#m9"]))
    assert "çok adımlı soruda en az iki farklı parça olmalı" in messages(row(type="cok", evidence=["a#m1", "a#m1"]))
    assert "sorgu boş sonuç döndürdü" in messages(row(type="sql", evidence=[], sql="SELECT x FROM t WHERE x = 2"))
    assert any(m.startswith("sorgu çalışmadı") for m in messages(row(type="sql", evidence=[], sql="SELECT y FROM t")))
    assert "kimlik tekrar ediyor" in messages(row(), row(question="Başka?"))
    assert "soru tekrar ediyor" in messages(row(), other_questions=["final ne zaman"])
    assert "soruda göreli zaman var, tarihi veya dönemi yazın" in messages(row(question="Yarın final var mı?"))
    assert any("yalnızca cevaplanamaz" in m for m in messages(row(type="cevaplanamaz", evidence=[], answer="Yok.")))
