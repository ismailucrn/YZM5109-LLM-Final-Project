"""Model indirmeden calisan testler: python -m pytest"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pytest

from rag import search
from rag.data import Chunk
from rag.llm import LLM
from rag.naive import NaiveRAG
from rag.runs import run_questions
from rag.search import DenseRetriever

WORDS = ["staj", "sınav", "diploma"]
CHUNKS = [Chunk(f"c{i}", f"{w} maddesi") for i, w in enumerate(WORDS)]


class FakeEmbedder:
    key, device = "bge-m3", "cpu"

    def passages(self, texts, batch_size=8):
        return np.stack([self.query(t) for t in texts])

    def query(self, text):
        v = np.array([text.count(w) + 0.01 for w in WORDS], dtype=np.float32)
        return v / np.linalg.norm(v)


@pytest.fixture
def server():
    """OpenAI uyumlu sahte sunucu. Gelen istekleri `requests` listesinde tutar."""
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({
                "id": "x", "object": "chat.completion", "created": 0, "model": "m",
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": " Üç gün. "}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 3, "total_tokens": 14},
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    http.url, http.requests = f"http://127.0.0.1:{http.server_port}/v1", requests
    yield http
    http.shutdown()
    http.server_close()


def make_rag(server, seed=0, k=2):
    embedder = FakeEmbedder()
    retriever = DenseRetriever(CHUNKS, embedder.passages([c.text for c in CHUNKS]), embedder)
    return NaiveRAG(retriever, LLM(server.url, "m", seed=seed), k=k)


def test_search_orders_by_similarity(server):
    hits = make_rag(server).retriever.search("sınav ne zaman, staj ne zaman, sınav nerede", k=3)
    assert [h.chunk.id for h in hits] == ["c1", "c0", "c2"]
    assert hits[0].score >= hits[1].score >= hits[2].score


def test_answer_sends_retrieved_chunks_and_records_steps(server):
    run = make_rag(server, seed=2).answer("diploma?")
    sent = server.requests[0]
    assert sent["seed"] == 2 and sent["temperature"] > 0
    assert "[1] diploma maddesi" in sent["messages"][1]["content"]
    assert sent["messages"][1]["content"].endswith("Soru: diploma?")
    assert (run["answer"], run["input_tokens"], run["output_tokens"]) == ("Üç gün.", 11, 3)
    assert [s["type"] for s in run["steps"]] == ["search", "llm"]
    assert run["steps"][0]["hits"][0]["id"] == "c2" and len(run["steps"][0]["hits"]) == 2


def test_runs_resume_and_refuse_other_settings(server, tmp_path):
    questions, out = tmp_path / "q.jsonl", tmp_path / "runs" / "r.jsonl"
    questions.write_text("".join(json.dumps({"id": i, "question": "staj"}) + "\n" for i in "abc"))
    run_questions(make_rag(server), questions, out, limit=2)
    run_questions(make_rag(server), questions, out)
    assert [json.loads(line)["id"] for line in out.read_text().splitlines()] == ["a", "b", "c"]
    assert len(server.requests) == 3
    with pytest.raises(SystemExit):
        run_questions(make_rag(server, seed=1), questions, out)


def test_index_is_rejected_when_corpus_changes(tmp_path, monkeypatch):
    corpus = tmp_path / "chunks.jsonl"
    corpus.write_text(json.dumps({"chunk_id": "x#m1", "metin": "staj"}) + "\n")
    monkeypatch.setitem(search.CORPORA, "ytu", corpus)
    monkeypatch.setattr(search, "INDEX_DIR", tmp_path / "index")
    with pytest.raises(SystemExit):
        search.load_retriever("ytu", "bge-m3", FakeEmbedder())
    search.build_index("ytu", FakeEmbedder())
    assert search.load_retriever("ytu", "bge-m3", FakeEmbedder()).search("staj")[0].chunk.id == "x#m1"
    corpus.write_text(json.dumps({"chunk_id": "x#m1", "metin": "sınav"}) + "\n")
    with pytest.raises(SystemExit):
        search.load_retriever("ytu", "bge-m3", FakeEmbedder())


def test_contextual_index_is_separate_and_leaves_model_text_unchanged(server, tmp_path, monkeypatch):
    plain, contextual = tmp_path / "chunks.jsonl", tmp_path / "contextual.jsonl"
    rows = [{"chunk_id": "x#m1", "metin": "rapor üç günde verilir"}, {"chunk_id": "x#m2", "metin": "staj"}]
    write = lambda path, rows: path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    write(plain, rows)
    write(contextual, [{**rows[0], "baglam": "sınav mazereti"}, {**rows[1], "baglam": "staj süresi"}])
    monkeypatch.setitem(search.CORPORA, "ytu", plain)
    monkeypatch.setitem(search.CONTEXTUAL, "ytu", contextual)
    monkeypatch.setattr(search, "INDEX_DIR", tmp_path / "index")
    search.build_index("ytu", FakeEmbedder())
    with pytest.raises(SystemExit):  # baglamsiz indeks baglamlinin yerine gecmez
        search.load_retriever("ytu", "bge-m3", FakeEmbedder(), contextual=True)
    search.build_index("ytu", FakeEmbedder(), contextual=True)
    before = search.load_retriever("ytu", "bge-m3", FakeEmbedder()).search("sınav")[0]
    after = search.load_retriever("ytu", "bge-m3", FakeEmbedder(), contextual=True)
    hit = after.search("sınav")[0]
    assert hit.chunk.id == "x#m1" and hit.score > before.score
    run = NaiveRAG(after, LLM(server.url, "m"), k=1).answer("sınav")
    assert "mazereti" not in run["steps"][1]["messages"][1]["content"]
    write(plain, rows[:1])
    with pytest.raises(SystemExit):  # veri degisti, baglamlar eski
        search.build_index("ytu", FakeEmbedder(), contextual=True)
