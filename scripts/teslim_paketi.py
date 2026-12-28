"""Teslim zip'ini hazırlar: rapor, sunum, kod, çıktılar, AI kullanım kaydı ve akran değerlendirmesi. Yüklemez.

    python scripts/teslim_paketi.py

Çıktı: data/teslim/YZM5109_Final_Project.zip. Kod son commit'ten alınır, commit edilmemiş değişiklik girmez.
Zip'te test soruları ve öğrenci numaraları vardır, depoya konmaz.
"""
import io
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "YZM5109_Final_Project"
OUT = ROOT / "data/teslim" / f"{NAME}.zip"
Q4 = ROOT / "data/runs/eren-q4"

README = """# When Is Agency Worth Its Cost?

YZM5109 Large Language Models, final project. Mert Metin, İsmail Uçuran, Yaşar Eren Kahraman.
Repository: https://github.com/ismailucrn/YZM5109-LLM-Final-Project

| Folder or file | Content |
|---|---|
| `report/report.pdf` | Report (IEEE conference template), LaTeX source in `report/source/` |
| `slides.pdf` | Presentation, 28 December 2026 |
| `Peer_Evaluation.docx` | Peer evaluation of the three members |
| `AI_USAGE_LOG.md` | AI usage log of all three members |
| `outputs/` | Result tables as text, and the manual check of 45 test questions |
| `code/` | Code, tests, configuration, data and all run records |
| `code/data/runs/` | One JSONL file per system, dataset and seed: every answer with its steps, tokens and time |
| `code/data/judge/` | Verdicts of the LLM judge |
| `code/data/questions/` | YTÜ-RAG-QA: 200 questions, gold answers, evidence, development/test split |

The documentation inside `code/` is in Turkish. Data that `code/README.md` tells you to obtain separately is already included here.

## Reproduce the tables from the saved answers (no model needed)

Python 3.11 or newer. Run in `code/`. In PowerShell, set `$env:PYTHONPATH="."` and write the file names out, because it does not expand `*` or `{0,1,2}`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=.
python -m pytest tests
python -m rag.judge rapor --split test data/runs/{naive,advanced,agentic}-ytu-test-q4-s{0,1,2}.jsonl
python -m rag.efficiency tablo data/runs/{naive,advanced,agentic}-ytu-test-q4-s{0,1,2}.jsonl
python -m rag.hotpot_eval data/runs/{naive,advanced,agentic}-hotpotqa-q4-s{0,1,2}.jsonl
python -m rag.injection --report data/runs/injection-ytu-q4-s{0,1,2}.jsonl
python -m rag.baglilik rapor --split test data/runs/{naive,advanced,agentic}-ytu-test-q4-s{0,1,2}.jsonl --details data/judge/ayrinti-test-asil.jsonl
python scripts/analiz_wp1.py
python scripts/analiz_wp2.py
```

## Run the systems again

Start the model server with `python scripts/serve_llama.py` (llama.cpp b13712, Qwen2.5-7B-Instruct, q4_k_m), then:

```bash
python scripts/build_index.py hotpotqa
python -m rag.advanced "Mezun oldum, lisans diplomam kaç iş gününde hazırlanır?"
python scripts/run_ytu.py --help
python scripts/run_hotpotqa.py --help
```

The final runs used commit `60a6364`, seeds 0, 1 and 2, temperature 0.7 and top-p 0.8. Model server details are in `code/README.md`.

## Notes

- `agentic-zorunlu-*` is the diagnostic "must search" variant (Table III), not a main result.
- `*-dev-*` and `*-ogrenci-*` are development runs. `code/data/runs/development/` holds earlier trials with older settings. No number in the result tables comes from them.
"""

files: dict[str, bytes] = {}
missing: list[str] = []


def add(target, source, need=""):
    if source.is_file():
        files[target] = source.read_bytes()
    elif need:
        missing.append(f"{source.relative_to(ROOT).as_posix()}: {need}")


def add_dir(target, folder, pattern="*"):
    for f in sorted(folder.glob(pattern)):
        if f.is_file():
            add(f"{target}/{f.name}", f)


archive = subprocess.run(["git", "-c", "core.autocrlf=false", "archive", "--format=zip", "HEAD"], cwd=ROOT, capture_output=True, check=True).stdout
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    for n in z.namelist():
        if not n.endswith(("/", "-report-draft.md")) and not n.startswith("report/"):  # taslakların yerini rapor aldı
            files[f"code/{n}"] = z.read(n)
if subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip():
    print("UYARI: commit edilmemiş değişiklikler zip'e girmedi")

files["README.md"] = README.encode("utf-8")
log = files.get("code/docs/ai-usage-log.md", b"")
files["AI_USAGE_LOG.md"] = log
if not log or b"DRAFT" in log:
    missing.append("docs/ai-usage-log.md: İsmail'in bölümü taslak, onayı gerekiyor")

add("slides.pdf", ROOT / "data/teslim/slides.pdf", "sunum")
add("Peer_Evaluation.docx", ROOT / "data/teslim/Peer_Evaluation_Group.docx", "akran değerlendirmesi")
add("report/report.pdf", ROOT / "data/rapor-taslak.pdf", "rapor PDF'i")
add("report/source/main.tex", ROOT / "report/main.tex", "rapor kaynağı")
add("report/source/numaralar.tex", ROOT / "report/numaralar.tex", "öğrenci numaraları")
add("report/source/run1.jpg", ROOT / "report/run1.jpg", "Eren'in ekran görüntüsü")
add("report/source/run2.png", ROOT / "report/run2.png", "İsmail'in judge ekran görüntüsü, raporda kırmızı TODO duruyor")

for d in ("processed", "hotpotqa", "index/ytu-e5-large", "index/ytu-e5-large-contextual"):
    add_dir(f"code/data/{d}", ROOT / "data" / d)
add("code/data/questions/ytu_rag_qa.jsonl", ROOT / "data/questions/ytu_rag_qa.jsonl", "soru dosyası")
add("code/data/questions/ogrenci_yazim.csv", ROOT / "data/questions/ogrenci_yazim.csv")
add("code/data/SHA256SUMS", ROOT / "data/SHA256SUMS")
add_dir("code/data/runs", Q4)
add_dir("code/data/runs/development", ROOT / "data/runs")
add_dir("code/data/judge", ROOT / "data/judge")
for n, why in {
    "kararlar-test.jsonl": "judge kararları",
    "ayrinti-test-asil.jsonl": "Tablo I'in soru başına kararları, analiz_wp1 ve analiz_hata bunu okur",
    "rapor-test-asil.txt": "Tablo I'in çıktısı",
    "ek-test-asil.txt": "pass3 ve çoğunluk testleri",
    "elle-claude-test-50.csv": "judge denetimindeki 50 etiket",
}.items():
    add(f"code/data/judge/{n}", ROOT / "data/judge" / n, f"İsmail'de: {why}")

for target, source in {
    "efficiency-ytu-test.md": "verimlilik-ytu-test-q4.md",
    "hotpotqa.txt": "hotpotqa-q4-sonuc.txt",
    "hotpotqa-must-search.txt": "hotpotqa-q4-zorunlu-sonuc.txt",
    "injection.txt": "injection-q4-sonuc.txt",
    "analysis-agent-wp2.txt": "analiz-wp2.txt",
    "analysis-wp3.txt": "analiz-q4.txt",
}.items():
    add(f"outputs/{target}", Q4 / source, "sonuç tablosu")
for target, source in {
    "accuracy-judge.txt": "rapor-test-asil.txt",
    "accuracy-pass3-and-tests.txt": "ek-test-asil.txt",
    "accuracy-naive-7-passages.txt": "rapor-test-k7.txt",
    "accuracy-gold-passages.txt": "rapor-test-oracle.txt",
    "accuracy-injection-control.txt": "rapor-test-kontrol.txt",
    "error-sources.txt": "kaynak-test.txt",
}.items():
    add(f"outputs/{target}", ROOT / "data/judge" / source, "sonuç tablosu")
add_dir("outputs/manual_check_45_questions", ROOT / "data/questions", "soru_kontrol_*.md")

OUT.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for n in sorted(files):
        z.writestr(f"{NAME}/{n}", files[n])

print(f"{OUT.relative_to(ROOT).as_posix()}: {len(files)} dosya, {OUT.stat().st_size / 1e6:.1f} MB")
if missing:
    print("\nEKSİK:")
    print("\n".join(f"- {m}" for m in missing))
sys.exit(bool(missing))
