"""Ortak deneylerin model sunucusu: Qwen2.5-7B-Instruct 4-bit (q4_k_m), llama.cpp. Uc sistem de bununla calisir.

Kullanilan surumler: llama.cpp b13712, Qwen/Qwen2.5-7B-Instruct-GGUF.
llama.cpp'nin kendi varsayilanlari (top_k 40, min_p 0.05) kapatilir: yalnizca kayitlara yazilan ayarlar gecerli olsun.
Onbellek kapali: gecikme olcumu onceki istege bagli olmasin.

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
os.execv(args.server, [args.server, "-m", str(model), "--alias", "qwen2.5-7b-instruct-q4_k_m", "-ngl", "99", "-c", "32768", "-np", "1",
                       "--jinja", "--no-cache-prompt", "--top-k", "0", "--min-p", "0", "--port", args.port])
