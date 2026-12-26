"""Bir sistemi soru dosyasinda calistirir ve her sorunun butun adimlarini JSONL olarak kaydeder.

Sistemden beklenen: `settings` ve en az question, answer, input_tokens, output_tokens, latency_s, steps donduren `answer(soru)`.
"""
import json
from pathlib import Path

from rag.data import read_jsonl


def shown_ids(run):
    """Modele gercekten gosterilen parcalarin kimlikleri. Uc sistem bunu kayitta farkli yere yazar."""
    if "shown_ids" in run:  # Agentic: butun aramalarda gosterilenler
        return set(run["shown_ids"])
    steps = {s["type"]: s for s in run["steps"]}
    step = steps.get("rerank") or steps.get("search")  # Advanced'de `search` 20 adaydir, modele `rerank` sonucu gider
    if step is None:
        raise ValueError(f"{run.get('id')}: kayıtta modele gösterilen parçalar yok")
    return {h["id"] for h in step["hits"]}


def run_questions(system, questions_path, out_path, limit=None, keep=None):
    """`keep(soru)` verilirse yalnizca onu gecen sorular calisir (or. dev sorulari)."""
    out = Path(out_path)
    done = read_jsonl(out) if out.exists() else []
    if any(r["settings"] != system.settings for r in done):
        raise SystemExit(f"{out} başka ayarlarla üretilmiş. Yeni bir --out dosyası verin.")
    done_ids = {r["id"] for r in done}
    questions = [q for q in read_jsonl(questions_path) if keep is None or keep(q)][:limit]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "a", encoding="utf-8") as f:
        for i, q in enumerate(questions, 1):
            if q["id"] in done_ids:  # yarida kalan calisma kaldigi yerden surer
                continue
            run = {"id": q["id"], "settings": system.settings, **system.answer(q["question"])}
            f.write(json.dumps(run, ensure_ascii=False) + "\n")
            f.flush()
            print(f"{i}/{len(questions)} {q['id']}: {run['answer'][:100]}", flush=True)
