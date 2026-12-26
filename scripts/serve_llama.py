"""Ortak deneylerin model sunucusu: Qwen2.5-7B-Instruct 4-bit (q4_k_m), llama.cpp. Uc sistem de bununla calisir.

Kullanilan surumler: llama.cpp b13712, Qwen/Qwen2.5-7B-Instruct-GGUF.
llama.cpp'nin kendi varsayilanlari (top_k 40, min_p 0.05) kapalidir: yalnizca kayitlara yazilan ayarlar gecerli olsun.
Onbellek kapali: gecikme olcumu onceki istege bagli olmasin.
GGUF icindeki sohbet sablonu ornek arac cagrisini {{"name": ...}} diye cift parantezle gosterir, model bunu taklit edince cagri okunamaz.
qwen2.5-sablon.jinja ayni sablonun tek parantezli halidir (serve_mlx.py ile ayni duzeltme). Aracsiz isteklerde sablon ayni metni uretir.
llama.cpp varsayilan olarak top_p'yi temperature'dan once uygular, vLLM once temperature uygular. Burada vLLM'in sirasi kullanilir: 4-bit modelde
llama.cpp sirasi <tool_call> yerine anlamsiz bir parca secebiliyor ve cagri metni cevap olarak donuyordu (docs/eren-gunluk.md, 27 Aralik 2026).

Kullanim: python scripts/serve_llama.py --server <llama-server yolu> [--port 8012]
Sonra: export RAG_LLM_BASE_URL=http://localhost:8012/v1 RAG_LLM_MODEL=qwen2.5-7b-instruct-q4_k_m
"""
import argparse
import os
from pathlib import Path

from huggingface_hub import snapshot_download

p = argparse.ArgumentParser()
p.add_argument("--server", required=True)
p.add_argument("--port", default="8012")
args = p.parse_args()
folder = snapshot_download("Qwen/Qwen2.5-7B-Instruct-GGUF", allow_patterns=["qwen2.5-7b-instruct-q4_k_m-*.gguf"], local_files_only=True)
model = Path(folder) / "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf"
template = Path(__file__).with_name("qwen2.5-sablon.jinja")
os.execv(args.server, [args.server, "-m", str(model), "--alias", "qwen2.5-7b-instruct-q4_k_m", "-ngl", "99", "-c", "32768", "-np", "1",
                       "--jinja", "--chat-template-file", str(template), "--no-cache-prompt", "--samplers", "temperature;top_p", "--port", args.port])
