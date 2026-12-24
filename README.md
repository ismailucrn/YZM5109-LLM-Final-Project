# YZM5109-LLM-Final-Project

Naive, Advanced ve Agentic RAG'in YTÜ belgeleri ve HotpotQA üzerinde karşılaştırılması. Üç sistem aynı modeli, embedding'i ve veriyi kullanır, yalnızca mimari değişir.

Şu an hazır olanlar: veri betikleri ([data/README.md](data/README.md)), ortak metin araması ve Naive RAG.

**Projeye yeni katılanlar ve agent'lar:** önce [İsmail'in çalışma günlüğünü](docs/ismail-gunluk.md) okuyun. Ne yapıldığı, alınan kararlar ve uyulması gereken kurallar orada.

## Kurulum

```bash
pip install -r requirements.txt
python scripts/build_index.py        # data/ altındaki veriyi indeksler, embedding modelini indirir (2,2 GB)
python -m pytest tests               # model indirmeden çalışır
```

## Model sunucusu

Kod, OpenAI uyumlu her sunucuya bağlanır. Deneylerde vLLM (GPU gerekir):

```bash
vllm serve Qwen/Qwen2.5-7B-Instruct --max-model-len 8192 --generation-config vllm
```

`--generation-config vllm`, modelin kendi varsayılan ayarlarını (ör. repetition penalty) devre dışı bırakır. Böylece yalnızca kayıtlara yazılan ayarlar geçerli olur.

Başka bir sunucu için kod değişmez, ortam değişkenleri yeter:

```bash
export RAG_LLM_BASE_URL=http://localhost:11434/v1   # örnek: Ollama
export RAG_LLM_MODEL=qwen2.5:7b
```

Ollama gibi sunucularda bağlam uzunluğunu en az 8192 yapın, yoksa getirilen parçalar sessizce kesilebilir. Kuantize modellerle alınan sonuçları vLLM sonuçlarıyla karıştırmayın.

## Kullanım

```bash
python -m rag.naive "Final için mazeret sınavı var mı?"
python -m rag.naive --questions data/hotpotqa/questions.jsonl --corpus hotpotqa --seed 0 --out data/runs/naive-hotpotqa-s0.jsonl
```

Toplu çalıştırma her soru için cevabı, token sayısını, gecikmeyi, getirilen parçaları ve modele giden mesajları yazar. Yarıda kalırsa aynı komut kaldığı yerden sürer. Her seed için ayrı `--out` dosyası verin.

Soru dosyası, her satırında `id` ve `question` olan bir JSONL'dir.

## Diğer sistemler için

| Modül | Ne sağlar |
|---|---|
| `rag.search.load_retriever(corpus)` | `.search(soru, k)`: parça ve benzerlik puanı listesi. `.chunks`: bütün parçalar (ör. BM25 için) |
| `rag.llm.LLM` | `.chat(mesajlar)`: cevap, token sayısı, süre |
| `rag.prompts` | Ortak cevap talimatı ve "belgelerde yok" cümlesi |
| `rag.runs.run_questions(sistem, sorular, çıktı)` | Toplu çalıştırma ve kayıt. Sistemde `settings` ve `answer(soru)` olması yeterlidir |

## Arama ölçümü

Proje önerisindeki iki embedding adayı `python scripts/eval_search.py --model ...` ile karşılaştırıldı. Doğru parçanın ilk k sonuçta bulunma oranı (%):

| Veri | Model | @1 | @3 | @5 | @10 | @20 |
|---|---|---|---|---|---|---|
| YTÜ, 42 deneme sorusu | **multilingual-e5-large** | 64,3 | 85,7 | 92,9 | 100 | 100 |
| | bge-m3 | 66,7 | 85,7 | 92,9 | 95,2 | 95,2 |
| HotpotQA, iki dayanağın ikisi de | **multilingual-e5-large** | 0 | 70,0 | 83,5 | 95,0 | 98,0 |
| | bge-m3 | 0 | 62,5 | 75,0 | 87,5 | 94,5 |

Seçilen: **multilingual-e5-large** (`rag/embedding.py`, `DEFAULT_MODEL`). YTÜ'de ilk 5'te eşitler, HotpotQA'da e5 daha iyi (ilk 5'te yalnızca e5'in bulduğu 24, yalnızca bge-m3'ün bulduğu 7 soru, işaret testi p = 0,003).

- e5 bir parçanın yalnızca ilk 512 token'ını görür. 799 parçanın 47'si daha uzundur, toplam token'ların %2'si aramada görünmez. Modele yine parçanın tamamı gider.
- `scripts/deneme_sorulari.jsonl` Claude tarafından, parçalara bakılarak yazıldı. Yalnızca aramayı denemek içindir, elle yazılacak YTÜ-RAG-QA setine katılmamalıdır. Seçimi dev sorularıyla yeniden kontrol edin.
- Ölçümdeki vektörler CPU'da bfloat16 ile hesaplandı. Örneklenen 16 parçada fp32 ile kosinüs benzerliği en az 0,9999.
