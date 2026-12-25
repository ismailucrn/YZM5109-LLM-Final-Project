from rag.hotpot_eval import f1, normalize, score, sign_test


def test_official_normalization_and_f1():
    assert normalize("The Moscow  Kremlin.") == "moscow kremlin"
    assert f1("Moscow Kremlin", "the Kremlin") == 2 / 3
    assert f1("yes it is", "yes") == 0 and f1("Yes.", "yes") == 1


def test_score_uses_last_retrieval_step():
    q = {"id": "x", "type": "bridge", "answer": "Paris", "supporting_facts": [{"doc_id": "a"}, {"doc_id": "a"}, {"doc_id": "b"}]}
    run = {"answer": "Not in the documents", "input_tokens": 5, "output_tokens": 1, "latency_s": 1, "steps": [
        {"type": "search", "hits": [{"id": "a"}, {"id": "b"}]}, {"type": "rerank", "hits": [{"id": "a"}]}, {"type": "llm"}]}
    s = score(run, q)
    assert s["support"] == .5 and s["abstained"] and not s["em"] and s["tokens"] == 6


def test_sign_test():
    assert sign_test(0, 0) == 1 and round(sign_test(0, 6), 4) == .0312
