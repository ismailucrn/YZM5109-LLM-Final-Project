import csv
import json

import pytest

from rag import judge
from rag.judge import agreement, judge_runs, kappa, key, load_runs, parse_verdict, read_labels, report, rule_verdict, sample, sign_test, write_details, write_sample
from rag.prompts import ABSTAIN

NO = ABSTAIN["ytu"]
QUESTIONS = {q["id"]: q for q in [
    {"id": "t1", "type": "tek", "question": "Kaç gün?", "answer": "3 gün.", "split": "dev"},
    {"id": "t2", "type": "tek", "question": "Kaç kredi?", "answer": "9 kredi.", "split": "dev"},
    {"id": "s1", "type": "sql", "question": "Hangi derslik?", "answer": "A1.", "split": "dev"},
    {"id": "y1", "type": "cevaplanamaz", "question": "Kaç priz var?", "answer": NO, "split": "dev"},
]}


class FakeJudge:
    """Cevapta gecen karari dondurur, 'bozuk' gecerse okunamaz."""
    settings = {"model": "sahte"}

    def __init__(self):
        self.asked = []

    def __call__(self, q, answer):
        self.asked.append((q["id"], answer))
        label = next((l for l in judge.LABELS if l in answer), None)
        return (label, "gerekçe") if label else None, answer, (10, 2)


def write_run(path, answers, system="naive", seed=0, **llm):
    settings = {"system": system, "llm": {"model": "m", "seed": seed, **llm}}
    with open(path, "w", encoding="utf-8") as f:
        for i, a in answers.items():
            f.write(json.dumps({"id": i, "settings": settings, "answer": a, "input_tokens": 5, "output_tokens": 5, "latency_s": 1.0}) + "\n")
    return str(path)


def runs_of(systems):
    return [r for seeds in systems.values() for rows in seeds.values() for r in rows.values()]


def verdicts_in(path):
    return {v["key"]: v for v in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def test_parse_verdict():
    assert parse_verdict('```json\n{"gerekce": "Aynı.", "karar": "dogru"}\n```') == ("dogru", "Aynı.")
    assert parse_verdict('<think>{"karar": "dogru"}</think>{"gerekce": "", "karar": "yok"}') == ("yok", "")
    assert parse_verdict('{"karar": "kısmen"}') is None
    assert parse_verdict("doğru") is None
    assert parse_verdict('{"gerekce": "yarım') is None


def test_only_the_exact_sentence_is_decided_by_rule():
    assert rule_verdict(NO) == rule_verdict(" bu bilgi belgelerde yok ") == rule_verdict("") == "yok"
    assert rule_verdict(f"{NO} Ama sanırım 3 gün.") is None


def test_same_answer_is_judged_once_and_failures_are_retried(tmp_path):
    a = write_run(tmp_path / "a", {"t1": "dogru", "t2": "bozuk", "s1": NO, "y1": "yanlis"})
    b = write_run(tmp_path / "b", {"t1": "dogru", "t2": "yanlis", "s1": NO, "y1": NO}, system="agentic")
    runs, out, fake = runs_of(load_runs([a, b], QUESTIONS)), tmp_path / "k.jsonl", FakeJudge()
    assert judge_runs(runs, QUESTIONS, fake, out) == 1
    assert sorted(fake.asked) == [("t1", "dogru"), ("t2", "bozuk"), ("t2", "yanlis"), ("y1", "yanlis")]
    again = FakeJudge()
    judge_runs(runs, QUESTIONS, again, out)
    assert again.asked == [("t2", "bozuk")]
    # dogru cevap duzeltilirse eski karar gecersizdir
    assert key({**QUESTIONS["t1"], "answer": "4 gün."}, "dogru") != key(QUESTIONS["t1"], "dogru")
    again.settings = {"model": "baska"}
    with pytest.raises(SystemExit):
        judge_runs(runs, QUESTIONS, again, out)


def test_report(tmp_path, capsys):
    n0 = write_run(tmp_path / "n0", {"t1": "dogru", "t2": NO, "s1": NO, "y1": NO})
    n1 = write_run(tmp_path / "n1", {"t1": "yanlis", "t2": "dogru", "s1": NO, "y1": NO}, seed=1)
    a0 = write_run(tmp_path / "a0", {"t1": "dogru", "t2": "dogru", "s1": "dogru", "y1": "yanlis"}, system="agentic")
    systems, out = load_runs([n0, n1, a0], QUESTIONS), tmp_path / "k.jsonl"
    with pytest.raises(SystemExit, match="kararı yok"):
        report(systems, QUESTIONS, {})
    judge_runs(runs_of(systems), QUESTIONS, FakeJudge(), out)
    saved = verdicts_in(out)
    capsys.readouterr()
    scores = report(systems, QUESTIONS, {k: v["verdict"] for k, v in saved.items()})
    text = capsys.readouterr().out
    assert "doğruluk        50.0 ± 0.0" in text and "pass^2          25.0" in text
    assert "gereksiz 'yok'  50.0" in text  # iki seed: 2/3 ve 1/3
    assert "yalnızca naive doğru 1, yalnızca agentic doğru 2" in text
    write_details(scores, systems, QUESTIONS, saved, tmp_path / "d.jsonl")
    rows = [json.loads(l) for l in (tmp_path / "d.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 12
    assert {(r["system"], r["label"], r["correct"]) for r in rows if r["id"] == "y1"} == {("naive", "yok", True), ("agentic", "yanlis", False)}


def test_load_runs_rejects_mixed_variants(tmp_path, capsys):
    answers = {i: "dogru" for i in QUESTIONS}
    a, b = write_run(tmp_path / "a", answers), write_run(tmp_path / "b", answers)
    with pytest.raises(SystemExit):
        load_runs([a, b], QUESTIONS)
    assert set(load_runs([a, f"deneme={b}"], QUESTIONS)) == {"naive", "deneme"}
    assert "UYARI" not in capsys.readouterr().out
    load_runs([a, write_run(tmp_path / "c", answers, system="agentic", temperature=0)], QUESTIONS)
    assert "farklı model ayarları" in capsys.readouterr().out


def test_sample_is_blind_and_comes_back_as_labels(tmp_path, capsys):
    a = write_run(tmp_path / "a", {"t1": "dogru", "t2": "=dogru", "s1": NO, "y1": "yanlis"})
    b = write_run(tmp_path / "b", {"t1": "dogru", "t2": "yanlis", "s1": "yok", "y1": NO}, system="agentic")
    systems, out = load_runs([a, b], QUESTIONS), tmp_path / "k.jsonl"
    rows = sample(systems, QUESTIONS, 50)
    assert len(rows) == 5 and rows == sample(systems, QUESTIONS, 50)
    assert len(sample(systems, QUESTIONS, 2)) == 2
    sheet = tmp_path / "elle.csv"
    write_sample(rows, sheet)
    with pytest.raises(SystemExit):
        write_sample(rows, sheet)
    text = sheet.read_text(encoding="utf-8-sig")
    assert "naive" not in text and "agentic" not in text and "; =dogru;" in text

    judge_runs(runs_of(systems), QUESTIONS, FakeJudge(), out)
    saved = verdicts_in(out)
    with open(sheet, encoding="utf-8-sig", newline="") as f:
        filled = list(csv.DictReader(f, delimiter=";"))
    for r in filled:
        r["karar"] = {"dogru": "Doğru", "yanlis": "YANLIŞ", "yok": "yok"}[saved[r["kod"]]["verdict"]]
    filled[0]["karar"] = ""
    with open(sheet, "w", encoding="utf-8", newline="") as f:  # Excel ve Numbers virgulle de kaydedebilir
        w = csv.DictWriter(f, filled[0].keys())
        w.writeheader()
        w.writerows(filled)
    labels, total = read_labels(sheet)
    assert total == 5 and len(labels) == 4
    capsys.readouterr()
    agreement({"judge": {k: v["verdict"] for k, v in saved.items()}, "ismail": labels}, saved)
    assert "%100.0, kappa 1.00" in capsys.readouterr().out


def test_statistics():
    assert kappa([(1, 1), (1, 1), (0, 0), (0, 1)]) == pytest.approx(0.5)
    assert kappa([(1, 1), (1, 1)]) is None
    assert sign_test(0, 0) == 1 and sign_test(9, 0) == pytest.approx(2 / 512)


def test_judge_client_sends_chosen_settings(server, monkeypatch):
    monkeypatch.setenv("RAG_JUDGE_BASE_URL", server.url)
    monkeypatch.setenv("RAG_JUDGE_MODEL", "guclu")
    monkeypatch.setenv("RAG_JUDGE_PARAMS", '{"max_tokens": 9}')
    verdict, text, tokens = judge.Judge()(QUESTIONS["t1"], "Üç gün.")
    assert verdict is None and text == " Üç gün. " and tokens == (11, 3)
    sent = server.requests[0]
    assert sent["model"] == "guclu" and sent["max_tokens"] == 9 and "temperature" not in sent
    assert "naive" not in json.dumps(sent["messages"])
