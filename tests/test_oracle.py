import json

import pytest

from rag.data import Chunk
from rag.llm import LLM
from rag.oracle import Oracle, compare
from rag.runs import run_questions

CHUNKS = [Chunk(i, f"{i} metni") for i in "abc"]
QUESTIONS = [
    {"id": "t1", "type": "tek", "question": "Kaç gün?", "answer": "3", "evidence": ["b", "c"], "split": "dev"},
    {"id": "c1", "type": "cok", "question": "Hangisi?", "answer": "ilki", "evidence": ["c", "a"], "split": "dev"},
    {"id": "t2", "type": "tek", "question": "Kaç kredi?", "answer": "9", "evidence": ["a"], "split": "test"},
]


def test_model_gets_only_the_evidence(server, tmp_path):
    out = tmp_path / "r.jsonl"
    path = tmp_path / "q.jsonl"
    path.write_text("".join(json.dumps(q) + "\n" for q in QUESTIONS))
    run_questions(Oracle(CHUNKS, QUESTIONS, LLM(server.url, "m")), path, out, keep=lambda q: q["split"] == "dev")
    runs = [json.loads(line) for line in out.read_text().splitlines()]
    assert [r["id"] for r in runs] == ["t1", "c1"]
    assert [r["steps"][0]["ids"] for r in runs] == [["b"], ["c", "a"]]  # tek: biri yeter, cok: hepsi
    sent = server.requests[1]["messages"][1]["content"]
    assert "[1] c metni" in sent and "[2] a metni" in sent and "b metni" not in sent


def naive_run(qid, hits, answer="x"):
    return {"id": qid, "answer": answer, "settings": {"llm": {"seed": 0}}, "steps": [{"type": "search", "hits": [{"id": h} for h in hits]}]}


def verdicts(qid, naive, oracle):
    return [{"system": s, "seed": 0, "id": qid, "answer": "x", "correct": c} for s, c in (("naive", naive), ("oracle", oracle))]


@pytest.mark.parametrize("qid, hits, naive, oracle, source", [
    ("t1", ["a"], False, True, "arama"),
    ("t1", ["a", "c"], False, True, "karisma"),
    ("t1", ["b"], False, False, "model"),
    ("c1", ["a", "b"], False, True, "arama"),  # iki kanittan biri eksik
    ("c1", ["a", "b"], False, False, "arama+model"),
    ("c1", ["a"], True, False, None),
])
def test_error_source(qid, hits, naive, oracle, source):
    row, = compare([naive_run(qid, hits)], verdicts(qid, naive, oracle), {q["id"]: q for q in QUESTIONS})
    assert row["source"] == source


def test_missing_or_stale_verdicts_are_refused():
    questions = {q["id"]: q for q in QUESTIONS}
    with pytest.raises(SystemExit):
        compare([naive_run("t1", ["b"])], verdicts("t1", True, True)[:1], questions)
    with pytest.raises(SystemExit):
        compare([naive_run("t1", ["b"], answer="başka")], verdicts("t1", True, True), questions)
