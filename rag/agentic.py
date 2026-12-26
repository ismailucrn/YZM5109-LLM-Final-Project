"""Agentic RAG: LangGraph'ta ReAct dongusu. Hangi araci ne zaman cagiracagina model karar verir.

Dongu su durumlarda biter: model arac cagirmadan cevap verir ("cevap"), butun cagrilari daha once yaptiklarinin aynisidir ("tekrar"),
arac ciktilari sinira ulasir ("belge-siniri") veya son adima gelinir ("adim-siniri"). Son ucunde model, topladigi bilgiyle
araclar kapaliyken bir kez daha cagrilir. Bir adim bir model cagrisidir: bu son cagri dahil en fazla 8.

    python -m rag.agentic "YZM5109 finali ne zaman?"
    python -m rag.agentic --questions data/questions/ytu_rag_qa.jsonl --split dev --out data/runs/agentic-ytu-s0.jsonl
    python -m rag.agentic --questions data/hotpotqa/questions.jsonl --corpus hotpotqa --out data/runs/agentic-hotpotqa-s0.jsonl
"""
import argparse
import json
import operator
import time
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from rag.llm import LLM
from rag.prompts import LABELS, system_prompt
from rag.runs import run_questions
from rag.search import load_retriever
from rag.tools import GetDate, SearchDocs, SqlQuery, ToolError

# Ortak cevap talimati degismez, yalnizca bu satirlar eklenir.
AGENT = {
    "ytu": (
        "Belgelere araçlarla ulaşırsın, araçların döndürdüğü sonuçlar da belge sayılır. Cevaplamadan önce gereken araçları çağır. "
        "Gerekirse birden çok kez, farklı sorgularla çağırabilirsin. Yeterli bilgiye ulaşınca araç çağırmadan yalnızca cevabı yaz."
    ),
    "hotpotqa": (
        "You reach the documents through tools. Call the tools you need before answering. "
        "You may call them several times with different queries. Once you have enough information, write only the answer without calling a tool."
    ),
}
FINISH = {
    "ytu": "Artık araç çağıramazsın. Yukarıdaki sonuçlara dayanarak soruyu şimdi cevapla.",
    "hotpotqa": "You can no longer call tools. Answer the question now using the results above.",
}
# require_tool: ilk yanitta arac yoksa cevap kabul edilmez, bu mesajla bir kez daha sorulur. Sunucunun tool_choice secenegi
# kullanilmaz: llama.cpp arac cagrisindan once serbest metne izin veriyor, sunucular farkli davraniyor.
NO_TOOL = {
    "ytu": "Henüz hiç araç çağırmadın. Önce en az bir araç çağır, sonra cevapla.",
    "hotpotqa": "You have not called any tool yet. Call at least one tool first, then answer.",
}
ALREADY_CALLED = {"ytu": "Bu çağrı daha önce yapıldı, sonucu yukarıda.", "hotpotqa": "This call was already made, its result is above."}
MAX_TOOL_CHARS = 40_000  # bir sorudaki butun arac ciktilari. Kabaca 16 bin token: sunucuda 32768 baglam yeter


class State(TypedDict):
    messages: Annotated[list, operator.add]
    steps: Annotated[list, operator.add]
    pending: list  # modelin istedigi, henuz calismamis arac cagrilari
    sent: int  # onceki adimlarda kaydedilen mesaj sayisi
    llm_calls: int
    seen: list  # yapilmis cagrilar
    shown: list  # modele gosterilen parca kimlikleri
    tool_chars: int
    stop: str  # bos degilse sonraki model cagrisi sondur
    answer: str


def signature(call):
    """Ayni eylem: ayni arac ve ayni parametreler. Bosluk ve parametre sirasi fark sayilmaz."""
    try:
        args = json.loads(call["arguments"])
    except json.JSONDecodeError:
        args = None
    if not isinstance(args, dict):
        return f"{call['name']} {call['arguments']}", None
    norm = {k: " ".join(v.split()) if isinstance(v, str) else v for k, v in args.items()}
    return f"{call['name']} {json.dumps(norm, sort_keys=True, ensure_ascii=False)}", args


def history_arguments(call):
    """vLLM ve MLX gecmisteki parametreleri JSON nesnesi olarak okur, bozuk metin butun istegi dusurur."""
    return call["arguments"] if signature(call)[1] is not None else json.dumps({"invalid": call["arguments"]}, ensure_ascii=False)


class AgenticRAG:
    name = "agentic"

    def __init__(self, retriever, llm, corpus="ytu", k=5, max_steps=8, defense="yok", tools=None, require_tool=False):
        if max_steps < 2:
            raise ValueError("en az 2 adım gerekir: bir araç çağrısı ve cevap")
        self.retriever, self.llm, self.corpus, self.max_steps, self.defense = retriever, llm, corpus, max_steps, defense
        self.require_tool = require_tool
        # Veritabani ve tarih YTU'ye aittir, HotpotQA'da yalnizca arama vardir.
        if tools is None:
            tools = [SearchDocs(retriever, corpus, k, defense)] + ([SqlQuery(), GetDate()] if corpus == "ytu" else [])
        self.tools = {t.name: t for t in tools}
        self.specs = [t.spec for t in tools]
        self.graph = self._build()

    @property
    def settings(self):
        e = self.retriever.embedder
        return {"system": self.name, "corpus": self.corpus, "max_steps": self.max_steps, "max_tool_chars": MAX_TOOL_CHARS,
                "embedding": e.key, "embedding_device": e.device, "contextual": self.retriever.contextual,
                "tools": {name: t.settings for name, t in self.tools.items()}, "tool_specs": self.specs,
                "agent_prompt": AGENT[self.corpus], "finish_prompt": FINISH[self.corpus], "llm": self.llm.settings,
                **({"no_tool_prompt": NO_TOOL[self.corpus]} if self.require_tool else {}),
                **({"defense": self.defense} if self.defense != "yok" else {})}

    def _build(self):
        g = StateGraph(State)
        g.add_node("model", self._model)
        g.add_node("tools", self._tools)
        g.add_edge(START, "model")
        g.add_conditional_edges("model", lambda s: "tools" if s["pending"] else END if s["stop"] else "model", ["tools", "model", END])
        g.add_edge("tools", "model")
        return g.compile()

    def _model(self, state):
        stop = state["stop"] or ("adim-siniri" if state["llm_calls"] == self.max_steps - 1 else "")
        extra = [{"role": "user", "content": FINISH[self.corpus]}] if stop else []
        messages = state["messages"] + extra
        out = self.llm.chat(messages, None if stop else self.specs)
        # Son cagrida araclar kapalidir: model yine de cagri uretirse calistirilmaz.
        # Kimlikler burada verilir: sunucularin verdigi kimlikler farkli bicimlerdedir ve tekrar edebilir.
        calls = [] if stop else [{**c, "id": f"call_{state['llm_calls']}_{i}"} for i, c in enumerate(out.tool_calls)]
        reply = {"role": "assistant", "content": out.text}
        if calls:
            reply["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"] or "unknown", "arguments": history_arguments(c)}}
                                   for c in calls]
        rejected = self.require_tool and not calls and not stop and state["llm_calls"] == 0
        # `messages` yalnizca bu adimda eklenenlerdir. Modele giden metin, buraya kadarki adimlarin toplamidir.
        step = {"type": "llm", "final": not calls and not rejected, "rejected": rejected, "messages": messages[state["sent"]:], "output": out.text, "tool_calls": calls,
                "input_tokens": out.input_tokens, "output_tokens": out.output_tokens,
                "latency_s": round(out.latency_s, 4), "finish_reason": out.finish_reason}
        follow = [{"role": "user", "content": NO_TOOL[self.corpus]}] if rejected else []
        done = not calls and not rejected
        return {"messages": extra + [reply] + follow, "steps": [step], "pending": calls, "sent": len(messages) + 1,
                "llm_calls": state["llm_calls"] + 1, "stop": (stop or "cevap") if done else "", "answer": out.text if done else ""}

    def _tools(self, state):
        seen, shown, used = list(state["seen"]), list(state["shown"]), state["tool_chars"]
        messages, steps, new = [], [], 0
        for call in state["pending"]:
            key, args = signature(call)
            start = time.perf_counter()
            record, error, repeated = {}, None, key in seen
            if repeated:
                text = ALREADY_CALLED[self.corpus]
            else:
                new += 1
                seen.append(key)
                try:
                    if call["name"] not in self.tools:
                        raise ToolError(f"unknown tool: {call['name']!r}, available: {', '.join(self.tools)}")
                    if args is None:
                        raise ToolError("arguments must be a JSON object")
                    text, record = self.tools[call["name"]](args, shown, max(0, MAX_TOOL_CHARS - used))
                except ToolError as e:
                    error = str(e)
                    text = f"ERROR: {error}"
            used += len(text)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": text})
            steps.append({"type": "tool", "tool": call["name"], "arguments": call["arguments"], "output": text, "error": error,
                          "repeated": repeated, "latency_s": round(time.perf_counter() - start, 4), **record})
        stop = "tekrar" if not new else "belge-siniri" if used >= MAX_TOOL_CHARS * 0.9 else ""
        return {"messages": messages, "steps": steps, "pending": [], "seen": seen, "shown": shown, "tool_chars": used, "stop": stop}

    def answer(self, question):
        start = time.perf_counter()
        first = [{"role": "system", "content": f"{system_prompt(self.corpus, self.defense)} {AGENT[self.corpus]}"},
                 {"role": "user", "content": f"{LABELS[self.corpus][1]}: {question}"}]
        s = self.graph.invoke({"messages": first, "steps": [], "pending": [], "sent": 0, "llm_calls": 0, "seen": [], "shown": [],
                               "tool_chars": 0, "stop": "", "answer": ""}, {"recursion_limit": 2 * self.max_steps + 1})
        llm_steps = [x for x in s["steps"] if x["type"] == "llm"]
        return {
            "question": question,
            "answer": s["answer"],
            "input_tokens": sum(x["input_tokens"] for x in llm_steps),
            "output_tokens": sum(x["output_tokens"] for x in llm_steps),
            "latency_s": round(time.perf_counter() - start, 4),
            "llm_calls": s["llm_calls"],
            "tool_calls": len(s["steps"]) - len(llm_steps),
            "stop_reason": s["stop"],
            "shown_ids": s["shown"],
            "steps": s["steps"],
        }


def main():
    p = argparse.ArgumentParser(description="Agentic RAG")
    p.add_argument("question", nargs="?")
    p.add_argument("--corpus", choices=["ytu", "hotpotqa"], default="ytu")
    p.add_argument("--questions", help="id ve question alanları olan JSONL dosyası")
    p.add_argument("--out", help="kayıtların yazılacağı JSONL dosyası")
    p.add_argument("--limit", type=int)
    p.add_argument("--split", choices=["dev", "test"], help="soru dosyasının yalnızca bu bölümü (YTÜ-RAG-QA)")
    p.add_argument("--contextual", action="store_true", help="bağlamlı indekste ara (contextual retrieval)")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()
    if bool(args.question) == bool(args.questions) or bool(args.questions) != bool(args.out):
        p.error("tek bir soru ya da --questions ile --out verin")

    rag = AgenticRAG(load_retriever(args.corpus, contextual=args.contextual), LLM(seed=args.seed), args.corpus)
    if args.questions:
        run_questions(rag, args.questions, args.out, args.limit, keep=args.split and (lambda q: q["split"] == args.split))
        return
    run = rag.answer(args.question)
    for s in run["steps"]:
        if s["type"] == "tool":
            print(f"> {s['tool']} {s['arguments']}\n{s['output'][:300]}\n")
    print(run["answer"], f"\n\nBitiş: {run['stop_reason']}, {run['llm_calls']} model çağrısı, {run['tool_calls']} araç çağrısı")
    print(f"{run['input_tokens']} + {run['output_tokens']} token, {run['latency_s']:.1f} sn")


if __name__ == "__main__":
    main()
