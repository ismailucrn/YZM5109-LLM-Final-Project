"""Verimlilik raporunun testleri. Model, veri ve GPU gerekmez."""
import json

import pytest

from rag import efficiency
from rag.efficiency import main, measure, percentile, record_gpu


def llm(tokens, latency=1.0, **kw):
    return {"type": "llm", "input_tokens": tokens, "output_tokens": 10, "latency_s": latency, "finish_reason": "stop", **kw}


def run(i, system, steps, seed=0, latency=2.0, device="cpu", model="m"):
    calls = [s for s in steps if s["type"] == "llm"]
    return {"id": i, "settings": {"system": system, "embedding_device": device, "llm": {"model": model, "seed": seed}}, "answer": "x",
            "input_tokens": sum(s["input_tokens"] for s in calls), "output_tokens": 10 * len(calls), "latency_s": latency, "steps": steps,
            **({"stop_reason": "cevap"} if system == "agentic" else {})}


SEARCH = {"type": "search", "latency_s": .1, "hits": []}
FIXED = [SEARCH, llm(100)]
AGENT = [llm(100), {"type": "tool", "tool": "search_docs", "latency_s": .1, "error": None, "hits": []},
         {"type": "tool", "tool": "search_docs", "latency_s": 0, "error": None, "repeated": True},
         {"type": "tool", "tool": "sql_query", "latency_s": .1, "error": "no such column"}, llm(300, 2.0)]


@pytest.fixture
def write(tmp_path):
    def save(name, runs):
        path = tmp_path / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in runs), encoding="utf-8")
        return str(path)
    return save


def row(text, label):
    line = next(x for x in text.splitlines() if x.startswith(f"| {label} |"))
    return [c.strip() for c in line.strip("|").split("|")][1:]


def test_costs_are_read_from_both_fixed_and_agentic_steps():
    a, b = measure(run("q", "naive", FIXED)), measure(run("q", "agentic", AGENT))
    assert (a["llm_calls"], a["tool_calls"], a["searches"], a["tokens"]) == (1, 0, 1, 110)
    assert (b["llm_calls"], b["tool_calls"], b["searches"], b["sql"], b["errors"]) == (2, 3, 1, 1, 1)  # tekrar edilen cagri arama degil
    assert (b["tokens"], b["longest_prompt"], b["llm_latency"]) == (420, 300, 3.0)


def test_percentile_is_a_measured_value():
    assert percentile([5, 1, 3], 95) == 5 and percentile(range(1, 101), 95) == 95 and percentile([7], 95) == 7


def test_table_uses_common_questions_seeds_and_ratios(write, capsys):
    naive = [write(f"n{s}", [run("a", "naive", FIXED, s, 1 + s), run("b", "naive", FIXED, s, 1 + s), run("fazla", "naive", [llm(9999)], s, 99)])
             for s in (0, 2)]
    agent = [write(f"g{s}", [run("a", "agentic", AGENT, s, 4), run("b", "agentic", AGENT, s, 4)]) for s in (0, 2)]
    main(["tablo", *naive, *agent])
    out = capsys.readouterr().out
    assert "yalnızca ortak 2 soru" in out and "bitiş nedenleri: cevap 4" in out
    assert row(out, "Soru başına token") == ["110 ± 0", "420 ± 0"]
    assert row(out, "Süre, ortalama (sn)") == ["2.00 ± 1.41", "4.00 ± 0.00"]
    assert row(out, "Token oranı (naive = 1)") == ["1.00", "3.82"] and row(out, "Süre oranı (naive = 1)") == ["1.00", "2.00"]


def test_types_gpu_and_output_file(write, tmp_path, capsys):
    q = write("q", [{"id": "a", "type": "tek"}, {"id": "b", "type": "sql"}])
    n = write("n", [run("a", "naive", FIXED), run("b", "naive", FIXED)])
    g = write("g", [run("a", "agentic", FIXED), run("b", "agentic", AGENT)])
    gpu, out = tmp_path / "gpu.json", tmp_path / "t.md"
    gpu.write_text(json.dumps({"peak_mib": 6000}))
    main(["tablo", n, g, "--questions", q, "--gpu", f"agentic={gpu}", "--out", str(out)])
    text = out.read_text(encoding="utf-8")
    assert row(text, "tek") == ["token", "110", "110"] and row(text, "sql") == ["token", "110", "420"]
    assert row(text, "En yüksek GPU belleği (MiB)") == ["-", "6000"]
    with pytest.raises(SystemExit):
        main(["tablo", n, g, "--gpu", f"advanced={gpu}"])


def test_incomparable_runs_are_flagged(write, capsys):
    cut = [SEARCH, llm(100, finish_reason="length")]
    main(["tablo", write("n", [run("a", "naive", FIXED)]), write("g", [run("a", "agentic", cut, seed=1, device="cuda", model="baska")])])
    out = capsys.readouterr().out
    assert all(w in out for w in ("farklı model ayarlarıyla", "seed'leri farklı", "farklı aygıtlarda", "kesilen"))
    with pytest.raises(SystemExit):
        main(["tablo", write("x", [run("a", "naive", FIXED)]), write("y", [run("z", "agentic", FIXED)])])


def test_gpu_peak_is_sampled_while_the_command_runs(tmp_path):
    values = iter([100, 700])
    out = tmp_path / "gpu.json"
    read = lambda index: ("GPU", next(values, 300), 8000)
    r = record_gpu(["python", "-c", "import time; time.sleep(.5)"], out, interval=.05, read=read)
    assert (r["before_mib"], r["peak_mib"]) == (100, 700) and json.loads(out.read_text(encoding="utf-8")) == r
    out.unlink()
    with pytest.raises(SystemExit):
        record_gpu(["python", "-c", "raise SystemExit(3)"], out, interval=.05, read=read)
    assert not out.exists()


def test_missing_nvidia_smi_is_explained(monkeypatch):
    def missing(*a, **kw):
        raise FileNotFoundError("nvidia-smi")
    monkeypatch.setattr(efficiency.subprocess, "run", missing)
    with pytest.raises(SystemExit, match="NVIDIA"):
        efficiency.gpu_memory()
