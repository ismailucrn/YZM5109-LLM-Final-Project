"""Uc sistemin ortak cevap talimati. Degisiklikler yalnizca dev sorulariyla denenmelidir."""

ABSTAIN = {"ytu": "Bu bilgi belgelerde yok.", "hotpotqa": "Not in the documents."}

SYSTEM = {
    "ytu": (
        "Yıldız Teknik Üniversitesi belgelerine dayanarak soru cevaplayan bir asistansın. "
        "Yalnızca verilen belgelerdeki bilgiyi kullan. Türkçe, kısa ve doğrudan cevap ver. "
        f"Cevap belgelerde yoksa yalnızca şunu yaz: {ABSTAIN['ytu']}"
    ),
    "hotpotqa": (
        "You answer questions using only the given documents. "
        "Reply with the shortest possible answer: a name, a date, a number, yes or no. "
        f"If the answer is not in the documents, write only: {ABSTAIN['hotpotqa']}"
    ),
}
LABELS = {"ytu": ("Belgeler", "Soru"), "hotpotqa": ("Documents", "Question")}


def answer_messages(corpus, question, chunks):
    documents, label = LABELS[corpus]
    context = "\n\n".join(f"[{i}] {c.text}" for i, c in enumerate(chunks, 1))
    return [
        {"role": "system", "content": SYSTEM[corpus]},
        {"role": "user", "content": f"{documents}:\n\n{context}\n\n{label}: {question}"},
    ]
