"""HotpotQA (distractor, validation) icinden tekrarlanabilir 200 soruluk alt kume.

Kullanim: python prepare_hotpotqa.py <validation.parquet> <cikti_klasoru> [--n 200] [--seed 0]
Gereksinim: pyarrow

Orneklem, tur (bridge/comparison) oranini korur. Dev/test ayrimi burada yapilmaz.
"""
import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq


def stratified_sample(rows, n, seed):
    groups = defaultdict(list)
    for row in rows:
        groups[row["type"]].append(row)
    # En buyuk kalan yontemi: kotalarin toplami tam olarak n olur.
    exact = {t: n * len(g) / len(rows) for t, g in groups.items()}
    quota = {t: int(x) for t, x in exact.items()}
    leftovers = sorted(exact, key=lambda t: (quota[t] - exact[t], t))
    for t in leftovers[: n - sum(quota.values())]:
        quota[t] += 1
    rng = random.Random(seed)
    picked = []
    for t in sorted(groups):
        picked += rng.sample(sorted(groups[t], key=lambda r: r["id"]), quota[t])
    return sorted(picked, key=lambda r: r["id"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parquet", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    rows = pq.read_table(args.parquet).to_pylist()
    sample = stratified_sample(rows, args.n, args.seed)
    args.out.mkdir(parents=True, exist_ok=True)

    paragraphs = {}
    with open(args.out / "questions.jsonl", "w", encoding="utf-8") as f:
        for r in sample:
            ctx, sup = r["context"], r["supporting_facts"]
            for title, sents in zip(ctx["title"], ctx["sentences"]):
                paragraphs.setdefault((title, "".join(sents)), sents)
            f.write(json.dumps({
                "id": r["id"], "question": r["question"], "answer": r["answer"],
                "type": r["type"], "level": r["level"],
                "context_titles": ctx["title"],
                "supporting_facts": [
                    {"title": t, "sent_id": s} for t, s in zip(sup["title"], sup["sent_id"])
                ],
            }, ensure_ascii=False) + "\n")
    with open(args.out / "corpus.jsonl", "w", encoding="utf-8") as f:
        for i, ((title, text), sents) in enumerate(sorted(paragraphs.items())):
            f.write(json.dumps({"doc_id": f"hp_{i:04d}", "title": title, "text": text,
                                "sentences": sents}, ensure_ascii=False) + "\n")
    print(f"{len(rows)} sorudan {len(sample)} secildi:", dict(Counter(r["type"] for r in sample)),
          f"| {len(paragraphs)} paragraf")


if __name__ == "__main__":
    main()
