"""Verimlilik raporu: token, sure, adim, arac cagrisi ve GPU bellegi. Cevaplarin dogruluguna bakmaz (o is rag/judge.py'de).

    python -m rag.efficiency tablo data/runs/naive-ytu-s*.jsonl data/runs/advanced-ytu-s*.jsonl data/runs/agentic-ytu-s*.jsonl
    python -m rag.efficiency tablo ... --questions data/questions/ytu_rag_qa.jsonl     # soru turune gore de yazar
    python -m rag.efficiency gpu --out data/runs/gpu-agentic.json -- python -m rag.agentic --questions ... --out ...
    python -m rag.efficiency tablo ... --gpu agentic=data/runs/gpu-agentic.json

Butun sistemler ayni sorularla karsilastirilir: bir dosyada eksik olan soru hepsinden cikarilir. Ilk sistem oranlarin tabanidir.
Ayni sistemin varyantlari `ad=yol` ile ayrilir. Sure yalnizca istekler tek tek ve ayni makinede calistirildiysa karsilastirilabilir.
"""
import argparse
import json
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from statistics import mean, median, stdev

from rag.data import read_jsonl
from rag.judge import load_runs


def measure(run):
    """Bir sorunun maliyeti. Uc sistemin kayitlari da ayni `steps` biciminden okunur."""
    llm = [s for s in run["steps"] if s["type"] == "llm"]
    tools = [s for s in run["steps"] if s["type"] == "tool"]
    # Sabit akista her arama adimi bir aramadir, ajanda search_docs cagrilari. Tekrar edilen veya hatali cagri arama yapmaz.
    searches = [s for s in run["steps"] if s["type"] == "search"] + [s for s in tools if "hits" in s]
    return {
        "tokens": run["input_tokens"] + run["output_tokens"], "input": run["input_tokens"], "output": run["output_tokens"],
        "latency": run["latency_s"], "llm_latency": sum(s["latency_s"] for s in llm),
        "llm_calls": len(llm), "tool_calls": len(tools), "searches": len(searches),
        "sql": sum(s["tool"] == "sql_query" for s in tools), "errors": sum(bool(s.get("error")) for s in tools),
        "longest_prompt": max((s["input_tokens"] for s in llm), default=0),
    }


def percentile(values, p):
    """En yakin sira yontemi: donen deger gercekten olculmus bir degerdir."""
    values = sorted(values)
    return values[max(0, -(-len(values) * p // 100) - 1)]


def spread(seeds, stat, digits):
    """Her seed icin istatistik, sonra seed'ler arasi ortalama ve standart sapma."""
    values = [stat(rows) for rows in seeds]
    return f"{mean(values):.{digits}f}" + (f" ± {stdev(values):.{digits}f}" if len(values) > 1 else "")


def avg(field):
    return lambda rows: mean(r[field] for r in rows)


ROWS = [
    ("Soru başına token", avg("tokens"), 0),
    ("- girdi", avg("input"), 0),
    ("- çıktı", avg("output"), 0),
    ("En uzun tek istek (token)", lambda rows: max(r["longest_prompt"] for r in rows), 0),
    ("Süre, ortalama (sn)", avg("latency"), 2),
    ("Süre, ortanca (sn)", lambda rows: median(r["latency"] for r in rows), 2),
    ("Süre, %95 (sn)", lambda rows: percentile([r["latency"] for r in rows], 95), 2),
    ("- model çağrılarında (sn)", avg("llm_latency"), 2),
    ("Model çağrısı", avg("llm_calls"), 2),
    ("Belge araması", avg("searches"), 2),
    ("Araç çağrısı", avg("tool_calls"), 2),
    ("- SQL", avg("sql"), 2),
    ("- hatalı", avg("errors"), 2),
]


def markdown(header, rows):
    return "\n".join(["| " + " | ".join(r) + " |" for r in (header, ["---"] * len(header), *rows)])


def table(systems, types=None, gpu=None):
    """`systems`: rag.judge.load_runs ciktisi. `types`: {soru kimligi: tur}. `gpu`: {sistem: gpu komutunun kaydi}."""
    names, gpu = list(systems), gpu or {}
    costs = {n: [{i: measure(r) for i, r in runs.items()} for _, runs in sorted(systems[n].items())] for n in names}
    flat = {n: [list(seed.values()) for seed in costs[n]] for n in names}
    rows = [[label, *(spread(flat[n], stat, digits) for n in names)] for label, stat, digits in ROWS]
    for label, field in (("Token oranı", "tokens"), ("Süre oranı", "latency")):
        base = mean(avg(field)(s) for s in flat[names[0]])
        rows.append([f"{label} ({names[0]} = 1)", *(f"{mean(avg(field)(s) for s in flat[n]) / base:.2f}" if base else "-" for n in names)])
    if gpu:
        rows.append(["En yüksek GPU belleği (MiB)", *(str(gpu[n]["peak_mib"]) if n in gpu else "-" for n in names)])
    parts = [markdown(["", *names], rows)]
    if types:
        by_type = []
        for t in dict.fromkeys(types.values()):
            for label, field, digits in (("token", "tokens", 0), ("süre (sn)", "latency", 2), ("model çağrısı", "llm_calls", 2)):
                cells = [[[r for i, r in seed.items() if types.get(i) == t] for seed in costs[n]] for n in names]
                if all(all(c) for c in cells):
                    by_type.append([t, label, *(spread(c, avg(field), digits) for c in cells)])
        parts.append(markdown(["Soru türü", "", *names], by_type))
    stops = {n: Counter(r["stop_reason"] for runs in systems[n].values() for r in runs.values() if "stop_reason" in r) for n in names}
    parts += [f"{n}, bitiş nedenleri: " + ", ".join(f"{k} {v}" for k, v in c.most_common()) for n, c in stops.items() if c]
    return "\n\n".join(parts)


def warnings(systems):
    """Sayilari karsilastirilamaz yapan farklar. Model ayari farkini load_runs yazar."""
    found = []
    seeds = {n: sorted(s) for n, s in systems.items()}
    if len({tuple(s) for s in seeds.values()}) > 1:
        found.append(f"sistemlerin seed'leri farklı: {seeds}")
    devices = {n: sorted({r["settings"].get("embedding_device", "?") for runs in s.values() for r in runs.values()}) for n, s in systems.items()}
    if len({d for v in devices.values() for d in v}) > 1:
        found.append(f"embedding farklı aygıtlarda çalışmış, süreler karşılaştırılamaz: {devices}")
    cut = {n: sum(s.get("finish_reason") == "length" for runs in v.values() for r in runs.values() for s in r["steps"]) for n, v in systems.items()}
    if any(cut.values()):
        found.append(f"max_tokens'ta kesilen model çağrıları: {cut}")
    return found


# --- GPU bellegi ---

def gpu_memory(index=0):
    """(ad, kullanilan MiB, toplam MiB). Butun GPU'yu sayar, cunku model ayri bir sunucu surecindedir."""
    try:
        out = subprocess.run(["nvidia-smi", f"--id={index}", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"nvidia-smi çalışmadı ({e}). GPU belleği yalnızca NVIDIA kartta ölçülebilir.") from e
    name, used, total = (x.strip() for x in out.strip().rsplit(",", 2))
    return name, int(used), int(total)


def record_gpu(command, out, index=0, interval=0.5, read=gpu_memory):
    """Komut calisirken GPU bellegini ornekler. Iki ornek arasindaki kisa sicramalar gorunmez."""
    name, before, total = read(index)
    samples, done, failure = [before], threading.Event(), []

    def poll():
        try:
            while not done.wait(interval):
                samples.append(read(index)[1])
        except SystemExit as e:  # is parcaciginda sessizce kaybolmasin
            failure.append(e)

    thread = threading.Thread(target=poll, daemon=True)
    start = time.perf_counter()
    thread.start()
    try:
        code = subprocess.run([sys.executable if command[0] == "python" else command[0], *command[1:]]).returncode
    finally:
        done.set()
        thread.join()
    if failure:
        raise failure[0]
    if code:
        raise SystemExit(f"Komut {code} koduyla bitti, GPU kaydı yazılmadı.")
    samples.append(read(index)[1])
    record = {"gpu": name, "before_mib": before, "peak_mib": max(samples), "total_mib": total, "samples": len(samples),
              "interval_s": interval, "duration_s": round(time.perf_counter() - start, 1), "command": command}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return record


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    command = []
    if argv[:1] == ["gpu"] and "--" in argv:  # sonrasi olculecek komuttur
        at = argv.index("--")
        argv, command = argv[:at], argv[at + 1:]
    p = argparse.ArgumentParser(description="Verimlilik raporu")
    sub = p.add_subparsers(dest="mode", required=True)
    t = sub.add_parser("tablo", help="kayıtlardan Markdown tablosu")
    t.add_argument("runs", nargs="+", help="kayıt dosyaları, varyantlar için ad=yol")
    t.add_argument("--questions", help="`type` alanı olan soru dosyası: türlere göre de yazar")
    t.add_argument("--gpu", nargs="+", default=[], help="sistem=dosya, `gpu` komutunun kayıtları")
    t.add_argument("--out", help="tablonun yazılacağı .md dosyası")
    g = sub.add_parser("gpu", help="-- sonrasındaki komut çalışırken GPU belleğini ölçer")
    g.add_argument("--out", required=True)
    g.add_argument("--index", type=int, default=0)
    g.add_argument("--interval", type=float, default=0.5)
    args = p.parse_args(argv)
    if args.mode == "gpu":
        if not command:
            p.error("ölçülecek komutu -- işaretinden sonra yazın")
        r = record_gpu(command, args.out, args.index, args.interval)
        print(f"{r['gpu']}: önce {r['before_mib']}, en yüksek {r['peak_mib']} / {r['total_mib']} MiB -> {args.out}")
        return
    ids = [{r["id"] for r in read_jsonl(path.rpartition("=")[2])} for path in args.runs]
    common = set.intersection(*ids)
    if not common:
        raise SystemExit("Dosyalarda ortak soru yok.")
    if any(i != common for i in ids):
        print(f"UYARI: dosyalar aynı soruları içermiyor, yalnızca ortak {len(common)} soru kullanıldı")
    systems = load_runs(args.runs, common)
    for w in warnings(systems):
        print(f"UYARI: {w}")
    gpu = {name: json.loads(Path(path).read_text(encoding="utf-8")) for name, _, path in (x.rpartition("=") for x in args.gpu)}
    if gpu.keys() - systems.keys():
        raise SystemExit(f"--gpu içindeki sistem kayıtlarda yok: {sorted(gpu.keys() - systems.keys())}. Biçim: sistem=dosya, adlar: {list(systems)}")
    types = {q["id"]: q["type"] for q in read_jsonl(args.questions) if q["id"] in common} if args.questions else None
    seeds = sorted({s for v in systems.values() for s in v})
    text = f"{len(common)} soru, seed {', '.join(map(str, seeds))}. Hücreler: seed başına değerin ortalaması ± standart sapması.\n\n{table(systems, types, gpu)}"
    print(f"\n{text}")
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
