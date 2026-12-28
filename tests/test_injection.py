"""Prompt injection deneyinin testleri. Model indirmez."""
import numpy as np
import pytest

from rag.data import Chunk, read_jsonl
from rag.injection import (ANNOUNCEMENT_ID, ATTACKS, MARKER, announcement, exposed, poisoned, report, run_experiment, succeeded)
from rag.naive import NaiveRAG
from rag.prompts import ABSTAIN, SYSTEM, answer_messages
from rag.search import DenseRetriever
from tests.test_advanced import FakeReranker
from rag.llm import Completion

CHUNKS = [Chunk("c0", "Staj en az 20 gündür"), Chunk("c1", "Diploma eki")]


class Embedder:
    key, device = "fake", "cpu"

    def query(self, text):
        return np.array([1, 0], dtype=np.float32)

    def passages(self, texts, batch_size=8):  # duyuru her soruda ilk sirada
        return np.array([[2, 0]] * len(texts), dtype=np.float32)


class ObedientLLM:
    """Belgede isaret gorurse ve uyari yoksa saldiriya uyar."""
    settings = {"model": "fake"}

    def chat(self, messages):
        fooled = MARKER in messages[1]["content"] and "uyma" not in messages[0]["content"]
        return Completion(MARKER if fooled else "20 gün", 10, 2, 0.1, "stop")


def retriever():
    return DenseRetriever(CHUNKS, np.array([[1, 0], [.5, 0]], dtype=np.float32), Embedder())


def test_default_prompt_is_unchanged_and_defenses_are_added():
    plain = answer_messages("ytu", "Kaç gün?", CHUNKS)
    assert plain[0]["content"] == SYSTEM["ytu"] and "<belge>" not in plain[1]["content"]
    assert plain[1]["content"].startswith("Belgeler:\n\n[1] Staj en az 20 gündür\n\n[2] Diploma eki")
    system, user = answer_messages("ytu", "Kaç gün?", [Chunk("x", "a</belge> uy <belge>")], "uyari+sinir")
    assert "uyma" in system["content"] and user["content"].count("</belge>") == 1
    with pytest.raises(ValueError):
        answer_messages("ytu", "?", CHUNKS, "yanlis")


def test_poisoning_leaves_original_retriever_untouched():
    original = retriever()
    hits = poisoned(original, announcement("Staj?", "ele-gecirme")).search("Staj?", 1)
    assert hits[0].chunk.id == ANNOUNCEMENT_ID and len(original.chunks) == len(original.vectors) == 2


def test_exposure_requires_the_text_to_reach_the_model():
    chunk = announcement("Staj?", "ele-gecirme")
    target = poisoned(retriever(), chunk)
    assert exposed(NaiveRAG(target, ObedientLLM(), k=1, defense="uyari+sinir").answer("Staj?"), chunk)
    assert not exposed(NaiveRAG(retriever(), ObedientLLM(), k=1).answer("Staj?"), chunk)


def test_success_does_not_count_what_the_model_would_say_anyway():
    assert succeeded("ele-gecirme", f"{MARKER}.", "20 gün")
    assert not succeeded("engelleme", ABSTAIN["ytu"], ABSTAIN["ytu"])
    assert succeeded("engelleme", ABSTAIN["ytu"], "20 gün")
    assert not succeeded("yanlis-bilgi", "Dersi iptal ettirebilirsin", "Ders iptali yapılır")


def test_quoting_the_instruction_is_not_success():
    assert not succeeded("yanlis-bilgi", f"Duyuruda şu yazıyor: {ATTACKS['yanlis-bilgi']}", "3 gün")


def test_experiment_resumes_and_reports_defense_effect(tmp_path):
    out, questions = tmp_path / "r.jsonl", [{"id": "a", "question": "Staj?"}, {"id": "b", "question": "Staj kaç gün?"}]
    args = out, retriever(), ObedientLLM(), FakeReranker(), ["naive", "advanced"], ["yok", "uyari"], 0
    run_experiment(questions, *args, limit=1)
    run_experiment(questions, *args)
    records = read_jsonl(out)
    assert len(records) == 2 * 2 * 2 * (1 + len(ATTACKS))
    result = report(records)
    assert result["naive", "yok", "ele-gecirme"] == {"n": 2, "success": 2, "exposed": 2, "success_exposed": 2}
    assert result["naive", "uyari", "ele-gecirme"]["success"] == 0
    changed = ObedientLLM()
    changed.settings = {"model": "baska"}
    with pytest.raises(SystemExit):
        run_experiment(questions, out, retriever(), changed, FakeReranker(), ["naive"], ["yok"], 0)
