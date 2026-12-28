"""Mac'te OpenAI uyumlu model sunucusu (mlx_lm.server), duzeltilmis sohbet sablonuyla.

Modelin mlx-community kopyasindaki sablon ornek arac cagrisini {{"name": ...}} diye cift parantezle gosterir. Model bunu taklit eder,
sunucu cagriyi okuyamaz ve Agentic bos cevap alir. Burada ornek tek paranteze cevrilir. Aracsiz isteklerde sablon ayni metni uretir.
Onbellek kapali: gecikme olcumu onceki istege bagli olmasin.

Kullanim: python scripts/serve_mlx.py [--model mlx-community/Qwen2.5-7B-Instruct-8bit] [--port 8011]
"""
import argparse
import json
import os
import sys
from pathlib import Path

from huggingface_hub import snapshot_download

OPEN, CLOSE = r'<tool_call>\n{{\"name\"', r'<args-json-object>}}\n</tool_call>'


def fix_template(template):
    """Zaten duzgunse degistirmez."""
    return template.replace(OPEN, OPEN.replace("{{", "{")).replace(CLOSE, CLOSE.replace("}}", "}"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="mlx-community/Qwen2.5-7B-Instruct-8bit")
    p.add_argument("--port", default="8011")
    args = p.parse_args()
    config = Path(snapshot_download(args.model, local_files_only=True)) / "tokenizer_config.json"
    template = fix_template(json.loads(config.read_text(encoding="utf-8"))["chat_template"])
    server = str(Path(sys.executable).parent / "mlx_lm.server")
    os.execv(server, [server, "--model", args.model, "--port", args.port, "--log-level", "WARNING", "--prompt-cache-size", "0",
                      "--chat-template", template])
