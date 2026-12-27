# Proje rehberi (insanlar ve yapay zekâ ajanları için)

Bu dosya projeyi hiç bilmeyen bir ajana gereken ortak bilgiyi verir: ne yapıyoruz, ne hazır, hangi kurallara uyuyoruz. Codex ve Cursor gibi araçlar depo kökündeki `AGENTS.md` dosyasını, Claude Code ise ona yönlendiren `CLAUDE.md` dosyasını kendiliğinden okur. Diğer araçlara dosyayı sohbetin başında verin.

Son güncelleme: 27 Aralık 2026. Depo: https://github.com/ismailucrn/YZM5109-LLM-Final-Project

## Ajan: işe başlamadan önce

1. Kullanıcına hangi iş paketinde olduğunu (WP1, WP2, WP3) ve branch adını sor. Bu dosyadan tahmin etme.
2. Depo elindeyse `git fetch` yap, sonra [README.md](README.md), [data/README.md](data/README.md) ve `docs/` altındaki günlükleri oku. Bu dosyayla çelişirlerse koda ve en yeni günlük kaydına güven, çelişkiyi kullanıcına söyle.
3. Depo veya veri elinde yoksa var sayma, içeriğini uydurma. Kullanıcından iste.
4. Mert veya Eren için çalışıyorsan [docs/ekip-rehberi.md](docs/ekip-rehberi.md) dosyasını oku: son koşular, bitene kadar neyin değişmeyeceği ve kişi başına işler orada.
5. "Sabitler" bölümündeki bir şeyi değiştirmen gerekiyorsa dur ve sor. Bu karar bütün ekibindir.

## Proje

YTÜ YZM5109 Büyük Dil Modelleri dersinin final projesi, üç kişilik ekip. Ders hocası kapsamı onayladı.

**Araştırma sorusu:** Küçük, açık ağırlıklı bir modelde Agentic RAG'in sabit akışlı RAG'e göre doğruluk kazancı, fazladan token ve gecikme maliyetine değer mi? Cevap soru türüne göre nasıl değişir?

Amaç bir chatbot değil, kontrollü bir deney. Üç sistemde model, embedding ve veri aynıdır, yalnızca mimari değişir. Bir sonucu bozan şey çoğunlukla bu eşitliğin bozulmasıdır.

| Sistem | Akış |
|---|---|
| Naive RAG | Dense arama ile ilk 5 parça, tek model çağrısı |
| Advanced RAG | Sorguyu yeniden yazma, BM25 + dense arama, cross-encoder ile 20 parçadan 3'e indirme, kaynaklı cevap. Akış kodda sabittir |
| Agentic RAG | LangGraph'ta ReAct döngüsü. Hangi aracı ne zaman çağıracağına model karar verir. En fazla 8 adım, aynı eylem tekrarlanırsa durur |
| Multi-agent | İsteğe bağlı, yalnızca zaman kalırsa |

Agentic RAG'in araçları: `search_docs(query)`, `sql_query(sql)` (salt okunur), `get_date()`.

**Hipotezler**
- H1: Tek adımlı sorularda Advanced, çok daha az token ile Agentic'e yetişir.
- H2: Çok adımlı ve SQL gerektiren sorularda Agentic kazanır.
- H3: Cevaplanamaz sorularda Agentic daha seyrek "bilmiyorum" der.
- H4 (ek): Agentic, dolaylı prompt injection'a daha açıktır. Basit savunmalar bunu azaltır ama bitirmez.

**İş paketleri** (proje önerisinden)

| Paket | Veri | Sistem | Ölçüm | Hata analizi |
|---|---|---|---|---|
| WP1 | YTÜ belgeleri ve indeks | Naive RAG | Doğruluk, LLM judge | Tek adımlı, cevaplanamaz |
| WP2 | SQL veritabanı | Agentic RAG | Token, gecikme, GPU | SQL gerektiren |
| WP3 | HotpotQA | Advanced RAG | Güvenlik (saldırı başarı oranı) | Çok adımlı |

Günlüklere göre WP1 İsmail'de, WP2 Mert'te, WP3 Eren'de. Soruları Claude yazdı, ekip kontrol eder.

## Şu anki durum

Üç sistemi birden içeren branch `eren`'dir, son koşular oradan yapılır. `main` henüz yalnızca Naive'i içerir.

| Parça | Durum | Nerede |
|---|---|---|
| YTÜ ve HotpotQA verisi, SQLite veritabanı | Hazır | `data/` (zip ile gelir), `scripts/` |
| Ortak arama, bağlamlı (contextual) seçeneğiyle | Hazır | `rag/search.py`, `rag/embedding.py`, `rag/data.py` |
| Model istemcisi, ortak talimat, kayıt | Hazır | `rag/llm.py`, `rag/prompts.py`, `rag/runs.py` |
| Naive RAG | Hazır | `rag/naive.py` |
| Advanced RAG | Hazır, talimatlar donduruldu, `main`'de değil | `eren` branch'i: `rag/advanced.py`, `rag/hybrid.py` |
| Agentic RAG ve araçları | İlk sürüm hazır, `main`'de değil ([PR 6](https://github.com/ismailucrn/YZM5109-LLM-Final-Project/pull/6)). Aramadan "belgelerde yok" deme sorunu açık | `mert` ve `eren` branch'leri: `rag/agentic.py`, `rag/tools.py` |
| Verimlilik tablosu (token, süre, adım, GPU) | Kod hazır, final kayıtlarıyla çalıştırılacak | `mert` ve `eren` branch'leri: `rag/efficiency.py` |
| HotpotQA deneyi | 8-bit sonuçlar eskidi, üç sistem 4-bit ile yeniden çalıştırılıyor | `eren` branch'i: `scripts/run_hotpotqa.py`, `rag/hotpot_eval.py` |
| YTÜ-RAG-QA (200 soru) | Taslak hazır, Claude yazdı, insan kontrolü yapılmadı. Ayrıntı: `docs/ismail-gunluk.md` | Depoda değil, denetim: `scripts/check_questions.py` |
| LLM judge (YTÜ doğruluğu) | YTÜ test puanlandı (Gemma 4 12B, sonuçlar `docs/ismail-gunluk.md`). İnsan doğrulaması yok, 50 cevabı Claude puanladı | `rag/judge.py`, talimat: `rag/judge_talimati.md` |
| Doğru belge testi (hata aramadan mı, modelden mi) | Test bitti (sonuçlar `docs/ismail-gunluk.md`). Sistem değil, tanı testi | `rag/oracle.py` |
| Öğrenci diliyle sorular, Naive'e daha çok belge | Ek deneyler. Naive k=7 testte, öğrenci dili dev'de bitti | `scripts/student_questions.py`, `rag/naive.py --k` |
| Kanıta bağlılık ölçümü | YTÜ test ölçüldü (Gemma 4 12B, sonuçlar `docs/ismail-gunluk.md`), insan kontrolü yok | `rag/baglilik.py`, talimat: `rag/baglilik_talimati.md` |
| Prompt injection deneyi | 8-bit pilot yapıldı, üç sistem 4-bit ile yeniden çalıştırılacak | `eren` branch'i: `rag/injection.py`, `docs/prompt-injection-tasarimi.md` |

## Kurulum

Veri depoda yoktur, çünkü depo herkese açık. `ytu-veri-paketi-v1.zip` dosyasını İsmail'den alın. Veriyi betiklerle kendiniz indirmeyin: site değiştiyse farklı parçalar çıkar ve ekibin kanıt kimlikleri tutmaz.

```bash
git clone https://github.com/ismailucrn/YZM5109-LLM-Final-Project.git
cd YZM5109-LLM-Final-Project
unzip /indirdiginiz/yer/ytu-veri-paketi-v1.zip   # depo kökünde açın, dosyalar data/ altına yerleşir
shasum -a 256 -c data/SHA256SUMS                 # Linux: sha256sum -c. Her satır OK olmalı

python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest tests                           # model indirmeden çalışır
python scripts/build_index.py hotpotqa           # YTÜ indeksleri zip'te hazır, bu eksik
python scripts/eval_search.py --contextual       # bağlamsız ve bağlamlı aramayı karşılaştırır
```

Son iki komut embedding modelini kullanır, ilk seferde 2,2 GB iner. Cevap üretmek için ayrıca OpenAI uyumlu bir model sunucusu gerekir: [README.md, "Model sunucusu"](README.md#model-sunucusu).

## Veri

| Dosya | İçerik |
|---|---|
| `data/processed/ytu_chunks.jsonl` | **Normal veri.** 799 YTÜ parçası |
| `data/processed/ytu_chunks_contextual.jsonl` | **Bağlamlı veri.** Aynı 799 parça ve ek `baglam` alanı |
| `data/processed/ytu.db` | SQLite: dersler, müfredat, ders programı, sınavlar, derslikler, akademik takvim |
| `data/index/ytu-e5-large/`, `data/index/ytu-e5-large-contextual/` | İki verinin hazır indeksleri |
| `data/hotpotqa/` | 200 İngilizce soru ve 1.993 paragraf. Ayrı test edilir, YTÜ ile karıştırılmaz |

- **Parça kimliği** (`chunk_id`): `yo-098#m12`, YÖ-098'in 12. maddesidir. Soruların kanıtları bu kimliklerle yazılır.
- **Bağlam** (`baglam`): parçanın belgedeki yerini anlatan 1-2 cümle. Yalnızca aramada kullanılır, cevap yazan modele gitmez.
- **Ders ve sınav saatleri yalnızca `ytu.db` içindedir.** Metin araması bunları bulamaz. Bu bilerek yapıldı.
- **Güncel dönem:** `guncel = 1`, 2026-2027 Güz demektir. Bu süzgeç olmadan eski sınavlar da gelir.
- **Tekrarlanan kodlar:** YZM2041, YZM3012, YZM4012 ve YZM4240 ikişer farklı derse ait. Birleştirirken koda değil `ders_id` alanına bakın.
- **Derslik kapasiteleri uydurmadır** (`kapasite_sentetik = 1`), diğer tablolar resmî belgelerden gelir.
- **Bologna'daki 98 dersin yalnızca 29'unda içerik yazılı.** Ders içeriği sorularını onlardan yazın.

Bütün sütunlar ve örnek SQL sorguları: [data/README.md](data/README.md).

## Sabitler: tek başına değiştirilmez

Bunlardan biri tek sistemde değişirse karşılaştırma geçersiz olur. Değişiklik ancak ekip kararıyla ve üç sistemde birden yapılır.

| Ne | Değer | Nerede |
|---|---|---|
| Parçalar ve kimlikleri | 799 parça, bölme kuralları donduruldu | `scripts/clean_corpus.py` |
| Embedding | `intfloat/multilingual-e5-large`, sabit sürüm | `rag/embedding.py` |
| Model | `Qwen/Qwen2.5-7B-Instruct`. Son koşularda 4-bit hali (GGUF, q4_k_m) | `rag/llm.py` |
| Son koşuların sunucusu | llama.cpp b13712, Eren'in Mac'i, bağlam 32768, önbellek kapalı, önce `temperature` sonra `top_p`, düzeltilmiş sohbet şablonu | `eren` branch'i: `scripts/serve_llama.py` |
| Üretim ayarları | `temperature=0.7`, `top_p=0.8`, `max_tokens=512`, seed 0, 1 ve 2 | `rag/llm.py` |
| Cevap talimatı ve "belgelerde yok" cümlesi | YTÜ: `Bu bilgi belgelerde yok.` | `rag/prompts.py` |
| Contextual retrieval | Kapalı, üç sistemde de. 26 Aralık 2026'da İsmail sabitledi | `load_retriever(..., contextual=...)` |

## Yeni bir sistem nasıl yazılır

`rag/naive.py` örnektir. Yeni sistem kendi dosyasına yazılır (ör. `rag/advanced.py`, `rag/agentic.py`), ortak kodu içe aktarır, kopyalamaz.

```python
from rag.llm import LLM
from rag.runs import run_questions
from rag.search import load_retriever

retriever = load_retriever("ytu")                    # veya contextual=True
hits = retriever.search("Final mazereti olur mu?", k=5)   # her sonuçta .chunk (id, text, meta) ve .score
out = LLM(seed=0).chat(messages)                     # .text, .input_tokens, .output_tokens, .latency_s
run_questions(sistem, "sorular.jsonl", "data/runs/advanced-ytu-s0.jsonl")
```

`run_questions` bir sistemden iki şey bekler:
- `settings`: sonucu etkileyen bütün ayarlar (sistem adı, veri, `k`, embedding, `contextual`, model ayarları). Yeni ayarlarınızı da ekleyin.
- `answer(soru)`: şu alanları olan bir sözlük döndürür.

| Alan | Anlamı |
|---|---|
| `question`, `answer` | Soru ve son cevap |
| `input_tokens`, `output_tokens` | Sorudaki **bütün** model çağrılarının toplamı (sorgu yazma ve ajan adımları dahil) |
| `latency_s` | Sorunun baştan sona süresi |
| `steps` | Sırayla her adım: arama sonuçları, model çağrıları, araç çağrıları. Örneği `rag/naive.py` içinde |

Dikkat edilecekler:
- **Seed:** Her seed ayrı çalıştırılır ve ayrı `--out` dosyasına yazılır.
- **BM25:** `chunk.index_text` üzerinden kurulur, bağlam açıkken onu da içerir. Modele ise `chunk.text` gider.
- **Araç çağrısı:** `LLM.chat(messages, tools=...)` `mert` ve `eren` branch'lerinde var, `main`'de henüz yok. Araçsız istekler değişmedi.
- **Bağlam uzunluğu:** Agentic için sunucuda 32768 gerekir. Karşılaştırmada üç sistem de aynı sunucu ayarıyla çalışmalı.
- **Modele giden parçalar:** Üç sistem bunu kayıtta farklı yere yazar. Kendiniz okumayın, `rag/runs.py` içindeki `shown_ids(kayıt)` kullanın.
- **SQL aracı:** Veritabanını salt okunur açın: `sqlite3.connect("file:data/processed/ytu.db?mode=ro", uri=True)`.
- **Yeniden deneme:** Model çağrılarını sessizce tekrarlamayın, gecikme ölçümünü bozar. Agentic'in bilerek yaptığı tekrarlar `steps` içinde görünmeli.

## Deney kuralları

- **YTÜ-RAG-QA'nın 200 sorusunu Claude yazdı.** Önerideki "sorular elle yazılır" şartını ekip 26 Aralık 2026'da kaldırdı. Raporda soruları Claude'un yazdığı belirtilir. Ajan, kullanıcısı istemeden soru veya doğru cevap değiştirmez.
- `scripts/deneme_sorulari.jsonl` yalnızca aramayı denemek ve injection deneyi içindir, sete katılmaz.
- **Dört soru türü:** tek adımlı, çok adımlı, SQL gerektiren, cevaplanamaz. Her soruda doğru cevap bulunur. Kanıt `tek` ve `cok` türünde `evidence` (parça kimlikleri), SQL türünde `sql` alanındaki sorgudur. Her soruyu ikinci bir kişi kontrol eder.
- **Dev ve test ayrıdır.** Yaklaşık 30 dev sorusu talimat ve ayar denemek içindir. Test sorularına bakarak hiçbir şey ayarlanmaz.
- **Sonuç uydurulmaz.** Rapora giren her sayının komutu, ayarları ve kayıt dosyası olmalı. Çalıştırılmamış şey "denenmedi" diye yazılır.
- **Farklı model sürümü veya sunucu ayarıyla alınan sonuçlar** aynı tabloya konmaz (8-bit, vLLM, `60a6364` öncesindeki 4-bit kayıtlar).
- **Ölçülecekler:** soru türüne göre doğruluk (yaklaşık 50 insan etiketiyle doğrulanan LLM judge), cevaplanamaz sorularda çekimserlik, kanıta bağlılık, pass³ (üç seed), ortalama ve standart sapma, token, gecikme, adım sayısı, en yüksek GPU belleği, saldırı başarı oranı.

## Depo kuralları

- **Veri, kişisel bilgi ve API anahtarı commit edilmez.** Depo herkese açık. `data/` klasörü `.gitignore` içindedir, `git add -f` ile zorlamayın.
- Var olan dosyaların düzenine uyun: Türkçe belge ve kullanıcı mesajları, kısa kod, gereksiz bağımlılık yok.
- Ortak kodu değiştirdiyseniz `python -m pytest tests` geçmeli, yeni davranışın testi eklenmeli.

### Birlikte çalışma (öneri, ekip henüz onaylamadı)

- `main` hep çalışır durumda kalır, kimse doğrudan push etmez.
- Herkesin tek bir branch'i olur (ör. `ismail`). İşe başlamadan önce `main` o branch'e alınır, küçük PR'lar sık açılır.
- Herkes kendi sisteminin dosyasında çalışır. `rag/` içindeki ortak modüller, `scripts/` ve bu dosya PR ile değişir, bir başkası onaylar.
- Her adım commit edilir ve kişinin kendi günlüğüne yazılır: `docs/<isim>-gunluk.md` (ne yapıldı, neden, ne eksik). Örnek: [docs/ismail-gunluk.md](docs/ismail-gunluk.md). Başkasının günlüğü değiştirilmez.
- Kimin ne yaptığı GitHub Issues'ta durur.
- Soruların kontrolü üçe bölünür, kontrol eden adını `checker` alanına yazar.

## Henüz karar verilmeyenler

Ajan bunları kesinleşmiş saymaz, kullanıcısına sorar.

- Teslim tarihi
- Judge modeli Gemma 4 12B (Claude seçti, ekip onaylamadı)
- SQL sorularının ayrı raporlanıp raporlanmayacağı. SQL aracı yalnızca Agentic'te olduğu için orada kazanması baştan bellidir
- Gerçek ders verisi içeren veritabanının, önerideki "sentetik veritabanı" yerine kabul edilip edilmeyeceği
