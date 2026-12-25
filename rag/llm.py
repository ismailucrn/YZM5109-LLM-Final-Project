"""Model istemcisi. OpenAI uyumlu her sunucuyla calisir (vLLM, Ollama, llama.cpp).

Sunucu ortam degiskenleriyle secilir, kod degismez:
    RAG_LLM_BASE_URL  varsayilan http://localhost:8000/v1 (vLLM)
    RAG_LLM_MODEL     varsayilan Qwen/Qwen2.5-7B-Instruct
    RAG_LLM_API_KEY   sunucu istiyorsa
"""
import os
import time
from dataclasses import dataclass

from openai import OpenAI


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    finish_reason: str  # "length" ise cevap max_tokens'ta kesilmistir


class LLM:
    def __init__(self, base_url=None, model=None, temperature=0.7, top_p=0.8, max_tokens=512, seed=0):
        self.base_url = base_url or os.environ.get("RAG_LLM_BASE_URL", "http://localhost:8000/v1")
        self.model = model or os.environ.get("RAG_LLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")
        self.params = {"temperature": temperature, "top_p": top_p, "max_tokens": max_tokens, "seed": seed}
        # Sessiz yeniden deneme yok: gecikme olcumunu bozar.
        self.client = OpenAI(base_url=self.base_url, api_key=os.environ.get("RAG_LLM_API_KEY", "yok"), max_retries=0)

    @property
    def settings(self):
        return {"model": self.model, **self.params}

    def chat(self, messages):
        start = time.perf_counter()
        r = self.client.chat.completions.create(model=self.model, messages=messages, **self.params)
        latency = time.perf_counter() - start
        choice = r.choices[0]
        return Completion((choice.message.content or "").strip(), r.usage.prompt_tokens, r.usage.completion_tokens,
                          latency, choice.finish_reason)
