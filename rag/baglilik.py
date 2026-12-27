"""Kanita baglilik: cevap modele verilen belgelere mi dayaniyor, yoksa model uyduruyor mu?

    python -m rag.baglilik puanla data/runs/naive-ytu-s*.jsonl
    python -m rag.baglilik rapor data/runs/naive-ytu-s*.jsonl data/runs/agentic-ytu-s*.jsonl --details data/judge/ayrinti.jsonl

Dogruluktan ayri bir olcumdur: judge dogru cevabi gormez, yalnizca modele giden belgeleri, soruyu ve cevabi gorur.
Cevap iddialara ayrilir. Butun iddialar belgelerde varsa cevap `bagli`, biri bile yoksa `bagsiz`, iddia yoksa `yok` (cevap vermedi) sayilir.
`--details` (rag.judge rapor ciktisi) verilirse baglilik dogrulukla caprazlanir.
Judge ayarlari `rag/judge.py` ile aynidir (RAG_JUDGE_*). Varsayilan olarak yalnizca dev sorularina bakar.
"""
import argparse
import hashlib
import json
import os
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

from rag.data import ROOT, read_jsonl
from rag.judge import TYPES, Judge, fill, load_questions, load_runs, load_verdicts, rate, rule_verdict, sign_test
from rag.prompts import LABELS

INSTRUCTIONS = (Path(__file__).parent / "baglilik_talimati.md").read_text(encoding="utf-8").strip()
SUPPORT = ("var", "yok", "celiski")
CROSS = {
    (True, "bagli"): "belgeye dayanan doğru cevap",
    (True, "bagsiz"): "doğru ama belgede yok (şanslı tahmin)",
    (False, "bagli"): "belgeye dayanıyor ama yanlış (eksik belge veya yanlış yorum)",
    (False, "bagsiz"): "yanlış, belgede de yok veya belgeyle çelişiyor (uydurma)",
}


# --- Puanlama ---

def evidence(run):
    """Modele giden belge metni. Agentic'te arac ciktilari, otekilerde son model cagrisindaki belgeler."""
    if "tool_calls" in run or any(s["type"] == "tool" for s in run["steps"]):
        # Tekrarlanan ve hatali cagrilar bilgi tasimaz. Cagrinin kendisi gerekir: tek basina "3" ne sorulduysa onu anlatir.
        return "\n\n".join(f"{s['tool']} {s['arguments']}\n{s['output']}" for s in run["steps"]
                           if s["type"] == "tool" and not s["error"] and not s["repeated"])
    text = [s for s in run["steps"] if s["type"] == "llm"][-1]["messages"][-1]["content"]
    documents, question = LABELS["ytu"]
    return text.removeprefix(f"{documents}:").rsplit(f"\n\n{question}: ", 1)[0].strip()


def key(q, answer, documents):
    text = json.dumps([q["id"], q["question"], answer.strip(), documents], ensure_ascii=False)
    return "b-" + hashlib.sha256(text.encode()).hexdigest()[:12]


def messages(q, answer, documents):
    # Belgeler basta: sunucu ayni belgelerin onbellegini kullanabilir.
    return [{"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": f"<belgeler>\n{documents or '(hiç belge verilmedi)'}\n</belgeler>\n\n<soru>\n{q['question']}\n</soru>\n\n<cevap>\n{answer.strip()}\n</cevap>"}]


def parse_claims(text):
    """Iddia listesi ya da okunamiyorsa None."""
    text = text.rsplit("</think>", 1)[-1]
    try:
        claims = json.loads(text[text.find("{"):text.rfind("}") + 1])["iddialar"]
        rows = [{"iddia": str(c["iddia"]), "karar": c["karar"], "alintilar": [str(a) for a in c.get("alintilar") or []],
                 "gerekce": str(c.get("gerekce", ""))} for c in claims]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return rows if all(c["karar"] in SUPPORT for c in rows) else None


def verdict(claims):
    return "yok" if not claims else "bagli" if all(c["karar"] == "var" for c in claims) else "bagsiz"


def words(text):
    return " ".join(re.findall(r"\w+", text.replace("İ", "i").replace("I", "ı").lower()))


def quoted(claim, documents):
    """Alinti gercekten belgede var mi? Uc noktayla kisaltilmis alintinin her parcasi aranir."""
    source = words(documents)
    parts = [words(p) for a in claim["alintilar"] for p in re.split(r"\.\.\.|…", a)]
    parts = [p for p in parts if p]
    return bool(parts) and all(p in source for p in parts)


class GroundingJudge(Judge):
    instructions = INSTRUCTIONS

    def __call__(self, q, answer, documents):
        text, used = self.ask(messages(q, answer, documents))
        claims = parse_claims(text)
        if claims is None:
            return None, text, used
        for c in claims:
            if c["karar"] == "var":
                c["alinti_belgede"] = quoted(c, documents)
        return (verdict(claims), claims), text, used


def judge_runs(runs, questions, judge, out, workers=4):
    known, todo = load_verdicts(out, judge), {}
    for run in runs:
        q, answer, documents = questions[run["id"]], run["answer"].strip(), evidence(run)
        k = key(q, answer, documents)
        if k not in known and rule_verdict(answer) is None:
            todo[k] = ({"id": q["id"], "question": q["question"], "answer": answer}, (q, answer, documents))
    return fill(todo, judge, out, workers)


# --- Rapor ---

def collect(systems, questions, saved, details=()):
    """{sistem: {seed: {soru: satir}}}. `correct` yalnizca dogruluk ayrintisi verilirse dolar."""
    correct = {(d["system"], d["seed"], d["id"]): d for d in details}
    rows, missing = {}, 0
    for name, seeds in systems.items():
        rows[name] = {}
        for seed, runs in seeds.items():
            rows[name][seed] = {}
            for i, run in runs.items():
                q, claims = questions[i], []
                label = rule_verdict(run["answer"])
                if label is None:
                    v = saved.get(key(q, run["answer"], evidence(run)))
                    if v is None:
                        missing += 1
                        continue
                    label, claims = v["verdict"], v["reason"]
                d = correct.get((name, seed, i))
                if details and (d is None or d["answer"] != run["answer"]):
                    raise SystemExit(f"{name}, seed {seed}, {i}: --details dosyasında bu cevabın doğruluk kararı yok.")
                if d and d["label"] == "yok":  # cevap verip vermedigine iki olcumde ayni karar gecerli olsun
                    label, claims = "yok", []
                rows[name][seed][i] = {"system": name, "seed": seed, "id": i, "type": q["type"], "question": q["question"], "gold": q["answer"],
                                       "answer": run["answer"], "label": label, "correct": d and d["correct"], "claims": claims,
                                       "sql": any(s["type"] == "tool" and s["tool"] == "sql_query" and not s["error"] and not s["repeated"] for s in run["steps"])}
    if missing:
        raise SystemExit(f"{missing} cevabın kararı yok. Önce aynı dosyalarla `puanla` çalıştırın.")
    return rows


def report(rows, crossed=False):
    answered = lambda r: r["label"] != "yok"
    grounded, invented = lambda r: r["label"] == "bagli", lambda r: r["label"] == "bagsiz"
    for name, seeds in rows.items():
        flat = [r for v in seeds.values() for r in v.values()]
        given = [r for r in flat if answered(r)]
        claims = [c for r in given for c in r["claims"]]
        print(f"\n{name}: {len(flat)} cevap, seed {sorted(seeds)}")
        print(f"  cevap verdi             {len(given)}/{len(flat)}")
        print(f"  belgeye bağlı           {sum(map(grounded, given))}/{len(given)}   {rate(seeds, grounded, answered)}   (cevap verdiklerinde)")
        for t in TYPES:
            part = [r for r in given if r["type"] == t]
            print(f"    {t:<13}         {sum(map(grounded, part))}/{len(part)}")
        print(f"  dayanaksız cevap        {rate(seeds, invented, lambda r: True)}   (bütün sorularda)")
        if claims:
            kinds = Counter(c["karar"] for c in claims)
            print(f"  iddialar                {len(claims)}: {kinds['var']} belgede var, {kinds['yok']} yok, {kinds['celiski']} çelişiyor")
        unquoted = [r["id"] for r in given if any(c["karar"] == "var" and not c["alinti_belgede"] for c in r["claims"])]
        if unquoted:
            print(f"  UYARI: judge'ın alıntısı belgede bulunamadı, elle bakın: {', '.join(unquoted)}")
        # Judge, sorgunun gercekten sorulan seyi olcup olcmedigini guvenilir bicimde denetleyemiyor (gunluk, 26 Aralik 2026).
        from_sql = [r["id"] for r in given if grounded(r) and r["sql"]]
        if from_sql:
            print(f"  SQL sonucuyla `bagli` sayılanlar, sorguya elle bakın: {', '.join(from_sql)}")
        if crossed:
            table = Counter((r["correct"], r["label"]) for r in given)
            for cell, meaning in CROSS.items():
                print(f"    {table[cell]:>3}  {meaning}")
    # Cekimser kalan sistem cevap verdiklerinde avantajli gorunebilir, bu yuzden ikililer butun ortak sorularla karsilastirilir.
    for (a, x), (b, y) in combinations(rows.items(), 2):
        for seed in sorted(set(x) & set(y)):
            both = set(x[seed]) & set(y[seed])
            only_a = sum(invented(x[seed][i]) and not invented(y[seed][i]) for i in both)
            only_b = sum(invented(y[seed][i]) and not invented(x[seed][i]) for i in both)
            print(f"\nseed {seed}, {len(both)} ortak soru: yalnızca {a} dayanaksız {only_a}, yalnızca {b} dayanaksız {only_b}, işaret testi p = {sign_test(only_a, only_b):.3f}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["puanla", "rapor"])
    p.add_argument("files", nargs="+", help="kayıt dosyaları")
    p.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    p.add_argument("--verdicts", help="kararların dosyası, varsayılan data/judge/baglilik-<split>.jsonl")
    p.add_argument("--workers", type=int, default=4, help="puanla: aynı anda kaç istek")
    p.add_argument("--details", help="rapor: `rag.judge rapor --details` çıktısı, doğrulukla çaprazlamak için")
    p.add_argument("--out", help="rapor: cevap başına karar ve iddiaların yazılacağı JSONL")
    args = p.parse_args()
    path = Path(args.verdicts or ROOT / f"data/judge/baglilik-{args.split}.jsonl")
    questions = load_questions(args.split)
    systems = load_runs(args.files, questions)
    if args.command == "puanla":
        # Iddia listesi, dogruluk kararindan uzundur.
        params = None if "RAG_JUDGE_PARAMS" in os.environ else {"temperature": 0, "max_tokens": 2048}
        runs = [r for seeds in systems.values() for rows in seeds.values() for r in rows.values()]
        if judge_runs(runs, questions, GroundingJudge(params=params), path, args.workers):
            raise SystemExit(1)
        return
    saved = {v["key"]: v for v in read_jsonl(path)} if path.exists() else {}
    rows = collect(systems, questions, saved, read_jsonl(args.details) if args.details else ())
    report(rows, crossed=bool(args.details))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for seeds in rows.values() for v in seeds.values() for r in v.values()),
                                  encoding="utf-8")


if __name__ == "__main__":
    main()
