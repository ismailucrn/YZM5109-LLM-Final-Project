import json

import pytest

from rag import baglilik
from rag.baglilik import collect, evidence, judge_runs, parse_claims, quoted, report, verdict
from rag.judge import load_runs
from rag.prompts import ABSTAIN, answer_messages

NO = ABSTAIN["ytu"]
QUESTIONS = {q["id"]: q for q in [
    {"id": "t1", "type": "tek", "question": "Kaç gün?", "answer": "3 gün.", "split": "dev"},
    {"id": "t2", "type": "tek", "question": "Kaç kredi?", "answer": "9 kredi.", "split": "dev"},
    {"id": "y1", "type": "cevaplanamaz", "question": "Kaç priz var?", "answer": NO, "split": "dev"},
]}


class Chunk:
    def __init__(self, text):
        self.text = text


def llm_step(question, *texts):
    return {"type": "llm", "messages": answer_messages("ytu", question, [Chunk(t) for t in texts])}


def tool(name, output, error=None, repeated=False):
    return {"type": "tool", "tool": name, "arguments": "{}", "output": output, "error": error, "repeated": repeated}


def test_evidence_is_what_the_model_saw():
    naive = {"steps": [{"type": "search", "hits": []}, llm_step("Kaç gün?", "Süre üç gündür.\n\nSoru: örnek", "Başka.")]}
    assert evidence(naive) == "[1] Süre üç gündür.\n\nSoru: örnek\n\n[2] Başka."
    advanced = {"steps": [{"type": "llm", "messages": [{"role": "user", "content": "yeniden yaz"}]},
                          {"type": "search", "hits": []}, {"type": "rerank", "hits": []}, llm_step("Kaç gün?", "Seçilen.")]}
    assert evidence(advanced) == "[1] Seçilen."
    agentic = {"tool_calls": 4, "steps": [
        {"type": "llm", "messages": [{"role": "user", "content": "Soru: Kaç gün?"}]}, tool("search_docs", "[1] Belge."), tool("sql_query", "adet\n3"),
        tool("sql_query", "ERROR: bozuk", error="bozuk"), tool("search_docs", "Bu çağrı daha önce yapıldı", repeated=True),
        {"type": "llm", "messages": [{"role": "tool", "content": "adet\n3"}]}]}
    assert evidence(agentic) == "search_docs {}\n[1] Belge.\n\nsql_query {}\nadet\n3"
    assert evidence({"tool_calls": 0, "steps": [agentic["steps"][0]]}) == ""


def test_claims_decide_the_verdict():
    text = '```json\n{"iddialar": [{"iddia": "a", "karar": "var", "alintilar": ["x"]}, {"iddia": "b", "karar": "yok", "alintilar": null}]}\n```'
    claims = parse_claims(text)
    assert [c["karar"] for c in claims] == ["var", "yok"] and claims[1]["alintilar"] == []
    assert verdict(claims) == "bagsiz" and verdict(claims[:1]) == "bagli" and verdict([]) == "yok"
    assert parse_claims('{"iddialar": [{"iddia": "a", "karar": "belki"}]}') is None
    assert parse_claims('{"iddialar": [{"iddia": "a"') is None and parse_claims('{"iddialar": ["a"]}') is None


def test_quotes_are_checked_against_the_documents():
    source = "(1) İtiraz süresi,\nilandan itibaren ÜÇ iş günüdür. IŞIK salonu."
    assert quoted({"alintilar": ["itiraz süresi, ilandan ... üç iş günüdür", "ışık salonu"]}, source)
    assert not quoted({"alintilar": ["itiraz süresi beş iş günüdür"]}, source)
    assert not quoted({"alintilar": []}, source) and not quoted({"alintilar": ["..."]}, source)


class FakeJudge:
    settings = {"model": "sahte"}

    def __init__(self):
        self.asked = []

    def __call__(self, q, answer, documents):
        self.asked.append(q["id"])
        if answer == "bozuk":
            return None, answer, (1, 1)
        claims = [{"iddia": answer, "karar": "var" if answer in documents else "yok", "alintilar": [answer], "gerekce": "", "alinti_belgede": answer in documents}]
        return (verdict(claims), claims), "", (1, 1)


def write_run(path, answers, system="naive", documents="3 gün"):
    with open(path, "w", encoding="utf-8") as f:
        for i, a in answers.items():
            f.write(json.dumps({"id": i, "settings": {"system": system, "llm": {"model": "m", "seed": 0}}, "answer": a,
                                "steps": [llm_step(QUESTIONS[i]["question"], documents)]}) + "\n")
    return str(path)


def test_judge_and_report(tmp_path, capsys):
    a = write_run(tmp_path / "a", {"t1": "3 gün", "t2": "9 kredi", "y1": NO})
    b = write_run(tmp_path / "b", {"t1": "3 gün", "t2": NO, "y1": "bozuk"}, system="agentic", documents="4 gün")
    systems, out, fake = load_runs([a, b], QUESTIONS), tmp_path / "k.jsonl", FakeJudge()
    runs = [r for seeds in systems.values() for rows in seeds.values() for r in rows.values()]
    assert judge_runs(runs, QUESTIONS, fake, out) == 1
    # Ayni cevap baska belgelerle yeniden sorulur, "belgelerde yok" hic sorulmaz.
    assert sorted(fake.asked) == ["t1", "t1", "t2", "y1"]
    saved = {v["key"]: v for v in map(json.loads, out.read_text(encoding="utf-8").splitlines())}
    with pytest.raises(SystemExit, match="kararı yok"):
        collect(systems, QUESTIONS, saved)

    systems = load_runs([a], QUESTIONS)
    details = [{"system": "naive", "seed": 0, "id": i, "answer": r["answer"], "label": "dogru", "correct": True} for i, r in systems["naive"][0].items()]
    capsys.readouterr()
    rows = collect(systems, QUESTIONS, saved, details)
    report(rows, crossed=True)
    text = capsys.readouterr().out
    assert {i: r["label"] for i, r in rows["naive"][0].items()} == {"t1": "bagli", "t2": "bagsiz", "y1": "yok"}
    assert "belgeye bağlı           1/2   50.0" in text and "dayanaksız cevap        33.3" in text
    assert "1  doğru ama belgede yok" in text and "UYARI" not in text
    assert "SQL sonucuyla" not in text
    rows["naive"][0]["t1"]["sql"] = True
    report(rows)
    assert "elle bakın: t1" in capsys.readouterr().out
    abstained = [{**d, "label": "yok"} if d["id"] == "t2" else d for d in details]
    assert collect(systems, QUESTIONS, saved, abstained)["naive"][0]["t2"]["label"] == "yok"
    with pytest.raises(SystemExit, match="doğruluk kararı yok"):
        collect(systems, QUESTIONS, saved, details[1:])


def test_judge_request_has_documents_but_not_the_gold_answer(server, monkeypatch):
    monkeypatch.setenv("RAG_JUDGE_BASE_URL", server.url)
    monkeypatch.setenv("RAG_JUDGE_MODEL", "guclu")
    parsed, text, tokens = baglilik.GroundingJudge()(QUESTIONS["t2"], "On kredi.", "Belge metni")
    assert parsed is None and tokens == (11, 3)
    sent = json.dumps(server.requests[0]["messages"], ensure_ascii=False)
    assert "Belge metni" in sent and "On kredi." in sent and "9 kredi" not in sent
