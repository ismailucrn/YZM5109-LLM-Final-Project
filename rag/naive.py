"""Naive RAG: en benzer 5 parcayi getir, tek model cagrisiyla cevapla.

    python -m rag.naive "Final için mazeret sınavı var mı?"
    python -m rag.naive --questions data/hotpotqa/questions.jsonl --corpus hotpotqa --out data/runs/naive-hotpotqa-s0.jsonl
"""
import argparse
import time

from rag.llm import LLM
from rag.prompts import answer_messages
from rag.runs import run_questions
from rag.search import load_retriever


class NaiveRAG:
    name = "naive"

    def __init__(self, retriever, llm, corpus="ytu", k=5, defense="yok"):
        self.retriever, self.llm, self.corpus, self.k, self.defense = retriever, llm, corpus, k, defense

    @property
    def settings(self):
        e = self.retriever.embedder
        return {"system": self.name, "corpus": self.corpus, "k": self.k, "embedding": e.key, "embedding_device": e.device,
                "contextual": self.retriever.contextual,
                "llm": self.llm.settings, **({"defense": self.defense} if self.defense != "yok" else {})}

    def answer(self, question):
        start = time.perf_counter()
        hits = self.retriever.search(question, self.k)
        search_s = time.perf_counter() - start
        messages = answer_messages(self.corpus, question, [h.chunk for h in hits], self.defense)
        out = self.llm.chat(messages)
        return {
            "question": question,
            "answer": out.text,
            "input_tokens": out.input_tokens,
            "output_tokens": out.output_tokens,
            "latency_s": round(time.perf_counter() - start, 4),
            "steps": [
                {"type": "search", "query": question, "latency_s": round(search_s, 4),
                 "hits": [{"id": h.chunk.id, "score": round(h.score, 4)} for h in hits]},
                {"type": "llm", "messages": messages, "output": out.text, "input_tokens": out.input_tokens,
                 "output_tokens": out.output_tokens, "latency_s": round(out.latency_s, 4), "finish_reason": out.finish_reason},
            ],
        }


def main():
    p = argparse.ArgumentParser(description="Naive RAG")
    p.add_argument("question", nargs="?")
    p.add_argument("--corpus", choices=["ytu", "hotpotqa"], default="ytu")
    p.add_argument("--questions", help="id ve question alanları olan JSONL dosyası")
    p.add_argument("--out", help="kayıtların yazılacağı JSONL dosyası")
    p.add_argument("--limit", type=int)
    p.add_argument("--split", choices=["dev", "test"], help="soru dosyasının yalnızca bu bölümü (YTÜ-RAG-QA)")
    p.add_argument("--contextual", action="store_true", help="bağlamlı indekste ara (contextual retrieval)")
    p.add_argument("--k", type=int, default=5, help="modele verilen parça sayısı. Asıl Naive 5'tir, başkası yalnızca ek deney içindir")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()
    if bool(args.question) == bool(args.questions) or bool(args.questions) != bool(args.out):
        p.error("tek bir soru ya da --questions ile --out verin")

    rag = NaiveRAG(load_retriever(args.corpus, contextual=args.contextual), LLM(seed=args.seed), args.corpus, args.k)
    if args.questions:
        run_questions(rag, args.questions, args.out, args.limit, keep=args.split and (lambda q: q["split"] == args.split))
        return
    run = rag.answer(args.question)
    print(run["answer"], "\n\nGetirilen parçalar:")
    for h in run["steps"][0]["hits"]:
        print(f"  {h['score']:.3f}  {h['id']}")
    print(f"\n{run['input_tokens']} + {run['output_tokens']} token, {run['latency_s']:.1f} sn")


if __name__ == "__main__":
    main()
