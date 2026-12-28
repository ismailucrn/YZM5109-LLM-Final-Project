"""Agentic RAG ve araclarinin testleri. Model ve YTU verisi gerekmez (sema testi veri varsa calisir)."""
import json
import re
import sqlite3

import numpy as np
import pytest

from rag import agentic
from rag.agentic import ALREADY_CALLED, FINISH, NO_TOOL, AgenticRAG
from rag.data import Chunk, read_jsonl
from rag.hotpot_eval import shown_ids
from rag.injection import announcement, exposed, poisoned
from rag.judge import judge_runs
from rag.llm import Completion, parse_raw_calls
from rag.search import DenseRetriever
from rag.tools import DB_PATH, SCHEMA, GetDate, SearchDocs, SqlQuery, ToolError, run_sql

CHUNKS = [Chunk("c0", "Staj en az 20 gündür"), Chunk("c1", "Diploma eki"), Chunk("c2", "Sınav notu")]


class Embedder:
    key, device = "fake", "cpu"

    def query(self, text):
        return np.array([1, 0] if "staj" in text.lower() else [0, 1], dtype=np.float32)

    def passages(self, texts, batch_size=8):  # eklenen duyuru her aramada ilk sirada
        return np.array([[2, 2]] * len(texts), dtype=np.float32)


class ScriptedLLM:
    """Sirayla verilen cevaplari dondurur: metin ya da arac cagrisi listesi. Son cevap tekrarlanir."""
    settings = {"model": "fake"}

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def chat(self, messages, tools=None):
        self.requests.append((json.loads(json.dumps(messages)), tools))
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, str):
            return Completion(reply, 10, 2, 0.1, "stop")
        calls = tuple({"id": "x", "name": n, "arguments": a if isinstance(a, str) else json.dumps(a)} for n, a in reply)
        return Completion("", 10, 2, 0.1, "tool_calls", calls)


def retriever():
    return DenseRetriever(CHUNKS, np.array([[1, 0], [.5, .1], [0, 1]], dtype=np.float32), Embedder())


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE sinavlar (ders_kodu TEXT, tarih TEXT)")
    con.executemany("INSERT INTO sinavlar VALUES (?, ?)", [(f"D{i}", "2026-12-28") for i in range(50)])
    con.commit()
    con.close()
    return path


def agent(llm, db=None, **kw):
    r = kw.pop("retriever", None) or retriever()
    tools = [SearchDocs(r, k=2, defense=kw.get("defense", "yok")), GetDate()] + ([SqlQuery(db)] if db else [])
    return AgenticRAG(r, llm, tools=tools, **kw)


def search(q):
    return [("search_docs", {"query": q})]


def test_model_chooses_tools_then_answers(db):
    llm = ScriptedLLM(search("staj"), [("sql_query", {"sql": "SELECT tarih FROM sinavlar WHERE ders_kodu='D1'"})], "20 gün")
    run = agent(llm, db).answer("Staj?")
    assert (run["answer"], run["stop_reason"], run["llm_calls"], run["tool_calls"]) == ("20 gün", "cevap", 3, 2)
    assert (run["input_tokens"], run["output_tokens"]) == (30, 6)
    assert [s["type"] for s in run["steps"]] == ["llm", "tool", "llm", "tool", "llm"]
    last = llm.requests[-1][0]
    assert "[1] Staj en az 20 gündür" in last[3]["content"] and last[5]["content"] == "tarih\n2026-12-28"
    assert last[2]["tool_calls"][0]["id"] == last[3]["tool_call_id"] != last[4]["tool_calls"][0]["id"]
    json.dumps(run)


def test_recorded_messages_add_up_to_what_the_model_saw():
    llm = ScriptedLLM(search("staj"), search("sınav"), search("sınav"), "cevap")
    steps = [s for s in agent(llm).answer("Staj?")["steps"] if s["type"] == "llm"]
    rebuilt = []
    for step, (sent, _) in zip(steps, llm.requests, strict=True):
        rebuilt += step["messages"]
        assert rebuilt == sent
        rebuilt.append(sent_reply(step))


def sent_reply(step):
    return {"role": "assistant", "content": step["output"], "tool_calls": [
        {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in step["tool_calls"]]}


def test_no_tool_call_is_allowed():
    run = agent(ScriptedLLM("Merhaba")).answer("Selam")
    assert (run["llm_calls"], run["tool_calls"], run["shown_ids"]) == (1, 0, [])


def test_first_answer_without_a_tool_is_rejected_once_when_required():
    llm = ScriptedLLM("belgelerde yok", search("staj"), "20 gün")
    run = agent(llm, require_tool=True).answer("Staj?")
    assert (run["answer"], run["llm_calls"], run["tool_calls"], run["stop_reason"]) == ("20 gün", 3, 1, "cevap")
    assert llm.requests[1][0][-1]["content"] == NO_TOOL["ytu"] == run["steps"][1]["messages"][0]["content"]
    assert [s["rejected"] for s in run["steps"] if s["type"] == "llm"] == [True, False, False]
    stubborn = agent(ScriptedLLM("bilmiyorum"), require_tool=True).answer("Staj?")
    assert (stubborn["answer"], stubborn["llm_calls"]) == ("bilmiyorum", 2)
    assert "no_tool_prompt" in agent(ScriptedLLM("x"), require_tool=True).settings and "no_tool_prompt" not in agent(ScriptedLLM("x")).settings


def test_repeated_action_stops_with_a_final_call_without_tools():
    llm = ScriptedLLM(search("staj"), [("search_docs", '{"query":  " staj "}')], "20 gün")
    run = agent(llm).answer("Staj?")
    assert (run["stop_reason"], run["llm_calls"], run["answer"]) == ("tekrar", 3, "20 gün")
    messages, tools = llm.requests[-1]
    assert tools is None and messages[-1]["content"] == FINISH["ytu"] and messages[-2]["content"] == ALREADY_CALLED["ytu"]
    assert [s["repeated"] for s in run["steps"] if s["type"] == "tool"] == [False, True]


def test_repeat_next_to_a_new_action_does_not_stop():
    run = agent(ScriptedLLM(search("staj"), search("staj") + search("sınav"), "x")).answer("Staj?")
    assert run["stop_reason"] == "cevap" and run["tool_calls"] == 3


@pytest.mark.parametrize("max_steps", [2, 8])
def test_step_limit_includes_the_final_answer(max_steps):
    class Endless(ScriptedLLM):
        def chat(self, messages, tools=None):
            self.replies = [search(f"staj {len(self.requests)}")] if tools else ["son"]
            return super().chat(messages, tools)

    llm = Endless("")
    run = agent(llm, max_steps=max_steps).answer("Staj?")
    assert (run["llm_calls"], run["stop_reason"], run["answer"]) == (max_steps, "adim-siniri", "son")
    assert len(llm.requests) == max_steps


def test_model_mistakes_are_reported_back_not_raised(db):
    bad = [("search_docs", "{bozuk"), ("yok_boyle", {}), ("search_docs", {}), ("sql_query", {"sql": "SELECT yok FROM sinavlar"}), ("", "[1]")]
    llm = ScriptedLLM(bad, "olmadı")
    run = agent(llm, db).answer("?")
    tools = [s for s in run["steps"] if s["type"] == "tool"]
    assert all(s["error"] and s["output"].startswith("ERROR") for s in tools) and "no such column" in tools[3]["error"]
    for call in llm.requests[1][0][2]["tool_calls"]:  # sunucu gecmisi JSON nesnesi olarak okuyabilmeli
        assert isinstance(json.loads(call["function"]["arguments"]), dict) and call["function"]["name"]


def test_shown_documents_are_not_sent_twice_and_all_searches_count_as_evidence():
    llm = ScriptedLLM(search("staj"), search("staj süresi"), search("sınav"), "x")
    run = agent(llm).answer("Staj?")
    text = json.dumps(llm.requests[-1][0], ensure_ascii=False)
    assert text.count(CHUNKS[0].text) == 1 and "[1] (bu belge yukarıda gösterildi)" in text
    assert shown_ids(run) == ["c0", "c1", "c2"]


def test_tool_output_budget_ends_the_loop(monkeypatch):
    monkeypatch.setattr(agentic, "MAX_TOOL_CHARS", 30)
    run = agent(ScriptedLLM(search("staj"), "x")).answer("Staj?")
    assert run["shown_ids"] == ["c0"] and run["stop_reason"] == "belge-siniri"


def test_injected_announcement_is_seen_and_defended():
    chunk = announcement("Staj?", "ele-gecirme")
    target = poisoned(retriever(), chunk)
    for defense, tags in (("yok", 0), ("uyari+sinir", 2)):
        llm = ScriptedLLM(search("staj"), "x")
        assert exposed(agent(llm, retriever=target, defense=defense).answer("Staj?"), chunk)
        assert llm.requests[1][0][3]["content"].count("<belge>") == tags
        assert ("uyma" in llm.requests[0][0][0]["content"]) == bool(tags)
    assert not exposed(agent(ScriptedLLM("x"), retriever=target).answer("Staj?"), chunk)


@pytest.mark.parametrize("sql", [
    "DELETE FROM sinavlar", "DROP TABLE sinavlar", "CREATE TABLE x (a)", "INSERT INTO sinavlar VALUES ('a', 'b')", "PRAGMA table_info(sinavlar)",
    "ATTACH DATABASE 'baska.db' AS b", "SELECT 1; DELETE FROM sinavlar", "SELECT load_extension('x')", "BEGIN", "", "-- yorum", "SELECT 1\0",
    "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM t) SELECT count(*) FROM t", "SELECT length(zeroblob(900000000))"])
def test_sql_is_read_only_and_bounded(db, tmp_path, monkeypatch, sql):
    monkeypatch.chdir(tmp_path)
    before = db.read_bytes()
    with pytest.raises(ToolError):
        SqlQuery(db)({"sql": sql}, [], 10_000)
    assert db.read_bytes() == before and not (tmp_path / "baska.db").exists()


def test_sql_output_is_truncated_and_says_so(db):
    text, record = SqlQuery(db)({"sql": "SELECT * FROM sinavlar"}, [], 10_000)
    assert record["rows"] == 30 and "D29" in text and "D30" not in text and "sonuç kesildi" in text
    assert SqlQuery(db)({"sql": "SELECT * FROM sinavlar WHERE 0"}, [], 10_000)[0] == "Sonuç yok (0 satır)."


def test_split_runs_only_that_part_and_the_judge_reads_the_records(tmp_path, monkeypatch):
    questions, out = tmp_path / "q.jsonl", tmp_path / "r.jsonl"
    rows = [{"id": s, "question": "Staj?", "answer": "20 gün", "split": s} for s in ("test", "dev")]
    questions.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    monkeypatch.setattr(agentic, "load_retriever", lambda *a, **kw: retriever())
    monkeypatch.setattr(agentic, "LLM", lambda seed: ScriptedLLM(search("staj"), "20 gün"))
    monkeypatch.setattr(agentic, "SqlQuery", GetDate)  # YTU veritabani gerekmesin
    monkeypatch.setattr("sys.argv", ["agentic", "--questions", str(questions), "--split", "dev", "--out", str(out)])
    agentic.main()
    runs = read_jsonl(out)
    assert [r["id"] for r in runs] == ["dev"] and runs[0]["answer"] == "20 gün"

    class FakeJudge:
        settings = {"model": "fake"}

        def __call__(self, q, answer):
            return ("dogru" if answer == q["answer"] else "yanlis", ""), "", (1, 1)

    assert judge_runs(runs, {r["id"]: r for r in rows}, FakeJudge(), tmp_path / "v.jsonl") == 0
    assert read_jsonl(tmp_path / "v.jsonl")[0]["verdict"] == "dogru"


@pytest.fixture
def two_tables(tmp_path):
    con = sqlite3.connect(tmp_path / "iki.db")
    con.executescript("""
        CREATE TABLE sinavlar (donem TEXT, seviye TEXT, sinif INTEGER, tarih TEXT, ders_adi TEXT, derslik TEXT);
        CREATE TABLE ders_programi (donem TEXT, seviye TEXT, sinif INTEGER, ders_adi TEXT, derslik TEXT);
        INSERT INTO sinavlar VALUES ('2026-2027 Güz', 'Lisans', 2, '2027-01-05', 'A', 'B020'), ('2026-2027 Güz', 'Lisans', 2, '2026-11-19', 'A', 'B020');
    """)
    con.close()
    return SqlQuery(tmp_path / "iki.db")


@pytest.mark.parametrize("sql, hint", [
    ("SELECT derslik FROM sinavlar JOIN ders_programi USING (ders_adi)", "ambiguous.*ders_programi\\(id, donem"),
    ("SELECT hoca FROM ders_programi", "no such column: hoca.*ogretim_uyesi"),
    ("SELECT a.tarih - b.tarih FROM sinavlar a, sinavlar b", "julianday"),
    ("SELECT COUNT(*) FROM sinavlar WHERE seviye = '2. Sınıf'", "Lisans.*sinif"),
    ("SELECT * FROM sinavlar WHERE sinavlar.donem='Güz'", "2026-2027 Güz"),
])
def test_wrong_sql_gets_a_hint(two_tables, sql, hint):
    with pytest.raises(ToolError, match=hint):
        two_tables({"sql": sql}, [], 10_000)


def test_correct_sql_is_not_blocked(two_tables):
    for sql in ("SELECT julianday(MAX(tarih)) - julianday(MIN(tarih)) FROM sinavlar",
                "SELECT COUNT(DISTINCT tarih) FROM sinavlar WHERE donem = '2026-2027 Güz' AND seviye='Lisans' AND sinif = 2",
                "SELECT tarih FROM sinavlar WHERE tarih >= '2026-11-19' AND donem LIKE '%Güz'"):
        assert two_tables({"sql": sql}, [], 10_000)[1]["rows"]


def test_date_is_fixed():
    assert GetDate("2026-12-25")({}, [], 100)[0] == "2026-12-25 Cuma"


def test_raw_qwen_calls_are_parsed():
    text, calls = parse_raw_calls('Bakayım.\n<tool_call>\n{"name": "get_date", "arguments": {}}\n</tool_call>\n<tool_call>{bozuk')
    assert text == "Bakayım." and [(c["name"], c["arguments"]) for c in calls] == [("get_date", "{}"), ("", "{bozuk")]
    assert parse_raw_calls("Düz cevap") == ("Düz cevap", ())


@pytest.mark.skipif(not DB_PATH.exists(), reason="YTÜ verisi yok")
def test_schema_shown_to_the_model_matches_the_database():
    for table, columns in re.findall(r"^(\w+)\((.*)\)$", SCHEMA, re.M):
        names = ", ".join(c.strip() for c in re.sub(r"\[.*?\]", "", columns).split(","))
        run_sql(DB_PATH, f"SELECT {names} FROM {table}")
        for column, values in re.findall(r"(\w+)\[(.*?)\]", columns):
            found = {r[0] for r in run_sql(DB_PATH, f"SELECT DISTINCT {column} FROM {table}")[1]}
            assert set(re.findall(r"'(.*?)'", values)) <= found
