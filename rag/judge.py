"""YTU cevaplarini LLM judge ile puanlar: dogru, yanlis veya yok (cevap vermedi).

    python -m rag.judge puanla data/runs/naive-ytu-s*.jsonl           # judge modelini cagirir
    python -m rag.judge rapor data/runs/naive-ytu-s*.jsonl data/runs/agentic-ytu-s*.jsonl
    python -m rag.judge ornek data/runs/*-ytu-s*.jsonl --n 50 --out data/judge/elle.csv
    python -m rag.judge uyum data/judge/elle-ismail.csv data/judge/elle-mert.csv

Hepsi varsayilan olarak yalnizca dev sorularina bakar, test icin `--split test` yazilir.
Judge modeli ortam degiskenleriyle secilir (OpenAI uyumlu her sunucu):
    RAG_JUDGE_BASE_URL, RAG_JUDGE_MODEL, RAG_JUDGE_API_KEY
    RAG_JUDGE_PARAMS  istege eklenecek ayarlar, varsayilan {"temperature": 0, "max_tokens": 1024}

Judge cevabin hangi sistemden geldigini gormez. Ayni soruya verilen ayni cevap bir kez puanlanir.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from math import comb
from pathlib import Path
from statistics import mean, stdev

from openai import OpenAI

from rag.data import ROOT, read_jsonl
from rag.prompts import ABSTAIN

QUESTIONS = ROOT / "data/questions/ytu_rag_qa.jsonl"
INSTRUCTIONS = (Path(__file__).parent / "judge_talimati.md").read_text(encoding="utf-8").strip()
LABELS = ("dogru", "yanlis", "yok")
ASCII = str.maketrans("ğĞıİşŞ", "gGiIsS")  # elle "Doğru" veya "YANLIŞ" yazilabilir
TYPES = ("tek", "cok", "sql", "cevaplanamaz")


# --- Puanlama ---

def normalize(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def rule_verdict(answer):
    """Standart cekimserlik cumlesi ve bos cevap icin modele sorulmaz."""
    return "yok" if normalize(answer) in ("", normalize(ABSTAIN["ytu"])) else None


def key(q, answer):
    """Soru, dogru cevap veya sistemin cevabi degisirse eski karar kullanilmaz."""
    text = json.dumps([q["id"], q["question"], q["answer"], answer.strip()], ensure_ascii=False)
    return "c-" + hashlib.sha256(text.encode()).hexdigest()[:12]  # c-: Excel kodu sayi sanmasin


def judge_messages(q, answer):
    data = {"soru": q["question"], "dogru_cevap": q["answer"], "sistemin_cevabi": answer.strip()}
    return [{"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False, indent=1)}]


def parse_verdict(text):
    """(karar, gerekce) ya da okunamiyorsa None. Dusunen modellerin metni atlanir."""
    text = text.rsplit("</think>", 1)[-1]
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start:end + 1])
        label = data["karar"]
    except (ValueError, KeyError, TypeError):
        return None
    return (label, str(data.get("gerekce", ""))) if label in LABELS else None


class Judge:
    instructions = INSTRUCTIONS

    def __init__(self, base_url=None, model=None, params=None):
        self.model = model or os.environ.get("RAG_JUDGE_MODEL")
        base_url = base_url or os.environ.get("RAG_JUDGE_BASE_URL")
        if not self.model or not base_url:
            raise SystemExit("RAG_JUDGE_BASE_URL ve RAG_JUDGE_MODEL ayarlanmalı (README, \"LLM judge\").")
        self.params = params if params is not None else json.loads(os.environ.get("RAG_JUDGE_PARAMS", '{"temperature": 0, "max_tokens": 1024}'))
        # Burada gecikme olculmez, gecici hatalarda yeniden denenir.
        self.client = OpenAI(base_url=base_url, api_key=os.environ.get("RAG_JUDGE_API_KEY", "yok"), max_retries=5)

    @property
    def settings(self):
        return {"model": self.model, "params": self.params, "talimat": hashlib.sha256(self.instructions.encode()).hexdigest()[:12]}

    def ask(self, messages):
        r = self.client.chat.completions.create(model=self.model, messages=messages, **self.params)
        return r.choices[0].message.content or "", (r.usage.prompt_tokens, r.usage.completion_tokens) if r.usage else (0, 0)

    def __call__(self, q, answer):
        text, used = self.ask(judge_messages(q, answer))
        return parse_verdict(text), text, used


def load_verdicts(out, judge):
    """Kayitli kararlar. Baska model, ayar veya talimatla uretilmisse durur."""
    done = read_jsonl(out) if Path(out).exists() else []
    if any(v["judge"] != judge.settings for v in done):
        raise SystemExit(f"{out} başka bir judge modeli, ayarı veya talimatıyla üretilmiş. Yeni bir --verdicts dosyası verin.")
    return {v["key"]: v for v in done}


def fill(todo, judge, out, workers):
    """`todo`: {anahtar: (kayda yazilacak alanlar, judge'a verilecekler)}. Kararlari dosyaya ekler, okunamayan sayisini dondurur."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    failed, tokens = 0, [0, 0]
    with open(out, "a", encoding="utf-8") as f, ThreadPoolExecutor(workers) as pool:
        results = pool.map(lambda item: (item, judge(*item[1][1])), todo.items())
        for i, ((k, (fields, _)), (verdict, text, used)) in enumerate(results, 1):
            tokens = [a + b for a, b in zip(tokens, used)]
            if verdict is None:
                failed += 1
                print(f"{i}/{len(todo)} {fields['id']}: OKUNAMADI {text[:200]!r}", flush=True)
                continue
            label, reason = verdict
            f.write(json.dumps({"key": k, **fields, "verdict": label, "reason": reason, "judge": judge.settings}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{i}/{len(todo)} {fields['id']}: {label}", flush=True)
    print(f"{len(todo) - failed} yeni karar, {failed} okunamadı, {tokens[0]} + {tokens[1]} token -> {out}")
    return failed


def judge_runs(runs, questions, judge, out, workers=4):
    """Eksik kararlari tamamlar ve dosyaya ekler. Okunamayan cevap sayisini dondurur: tahmin edilmez, yeniden calistirinca tekrar sorulur."""
    known, todo = load_verdicts(out, judge), {}
    for run in runs:
        q, answer = questions[run["id"]], run["answer"].strip()
        k = key(q, answer)
        if k not in known and rule_verdict(answer) is None:
            todo[k] = ({"id": q["id"], "question": q["question"], "gold": q["answer"], "answer": answer}, (q, answer))
    return fill(todo, judge, out, workers)


# --- Rapor ---

def load_questions(split):
    return {q["id"]: q for q in read_jsonl(QUESTIONS) if split in (q["split"], "all")}


def load_runs(paths, questions):
    """{sistem: {seed: {soru kimligi: kayit}}}. `ad=yol` yazilirsa sistem o adla gorunur (ayni sistemin varyantlari icin)."""
    systems, models = defaultdict(dict), defaultdict(set)
    for item in paths:
        name, _, path = item.rpartition("=")
        runs = {r["id"]: r for r in read_jsonl(path) if r["id"] in questions}
        if len(runs) != len(questions):
            print(f"UYARI: {path} eksik, {len(runs)}/{len(questions)} soru")
        if not runs:
            continue
        s = next(iter(runs.values()))["settings"]
        name, seed = name or s["system"] + ("+baglam" if s.get("contextual") else ""), s["llm"]["seed"]
        if seed in systems[name]:
            raise SystemExit(f"{path}: {name} için seed {seed} iki kez verilmiş. Varyantlara ad verin: ad={path}")
        systems[name][seed] = runs
        models[json.dumps({k: v for k, v in s["llm"].items() if k != "seed"}, sort_keys=True)].add(name)
    if len(models) > 1:
        print(f"UYARI: sistemler farklı model ayarlarıyla çalışmış, karşılaştırma geçersiz: {dict(models)}")
    return systems


def score(run, q, verdicts):
    label = rule_verdict(run["answer"]) or verdicts.get(key(q, run["answer"]))
    if label is None:
        return None
    if q["type"] == "cevaplanamaz" and label == "dogru":  # dogru cevap zaten "belgelerde yok"
        label = "yok"
    return {"type": q["type"], "label": label, "correct": label == ("yok" if q["type"] == "cevaplanamaz" else "dogru"),
            "tokens": run["input_tokens"] + run["output_tokens"], "latency_s": run["latency_s"]}


def sign_test(a, b):
    n = a + b
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(a, b) + 1)) / 2**n)


def rate(seeds, field, keep):
    """Her seed'in yuzdesi, seed'ler arasi ortalama ve standart sapma. Soru yoksa '-'."""
    values = [[field(r) for r in rows.values() if keep(r)] for rows in seeds.values()]
    if not all(values):
        return "-"
    values = [100 * mean(v) for v in values]
    return f"{mean(values):.1f}" + (f" ± {stdev(values):.1f}" if len(values) > 1 else "")


def report(systems, questions, verdicts):
    scores, missing = {}, 0
    for name, seeds in systems.items():
        scores[name] = {}
        for seed, runs in seeds.items():
            rows = {i: score(r, questions[i], verdicts) for i, r in runs.items()}
            missing += sum(r is None for r in rows.values())
            scores[name][seed] = {i: r for i, r in rows.items() if r}
    if missing:
        raise SystemExit(f"{missing} cevabın kararı yok. Önce aynı dosyalarla `puanla` çalıştırın.")
    answerable = lambda r: r["type"] != "cevaplanamaz"
    correct, abstained = lambda r: r["correct"], lambda r: r["label"] == "yok"
    for name, seeds in scores.items():
        ids = set.intersection(*(set(v) for v in seeds.values()))
        print(f"\n{name}: {len(ids)} soru, seed {sorted(seeds)}")
        print(f"  doğruluk        {rate(seeds, correct, lambda r: True)}")
        if len(seeds) > 1:
            print(f"  pass^{len(seeds)}          {100 * mean(all(v[i]['correct'] for v in seeds.values()) for i in ids):.1f}")
        for t in TYPES:
            print(f"    {t:<13} {rate(seeds, correct, lambda r: r['type'] == t)}")
        # SQL araci yalnizca Agentic'te var, bu yuzden SQL'siz toplam ayrica verilir.
        print(f"  SQL hariç       {rate(seeds, correct, lambda r: r['type'] != 'sql')}")
        print(f"  gereksiz 'yok'  {rate(seeds, abstained, answerable)}   (cevaplanabilir sorularda)")
        flat = [r for v in seeds.values() for r in v.values()]
        print(f"  soru başına {mean(r['tokens'] for r in flat):.0f} token, {mean(r['latency_s'] for r in flat):.2f} sn")
    for (a, x), (b, y) in combinations(scores.items(), 2):
        for seed in sorted(set(x) & set(y)):
            both = set(x[seed]) & set(y[seed])
            only_a = sum(x[seed][i]["correct"] and not y[seed][i]["correct"] for i in both)
            only_b = sum(y[seed][i]["correct"] and not x[seed][i]["correct"] for i in both)
            print(f"\nseed {seed}: yalnızca {a} doğru {only_a}, yalnızca {b} doğru {only_b}, işaret testi p = {sign_test(only_a, only_b):.3f}")
    return scores


def write_details(scores, systems, questions, saved, out):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for name, seeds in scores.items():
            for seed, rows in seeds.items():
                for i, r in rows.items():
                    q, answer = questions[i], systems[name][seed][i]["answer"]
                    reason = "kural" if rule_verdict(answer) else saved[key(q, answer)]["reason"]
                    f.write(json.dumps({"system": name, "seed": seed, "id": i, "type": q["type"], "question": q["question"], "gold": q["answer"],
                                        "answer": answer, "label": r["label"], "correct": r["correct"], "reason": reason}, ensure_ascii=False) + "\n")


# --- Insanla uyum ---

def sample(systems, questions, n, seed=0):
    """Sistem ve soru turune dengeli dagitilmis, tekrarsiz cevaplar. Kuralla puanlananlar girmez: judge'i olcmez, uyumu sisirir."""
    rng, groups, taken = random.Random(seed), defaultdict(list), {}
    for name, seeds in systems.items():
        for runs in seeds.values():
            for run in runs.values():
                if rule_verdict(run["answer"]) is None:
                    q = questions[run["id"]]
                    groups[name, q["type"]].append((key(q, run["answer"]), q, run["answer"].strip()))
    order = sorted(groups)
    for g in order:
        rng.shuffle(groups[g])
    rng.shuffle(order)
    while len(taken) < n and any(groups.values()):
        for g in order:
            while groups[g]:
                k, q, answer = groups[g].pop()
                if k not in taken:
                    taken[k] = (q, answer)
                    break
            if len(taken) == n:
                break
    rows = list(taken.items())
    rng.shuffle(rows)
    return rows


def write_sample(rows, out):
    out = Path(out)
    if out.exists():
        raise SystemExit(f"{out} zaten var, elle yazılan kararlar silinmesin diye üzerine yazılmadı.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["kod", "soru", "dogru_cevap", "sistemin_cevabi", "karar", "not"])
        for k, (q, answer) in rows:
            # Bastaki bosluk: Excel "=" veya "-" ile baslayan cevabi formul sanmasin.
            w.writerow([k, q["question"], q["answer"], " " + answer if answer[:1] in "=+-@" else answer, "", ""])


def read_labels(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        head = f.readline()
        f.seek(0)
        rows = list(csv.DictReader(f, delimiter=";" if head.count(";") >= head.count(",") else ","))
    labels = {}
    for number, r in enumerate(rows, 2):
        label = (r.get("karar") or "").strip().translate(ASCII).lower()
        if label and label not in LABELS:
            raise SystemExit(f"{path}, {number}. satır: karar {', '.join(LABELS)} olmalı, '{r['karar']}' yazılmış")
        if label:
            labels[r["kod"].strip()] = label
    return labels, len(rows)


def kappa(pairs):
    """Cohen's kappa. Iki taraf da tek bir etiket kullandiysa tanimsizdir (None)."""
    n = len(pairs)
    a, b = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    chance = sum(a[label] * b[label] for label in a) / n**2
    return None if chance == 1 else (sum(x == y for x, y in pairs) / n - chance) / (1 - chance)


def agreement(raters, rows):
    """`raters`: {ad: {kod: karar}}. Ana sayi dogru / dogru degil ayrimindaki uyumdur, raporda bu kullanilir."""
    show = lambda pairs: f"%{100 * mean(x == y for x, y in pairs):.1f}, kappa " + ("tanımsız" if kappa(pairs) is None else f"{kappa(pairs):.2f}")
    for (a, x), (b, y) in combinations(raters.items(), 2):
        common = [k for k in x if k in y]
        if not common:
            print(f"\n{a} - {b}: ortak cevap yok")
            continue
        good = lambda k, label: label == "dogru" or (label == "yok" and rows[k]["gold"] == ABSTAIN["ytu"])
        print(f"\n{a} - {b}: {len(common)} ortak cevap")
        print(f"  doğru / doğru değil  {show([(good(k, x[k]), good(k, y[k])) for k in common])}")
        print(f"  üç karar             {show([(x[k], y[k]) for k in common])}")
        for k in common:
            if x[k] != y[k]:
                r = rows[k]
                print(f"  {k} {r['id']}: {a} {x[k]}, {b} {y[k]}\n    soru: {r['question']}\n    doğru: {r['gold']}\n    cevap: {r['answer']}\n    judge: {r['reason']}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["puanla", "rapor", "ornek", "uyum"])
    p.add_argument("files", nargs="+", help="kayıt dosyaları (uyum için elle puanlanmış CSV'ler)")
    p.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    p.add_argument("--verdicts", help="kararların dosyası, varsayılan data/judge/kararlar-<split>.jsonl")
    p.add_argument("--workers", type=int, default=4, help="puanla: aynı anda kaç istek")
    p.add_argument("--details", help="rapor: soru başına kararların yazılacağı JSONL (hata analizi için)")
    p.add_argument("--n", type=int, default=50, help="ornek: kaç cevap")
    p.add_argument("--seed", type=int, default=0, help="ornek: seçimin tohumu")
    p.add_argument("--out", default=str(ROOT / "data/judge/elle.csv"), help="ornek: yazılacak CSV")
    args = p.parse_args()
    path = Path(args.verdicts or ROOT / f"data/judge/kararlar-{args.split}.jsonl")
    saved = {v["key"]: v for v in read_jsonl(path)} if path.exists() else {}

    if args.command == "uyum":
        raters = {"judge": {k: v["verdict"] for k, v in saved.items()}}
        for f in args.files:
            raters[Path(f).stem], total = read_labels(f)
            print(f"{f}: {len(raters[Path(f).stem])}/{total} cevap puanlanmış")
            unknown = raters[Path(f).stem].keys() - saved.keys()
            if unknown:
                raise SystemExit(f"{len(unknown)} cevabın judge kararı {path} içinde yok. --split veya --verdicts doğru mu?")
        agreement(raters, saved)
        return
    questions = load_questions(args.split)
    systems = load_runs(args.files, questions)
    if args.command == "puanla":
        runs = [r for seeds in systems.values() for rows in seeds.values() for r in rows.values()]
        if judge_runs(runs, questions, Judge(), path, args.workers):
            raise SystemExit(1)
    elif args.command == "rapor":
        scores = report(systems, questions, {k: v["verdict"] for k, v in saved.items()})
        if args.details:
            write_details(scores, systems, questions, saved, args.details)
    else:
        rows = sample(systems, questions, args.n, args.seed)
        write_sample(rows, args.out)
        print(f"{len(rows)} cevap -> {args.out}. `karar` sütununa dogru, yanlis veya yok yazın.")


if __name__ == "__main__":
    main()
