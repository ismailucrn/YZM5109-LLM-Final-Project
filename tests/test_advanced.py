"""Advanced RAG testleri. Model indirmez."""
import numpy as np
import pytest

from rag.advanced import AdvancedRAG, split_citations
from rag.data import Chunk
from rag.hybrid import BM25, HybridRetriever, rrf, tokenize
from rag.llm import Completion
from rag.prompts import SYSTEM
from rag.search import DenseRetriever, Hit

CHUNKS = [Chunk("c0", "Staj defteri teslimi"), Chunk("c1", "Sınavların mazereti", context="hastalık raporu"),
          Chunk("c2", "Diploma kaybı"), Chunk("c3", "YZM5109 dersi")]


class FakeEmbedder:
    key, device = "fake", "cpu"

    def query(self, text):  # her sorguda sira c0, c1, c2, c3
        return np.array([1, 0, 0, 0], dtype=np.float32)


class FakeReranker:
    settings = {"model": "fake"}

    def rerank(self, question, hits, k):
        self.seen = question, [h.chunk.id for h in hits]
        return [Hit(h.chunk, 1.0) for h in reversed(hits)][:k]


class FakeLLM:
    settings = {"model": "fake"}

    def __init__(self, *outputs):
        self.outputs, self.calls = list(outputs), []

    def chat(self, messages):
        self.calls.append(messages)
        return Completion(self.outputs.pop(0), 10, 2, 0.1, "stop")


def dense():
    vectors = np.array([[1, 0, 0, 0], [.9, 0, 0, 0], [.8, 0, 0, 0], [.7, 0, 0, 0]], dtype=np.float32)
    return DenseRetriever(CHUNKS, vectors, FakeEmbedder())


def test_tokenize_handles_turkish_and_keeps_course_codes():
    assert tokenize("SINAVLARIN İptali") == tokenize("sınavları iptal") == ["sınav", "iptal"]
    assert tokenize("YZM5109") != tokenize("YZM5108")
    assert tokenize("Internet cafes", "hotpotqa") == ["internet", "cafes"]


def test_bm25_ranks_matches_and_skips_chunks_without_common_words():
    bm25 = BM25([c.index_text for c in CHUNKS])
    assert bm25.search("yzm5109", 4) == [3]
    assert bm25.search("hastalık", 4) == [1]  # baglam da aranir
    assert bm25.search("uzay", 4) == []


def test_rrf_rewards_agreement():
    assert [i for i, _ in rrf([[0, 1, 2], [1, 3]])][0] == 1


def test_hybrid_lifts_lexical_match_above_dense_order():
    assert [h.chunk.id for h in HybridRetriever(dense()).search("YZM5109", 2)] == ["c3", "c0"]


def test_answer_runs_fixed_flow_and_sums_both_calls():
    llm, reranker = FakeLLM("diploma kaybı", "Yenisi verilir. [1]"), FakeReranker()
    run = AdvancedRAG(dense(), reranker, llm, candidates=3, k=2).answer("Diplomam yok?")
    assert [s["type"] for s in run["steps"]] == ["llm", "search", "rerank", "llm"]
    assert run["steps"][1]["queries"] == ["Diplomam yok?", "diploma kaybı"]
    assert reranker.seen[0] == "Diplomam yok?" and len(reranker.seen[1]) == 3
    assert (run["input_tokens"], run["output_tokens"]) == (20, 4)
    assert run["answer"] == "Yenisi verilir." and run["citations"] == [run["steps"][2]["hits"][0]["id"]]
    system, user = llm.calls[1]
    assert system["content"].startswith(SYSTEM["ytu"]) and user["content"].endswith("Soru: Diplomam yok?")
    assert "hastalık raporu" not in user["content"]  # baglam modele gitmez


@pytest.mark.parametrize("rewrite", ["", "uzun " * 41])
def test_unusable_rewrite_falls_back_to_question(rewrite):
    run = AdvancedRAG(dense(), FakeReranker(), FakeLLM(rewrite, "x")).answer("staj")
    assert run["steps"][1]["queries"] == ["staj"]


def test_citations_ignore_unknown_numbers_and_repeats():
    assert split_citations("Üç gün [2], [1, 2] [9].", CHUNKS) == ("Üç gün,.", ["c1", "c0"])
