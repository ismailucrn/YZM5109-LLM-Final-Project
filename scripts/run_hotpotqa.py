"""HotpotQA'da Naive ve Advanced'i sirayla calistirir. Modeller bir kez yuklenir, istekler ust uste binmez (gecikme olcumu icin).

Kullanim (depo kokunden): python scripts/run_hotpotqa.py --tag q8 [--seeds 0 1 2] [--limit 20]
Cikti: data/runs/<sistem>-hotpotqa-<tag>-s<seed>.jsonl. Yarida kalirsa ayni komut surer. Puanlama: python -m rag.hotpot_eval
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.advanced import AdvancedRAG
from rag.data import ROOT
from rag.hybrid import Reranker
from rag.llm import LLM
from rag.naive import NaiveRAG
from rag.runs import run_questions
from rag.search import load_retriever

p = argparse.ArgumentParser()
p.add_argument("--tag", required=True, help="model sürümünü ayıran kısa ad, ör. q8")
p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
p.add_argument("--limit", type=int)
args = p.parse_args()
retriever, reranker = load_retriever("hotpotqa"), Reranker()
for seed in args.seeds:
    llm = LLM(seed=seed)
    for system in (NaiveRAG(retriever, llm, "hotpotqa"), AdvancedRAG(retriever, reranker, llm, "hotpotqa")):
        print(f"\n{system.name}, seed {seed}", flush=True)
        run_questions(system, ROOT / "data/hotpotqa/questions.jsonl", ROOT / f"data/runs/{system.name}-hotpotqa-{args.tag}-s{seed}.jsonl", args.limit)
