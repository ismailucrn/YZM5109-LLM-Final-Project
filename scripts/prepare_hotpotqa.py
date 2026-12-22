"""HotpotQA (distractor, validation) icinden tekrarlanabilir 200 soruluk alt kume.

Kullanim: python prepare_hotpotqa.py <validation.parquet> <cikti_klasoru> [--n 200] [--seed 0]
Gereksinim: pyarrow

Orneklem, tur (bridge/comparison) oranini korur. Dev/test ayrimi burada yapilmaz.
"""
import argparse
import html
import json
import random
import re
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


def clean(sentences):
    """Wikipedia'dan kalan etiketleri atar. Cumle sayisi degismez: supporting_facts sirasi korunur."""
    out, in_ref = [], False  # kaynak notu cumle sinirinda bolunmus olabilir
    for s in sentences:
        if in_ref and "</ref>" not in s:
            s = ""
        elif in_ref:
            s, in_ref = s.split("</ref>", 1)[1], False
        s = re.sub(r"<ref[^>]*>.*?</ref>|<rp\s*>.*?</rp>", "", s)
        if "<ref" in s:
            s, in_ref = s[:s.index("<ref")], True
        s = re.sub(r"</?(?:nowiki|ruby|rb|rt|rp)\b[^>]*>", "", s)
        s = re.sub(r"\s+", " ", html.unescape(s))
        out.append(s if s.strip() else "")
    return tuple(out)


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
    for r in sample:
        r["paragraphs"] = [(t, clean(ss)) for t, ss in zip(r["context"]["title"], r["context"]["sentences"])]
        for p in r["paragraphs"]:
            paragraphs[p] = "".join(p[1]).strip()
    doc_ids = {p: f"hp_{i:04d}" for i, p in enumerate(sorted(paragraphs))}

    with open(args.out / "questions.jsonl", "w", encoding="utf-8") as f:
        for r in sample:
            ids = {title: doc_ids[title, sents] for title, sents in r["paragraphs"]}
            sup = r["supporting_facts"]
            f.write(json.dumps({
                "id": r["id"], "question": re.sub(r"\s+", " ", r["question"]).strip(), "answer": r["answer"].strip(),
                "type": r["type"], "level": r["level"],
                "context_ids": [doc_ids[p] for p in r["paragraphs"]],
                "supporting_facts": [
                    {"doc_id": ids[t], "title": t, "sent_id": s} for t, s in zip(sup["title"], sup["sent_id"])
                ],
            }, ensure_ascii=False) + "\n")
    with open(args.out / "corpus.jsonl", "w", encoding="utf-8") as f:
        for p, i in doc_ids.items():
            f.write(json.dumps({"doc_id": i, "title": p[0], "text": paragraphs[p],
                                "sentences": p[1]}, ensure_ascii=False) + "\n")
    print(f"{len(rows)} sorudan {len(sample)} secildi:", dict(Counter(r["type"] for r in sample)),
          f"| {len(paragraphs)} paragraf")


if __name__ == "__main__":
    main()
