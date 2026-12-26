"""YTÜ-RAG-QA soru dosyasını denetler: biçim, kanıt kimlikleri, SQL sorguları ve dağılım.

    python scripts/check_questions.py data/questions/ytu_rag_qa.jsonl
    python scripts/check_questions.py data/questions/ytu_rag_qa.jsonl --show-sql   # sorgu sonuçlarını da yazar

Cevabın doğru, sorunun açık olup olmadığını denetlemez. Onu insan kontrol eder.
"""

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from rag.prompts import ABSTAIN  # noqa: E402

FIELDS = ["id", "type", "question", "answer", "evidence", "sql", "split", "writer", "checker"]
TYPES = ["tek", "cok", "sql", "cevaplanamaz"]
RELATIVE_DAY = re.compile(r"\b(bugün|yarın|dün|bu hafta|bu dönem|gelecek dönem)", re.IGNORECASE)


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def normalize(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def check(rows, chunk_ids, db, other_questions=()):
    """Hataları (soru kimliği, açıklama) listesi olarak döndürür."""
    errors, ids = [], set()
    seen = {normalize(q) for q in other_questions}
    no_answer = ABSTAIN["ytu"]
    for number, row in enumerate(rows, 1):
        qid = row.get("id") or f"{number}. satır"

        def error(message):
            errors.append((qid, message))

        if list(row) != FIELDS:
            error(f"alanlar {FIELDS} olmalı")
            continue
        if qid in ids:
            error("kimlik tekrar ediyor")
        ids.add(qid)
        if normalize(row["question"]) in seen:
            error("soru tekrar ediyor")
        seen.add(normalize(row["question"]))
        if not row["question"].strip() or not row["answer"].strip() or not row["writer"].strip():
            error("question, answer ve writer boş olamaz")
        if row["split"] not in ("dev", "test"):
            error("split dev veya test olmalı")
        if RELATIVE_DAY.search(row["question"]):
            error("soruda göreli zaman var, tarihi veya dönemi yazın")

        kind, evidence = row["type"], row["evidence"]
        if kind not in TYPES:
            error(f"type {TYPES} içinden olmalı")
            continue
        for chunk_id in evidence:
            if chunk_id not in chunk_ids:
                error(f"parça yok: {chunk_id}")
        if kind == "tek" and not evidence:
            error("tek adımlı soruda kanıt yok")
        if kind == "cok" and len(set(evidence)) < 2:
            error("çok adımlı soruda en az iki farklı parça olmalı")
        if kind in ("sql", "cevaplanamaz") and evidence:
            error("evidence boş olmalı")
        if (kind == "cevaplanamaz") != (row["answer"] == no_answer):
            error(f"'{no_answer}' cevabı yalnızca cevaplanamaz sorularda ve aynen yazılır")
        if (kind == "sql") != bool(row["sql"]):
            error("sql alanı yalnızca SQL sorularında doldurulur")
        if kind == "sql" and row["sql"]:
            try:
                if not db.execute(row["sql"]).fetchall():
                    error("sorgu boş sonuç döndürdü")
            except sqlite3.Error as e:
                error(f"sorgu çalışmadı: {e}")
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("questions")
    ap.add_argument("--data", default=str(ROOT / "data" / "processed"))
    ap.add_argument("--show-sql", action="store_true")
    args = ap.parse_args()

    data = Path(args.data)
    rows = read_jsonl(args.questions)
    chunk_ids = {c["chunk_id"] for c in read_jsonl(data / "ytu_chunks.jsonl")}
    db = sqlite3.connect((data / "ytu.db").resolve().as_uri() + "?mode=ro", uri=True)
    trial = [r["question"] for r in read_jsonl(ROOT / "scripts" / "deneme_sorulari.jsonl")]

    errors = check(rows, chunk_ids, db, trial)
    counts = Counter((r.get("type"), r.get("split")) for r in rows)
    for kind in TYPES:
        print(f"{kind:<13} dev {counts[kind, 'dev']:>3}  test {counts[kind, 'test']:>3}")
    print(f"Toplam {len(rows)} soru, kontrol eden yazılmamış: {sum(not r.get('checker') for r in rows)}")
    if args.show_sql and not errors:
        for r in rows:
            if r["type"] == "sql":
                print(f"\n{r['id']} {r['question']}\n  cevap: {r['answer']}\n  sorgu: {db.execute(r['sql']).fetchall()}")
    for qid, message in errors:
        print(f"HATA {qid}: {message}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
