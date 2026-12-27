"""YTÜ-RAG-QA'da sistemleri sirayla calistirir. Modeller bir kez yuklenir, istekler ust uste binmez (gecikme olcumu icin).

Kullanim (depo kokunden): python scripts/run_ytu.py --tag q8 [--split dev] [--seeds 0 1 2] [--systems naive advanced agentic agentic-zorunlu]
Cikti: data/runs/<sistem>-ytu-<split>-<tag>-s<seed>.jsonl. Yarida kalirsa ayni komut surer.
agentic-zorunlu: ilk yanitinda arac cagirmayan ajana bir kez daha sorulur (require_tool).
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.advanced import AdvancedRAG
from rag.agentic import AgenticRAG
from rag.data import ROOT, read_jsonl
from rag.hybrid import Reranker
from rag.llm import LLM
from rag.naive import NaiveRAG
from rag.runs import run_questions
from rag.search import load_retriever

SYSTEMS = ["naive", "advanced", "agentic", "agentic-zorunlu"]
p = argparse.ArgumentParser()
p.add_argument("--tag", required=True, help="model sürümünü ayıran kısa ad, ör. q8")
p.add_argument("--questions", default=ROOT / "data/questions/ytu_rag_qa.jsonl")
p.add_argument("--split", choices=["dev", "test"], default="dev")
p.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
p.add_argument("--systems", nargs="+", choices=SYSTEMS, default=SYSTEMS[:3])
args = p.parse_args()
questions = [q for q in read_jsonl(args.questions) if q["split"] == args.split]
retriever, reranker = load_retriever("ytu"), Reranker() if "advanced" in args.systems else None
make = {
    "naive": lambda llm: NaiveRAG(retriever, llm),
    "advanced": lambda llm: AdvancedRAG(retriever, reranker, llm),
    "agentic": lambda llm: AgenticRAG(retriever, llm),
    "agentic-zorunlu": lambda llm: AgenticRAG(retriever, llm, require_tool=True),
}
with tempfile.NamedTemporaryFile("w", suffix=".jsonl", encoding="utf-8") as f:
    f.writelines(json.dumps(q, ensure_ascii=False) + "\n" for q in questions)
    f.flush()
    for seed in args.seeds:
        llm = LLM(seed=seed)
        for name in args.systems:
            print(f"\n{name}, seed {seed}", flush=True)
            run_questions(make[name](llm), f.name, ROOT / f"data/runs/{name}-ytu-{args.split}-{args.tag}-s{seed}.jsonl")
