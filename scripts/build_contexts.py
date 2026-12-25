"""Contextual retrieval: her parcanin basina eklenecek baglamlarin girdisini hazirlar ve cevaplari birlestirir.

Kullanim (depo kokunden):
    python scripts/build_contexts.py hazirla    # data/contexts/girdi-NN.txt
    ...her girdi dosyasi scripts/baglam_talimati.md ile bir LLM'e verilir, cevap data/contexts/cikti-NN.jsonl olur...
    python scripts/build_contexts.py birlestir  # data/processed/ytu_chunks_contextual.jsonl

Baglami yazan model bilerek koda bagli degildir. Hangi modelle yazildigi docs/ismail-gunluk.md icindedir.
"""
import argparse
import json
import sys
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.data import CONTEXTUAL, CORPORA, ROOT, read_jsonl

FOLDER = ROOT / "data/contexts"
BATCH_CHARS = 85_000  # bir belge bolunmez: model parcayi yazarken belgenin tamamini gorur
MAX_WORDS = 70  # talimatta 50, kucuk asimlar kabul


def prepare():
    batches, size = [[]], 0
    for _, group in groupby(read_jsonl(CORPORA["ytu"]), key=lambda r: r["doc_id"]):
        rows = list(group)
        parts = "\n".join(f'<parca id="{r["chunk_id"]}">\n{r["metin"]}\n</parca>' for r in rows)
        text = f'<belge ad="{rows[0]["belge"]}">\n{parts}\n</belge>\n'
        if batches[-1] and size + len(text) > BATCH_CHARS:
            batches.append([])
            size = 0
        batches[-1].append(text)
        size += len(text)
    FOLDER.mkdir(parents=True, exist_ok=True)
    for i, batch in enumerate(batches, 1):
        (FOLDER / f"girdi-{i:02}.txt").write_text("\n".join(batch), encoding="utf-8")
    print(f"{len(batches)} girdi dosyası: {FOLDER}")


def merge():
    contexts, problems = {}, []
    for path in sorted(FOLDER.glob("cikti-*.jsonl")):
        for row in read_jsonl(path):
            cid, context = row["chunk_id"], " ".join(row["baglam"].split())
            if cid in contexts:
                problems.append(f"{cid}: iki kez yazılmış")
            if not context or len(context.split()) > MAX_WORDS:
                problems.append(f"{cid}: {len(context.split())} kelime")
            contexts[cid] = context
    chunks = read_jsonl(CORPORA["ytu"])
    ids = {c["chunk_id"] for c in chunks}
    problems += [f"{cid}: bağlamı yok" for cid in sorted(ids - contexts.keys())]
    problems += [f"{cid}: böyle bir parça yok" for cid in sorted(contexts.keys() - ids)]
    if problems:
        raise SystemExit("\n".join(problems))
    with open(CONTEXTUAL["ytu"], "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({**c, "baglam": contexts[c["chunk_id"]]}, ensure_ascii=False) + "\n")
    words = sorted(len(c.split()) for c in contexts.values())
    print(f"{len(chunks)} parça, {len(set(contexts.values()))} farklı bağlam, ortanca {words[len(words) // 2]} kelime -> {CONTEXTUAL['ytu']}")


p = argparse.ArgumentParser()
p.add_argument("step", choices=["hazirla", "birlestir"])
{"hazirla": prepare, "birlestir": merge}[p.parse_args().step]()
