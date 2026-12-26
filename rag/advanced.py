"""Advanced RAG: sorguyu yeniden yaz, asil soru ve yeni sorguyla BM25 + dense aramada 20 parca getir, cross-encoder ile 3'e indir, kaynakli cevapla.

Akis kodda sabittir: her soruda ayni adimlar ayni sirayla, iki model cagrisi.

    python -m rag.advanced "Final için mazeret sınavı var mı?"
    python -m rag.advanced --questions data/hotpotqa/questions.jsonl --corpus hotpotqa --out data/runs/advanced-hotpotqa-s0.jsonl
"""
import argparse
import re
import time

from rag.hybrid import HybridRetriever, Reranker
from rag.llm import LLM
from rag.prompts import answer_messages
from rag.runs import run_questions
from rag.search import load_retriever

REWRITE = {
    "ytu": (
        "Kullanıcının sorusunu, Yıldız Teknik Üniversitesi yönetmelik ve belgelerinde arama yapmak için kısa bir arama sorgusuna çevir. "
        "Günlük ifadeler yerine resmî belgelerde geçebilecek terimleri kullan. Ders kodlarını, adları ve sayıları aynen koru. "
        "Soruyu cevaplama, yeni bilgi ekleme. Yalnızca sorguyu yaz, en fazla 15 kelime.\n\n"
        "Örnek soru: Okulu bir dönem dondurmak istiyorum, ne yapmam lazım?\nÖrnek sorgu: kayıt dondurma başvurusu koşulları"
    ),
    "hotpotqa": (
        "Rewrite the user's question as one short search query for finding the relevant Wikipedia paragraphs. "
        "Keep all names, titles, dates and numbers exactly. Do not answer the question or add new facts. "
        "Write only the query, at most 15 words.\n\n"
        "Example question: Which university did the author of The Hobbit teach at?\nExample query: The Hobbit author university professor"
    ),
}
MAX_QUERY_WORDS = 40  # daha uzunu sorgu degil, aciklama veya tekrar dongusudur: yalnizca asil soru aranir
# Ortak cevap talimati degismez, yalnizca bu satir eklenir.
CITE = {
    "ytu": "Önce cevabı yaz, sonra dayandığın belgelerin numarasını köşeli parantezle ekle. Örnek: Başvuru süresi beş iş günüdür. [2]",
    "hotpotqa": "Write the answer first, then the numbers of the documents you used in square brackets. Example: Oxford University [2]",
}
CITATION = re.compile(r"\s*\[(\d+(?:\s*,\s*\d+)*)\]")


def split_citations(text, chunks):
    """Cevabi kaynak isaretlerinden ayirir: puanlama uc sistemde ayni bicimde metin gorsun."""
    numbers = [int(n) for group in CITATION.findall(text) for n in group.split(",")]
    ids = [chunks[n - 1].id for n in dict.fromkeys(numbers) if 1 <= n <= len(chunks)]
    return CITATION.sub("", text).strip(), ids


class AdvancedRAG:
    name = "advanced"

    def __init__(self, retriever, reranker, llm, corpus="ytu", candidates=20, k=3, defense="yok"):
        self.hybrid = HybridRetriever(retriever, corpus)
        self.retriever, self.reranker, self.llm, self.corpus = retriever, reranker, llm, corpus
        self.candidates, self.k, self.defense = candidates, k, defense

    @property
    def settings(self):
        e = self.retriever.embedder
        return {"system": self.name, "corpus": self.corpus, "k": self.k, "candidates": self.candidates,
                "embedding": e.key, "embedding_device": e.device, "contextual": self.retriever.contextual,
                "hybrid": self.hybrid.settings, "reranker": self.reranker.settings,
                "rewrite_prompt": REWRITE[self.corpus], "max_query_words": MAX_QUERY_WORDS, "cite_prompt": CITE[self.corpus], "llm": self.llm.settings,
                **({"defense": self.defense} if self.defense != "yok" else {})}

    def _chat(self, purpose, messages):
        out = self.llm.chat(messages)
        return out, {"type": "llm", "purpose": purpose, "messages": messages, "output": out.text,
                     "input_tokens": out.input_tokens, "output_tokens": out.output_tokens,
                     "latency_s": round(out.latency_s, 4), "finish_reason": out.finish_reason}

    def answer(self, question):
        start = time.perf_counter()
        rewrite, rewrite_step = self._chat("rewrite", [
            {"role": "system", "content": REWRITE[self.corpus]}, {"role": "user", "content": question}])
        query = " ".join(rewrite.text.split())
        if not query or len(query.split()) > MAX_QUERY_WORDS:
            query = question
        queries = list(dict.fromkeys([question, query]))

        t = time.perf_counter()
        found = self.hybrid.search(queries, self.candidates)
        search_s, t = time.perf_counter() - t, time.perf_counter()
        # Siralama asil soruya gore yapilir.
        hits = self.reranker.rerank(question, found, self.k)
        rerank_s = time.perf_counter() - t

        chunks = [h.chunk for h in hits]
        messages = answer_messages(self.corpus, question, chunks, self.defense)
        messages[0]["content"] += " " + CITE[self.corpus]
        out, answer_step = self._chat("answer", messages)
        answer, citations = split_citations(out.text, chunks)
        listed = lambda hs: [{"id": h.chunk.id, "score": round(h.score, 4)} for h in hs]
        return {
            "question": question,
            "answer": answer,
            "citations": citations,
            "input_tokens": rewrite.input_tokens + out.input_tokens,
            "output_tokens": rewrite.output_tokens + out.output_tokens,
            "latency_s": round(time.perf_counter() - start, 4),
            "steps": [
                rewrite_step,
                {"type": "search", "queries": queries, "latency_s": round(search_s, 4), "hits": listed(found)},
                {"type": "rerank", "query": question, "latency_s": round(rerank_s, 4), "hits": listed(hits)},
                answer_step,
            ],
        }


def main():
    p = argparse.ArgumentParser(description="Advanced RAG")
    p.add_argument("question", nargs="?")
    p.add_argument("--corpus", choices=["ytu", "hotpotqa"], default="ytu")
    p.add_argument("--questions", help="id ve question alanları olan JSONL dosyası")
    p.add_argument("--out", help="kayıtların yazılacağı JSONL dosyası")
    p.add_argument("--limit", type=int)
    p.add_argument("--split", choices=["dev", "test"], help="soru dosyasının yalnızca bu bölümü (YTÜ-RAG-QA)")
    p.add_argument("--contextual", action="store_true", help="bağlamlı indekste ara (contextual retrieval)")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()
    if bool(args.question) == bool(args.questions) or bool(args.questions) != bool(args.out):
        p.error("tek bir soru ya da --questions ile --out verin")

    retriever = load_retriever(args.corpus, contextual=args.contextual)
    rag = AdvancedRAG(retriever, Reranker(), LLM(seed=args.seed), args.corpus)
    if args.questions:
        run_questions(rag, args.questions, args.out, args.limit, keep=args.split and (lambda q: q["split"] == args.split))
        return
    run = rag.answer(args.question)
    print(run["answer"], "\n\nArama sorgusu:", run["steps"][1]["queries"][-1], "\nSeçilen parçalar:")
    for h in run["steps"][2]["hits"]:
        print(f"  {h['score']:.3f}  {h['id']}{'  (kaynak)' if h['id'] in run['citations'] else ''}")
    print(f"\n{run['input_tokens']} + {run['output_tokens']} token, {run['latency_s']:.1f} sn")


if __name__ == "__main__":
    main()
