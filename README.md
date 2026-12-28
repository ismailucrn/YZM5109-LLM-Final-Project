# YZM5109-LLM-Final-Project

Naive, Advanced ve Agentic RAG'in YTÜ belgeleri ve HotpotQA üzerinde karşılaştırılması. Üç sistem aynı modeli, embedding'i ve veriyi kullanır, yalnızca mimari değişir.

Şu an hazır olanlar: veri betikleri ([data/README.md](data/README.md)), ortak metin araması, Naive, Advanced ve Agentic RAG, YTÜ cevapları için LLM judge ve kanıta bağlılık ölçümü.

**Projeye yeni katılanlar ve agent'lar:** önce [AGENTS.md](AGENTS.md) dosyasını okuyun. Proje, kurulum ve ortak kurallar orada. Mert ve Eren'in sıradaki işleri [ekip rehberinde](docs/ekip-rehberi.md). Yapılanların ayrıntısı [İsmail'in çalışma günlüğünde](docs/ismail-gunluk.md).

## Kurulum

```bash
# önce veri: ytu-veri-paketi-v1.zip dosyasını İsmail'den alıp depo kökünde açın
pip install -r requirements.txt
python scripts/build_index.py        # data/ altındaki veriyi indeksler, embedding modelini indirir (2,2 GB)
python -m pytest tests               # model indirmeden çalışır
```

## Model sunucusu

Kod, OpenAI uyumlu her sunucuya bağlanır. Deneylerde vLLM (GPU gerekir):

```bash
vllm serve Qwen/Qwen2.5-7B-Instruct --max-model-len 32768 --generation-config vllm \
  --enable-auto-tool-choice --tool-call-parser hermes
```

`--generation-config vllm`, modelin kendi varsayılan ayarlarını (ör. repetition penalty) devre dışı bırakır. Böylece yalnızca kayıtlara yazılan ayarlar geçerli olur. Son iki seçenek Agentic RAG'in araç çağrıları için gereklidir, uzun bağlam da onun içindir.

Başka bir sunucu için kod değişmez, ortam değişkenleri yeter:

```bash
export RAG_LLM_BASE_URL=http://localhost:11434/v1   # örnek: Ollama
export RAG_LLM_MODEL=qwen2.5:7b
```

Ollama gibi sunucularda bağlam uzunluğunu en az 8192, Agentic için 32768 yapın, yoksa getirilen parçalar sessizce kesilebilir. Kuantize modellerle alınan sonuçları vLLM sonuçlarıyla karıştırmayın.

## Kullanım

```bash
python -m rag.naive "Final için mazeret sınavı var mı?"
python -m rag.agentic "YZM5109 finali ne zaman?"      # araç çağrılarını da yazar
python -m rag.agentic --questions data/questions/ytu_rag_qa.jsonl --split dev --seed 0 --out data/runs/agentic-ytu-s0.jsonl
python -m rag.naive --questions data/hotpotqa/questions.jsonl --corpus hotpotqa --seed 0 --out data/runs/naive-hotpotqa-s0.jsonl
```

Toplu çalıştırma her soru için cevabı, token sayısını, gecikmeyi, getirilen parçaları ve modele giden mesajları yazar. Yarıda kalırsa aynı komut kaldığı yerden sürer. Her seed için ayrı `--out` dosyası verin.

`--k` modele verilen parça sayısını değiştirir (varsayılan 5). Asıl Naive 5'tir, diğer değerler yalnızca "daha çok belge" deneyi içindir. Judge raporunda `k10=yol` biçiminde ad verin.

Soru dosyası, her satırında `id` ve `question` olan bir JSONL'dir.

## Contextual retrieval (isteğe bağlı, yalnızca YTÜ)

Her parçanın başına, parçanın belgedeki yerini anlatan 1-2 cümlelik bir bağlam eklenir ve arama bu haliyle yapılır ([yöntem](https://www.anthropic.com/news/contextual-retrieval)). Varsayılan olarak kapalıdır. İki indeks yan yana durur, biri diğerini değiştirmez.

```bash
python scripts/build_index.py --contextual                    # data/index/ytu-e5-large-contextual
python scripts/eval_search.py --contextual                    # bağlamsız ve bağlamlı aramayı karşılaştırır
python -m rag.naive --contextual "Final için mazeret sınavı var mı?"
```

İlk ölçüm (42 deneme sorusu, multilingual-e5-large, doğru parçanın ilk k sonuçta bulunma oranı, %):

| YTÜ indeksi | @1 | @3 | @5 | @10 | @20 |
|---|---|---|---|---|---|
| Bağlamsız (varsayılan) | 64,3 | 85,7 | 92,9 | 100 | 100 |
| Bağlamlı | 66,7 | 90,5 | 92,9 | 97,6 | 100 |

Belirgin bir fark yok: 27 soruda doğru parçanın sırası aynı, 8'inde daha iyi, 7'sinde daha kötü.

- Veri: `data/processed/ytu_chunks_contextual.jsonl`. `ytu_chunks.jsonl` ile aynı satırlar ve ek olarak `baglam` alanı. İsmail'den alınır (`ytu-veri-paketi-v1.zip`, depo kökünde açılır, normal veri ve iki hazır YTÜ indeksi de içindedir).
- Bağlam yalnızca aramada kullanılır. Modele giden metin, parça kimlikleri ve parça sınırları değişmez.
- Bağlamları Claude Haiku yazdı. Yeniden yazdırmak için: `python scripts/build_contexts.py hazirla`, her girdi dosyasını [talimatla](scripts/baglam_talimati.md) bir modele verin, `python scripts/build_contexts.py birlestir`. Her yazımda metinler biraz farklı çıkar, bu yüzden ekipte hazır dosyayı kullanın.

## LLM judge (YTÜ doğruluğu)

`rag/judge.py`, bir sistemin cevabını sorunun doğru cevabıyla karşılaştırıp `dogru`, `yanlis` veya `yok` (cevap vermedi) kararı verir. Cevaplanamaz sorularda `yok` doğru sayılır. Kayıtlar `rag/runs.py` biçiminde olduğu sürece üç sistemde de çalışır. Soru dosyası `data/questions/ytu_rag_qa.jsonl` konumunda olmalı.

Judge, cevapları üreten modelden (Qwen2.5-7B) farklı ve daha güçlü olmalı. Ortam değişkenleriyle seçilir:

```bash
export RAG_JUDGE_BASE_URL=http://localhost:8000/v1   # OpenAI uyumlu herhangi bir sunucu
export RAG_JUDGE_MODEL=model-adi
export RAG_JUDGE_API_KEY=...                         # sunucu istiyorsa. Depoya yazmayın
export RAG_JUDGE_PARAMS='{"max_tokens": 4096}'       # isteğe bağlı, varsayılan {"temperature": 0, "max_tokens": 1024}
```

Bazı yeni modeller `temperature` kabul etmez, onlarda son satır gerekir.

```bash
python -m rag.judge puanla data/runs/naive-ytu-s0.jsonl                        # eksik kararları tamamlar
python -m rag.judge rapor  data/runs/naive-ytu-s*.jsonl data/runs/agentic-ytu-s*.jsonl --details data/judge/ayrinti.jsonl
python -m rag.judge ornek  data/runs/*-ytu-s*.jsonl --n 50 --out data/judge/elle-ismail.csv
python -m rag.judge uyum   data/judge/elle-ismail.csv
```

- **Komutlar varsayılan olarak yalnızca dev sorularına bakar.** Final için hepsine `--split test` eklenir. Talimat ([rag/judge_talimati.md](rag/judge_talimati.md)) yalnızca dev'de değiştirilir.
- `rapor`: soru türüne göre doğruluk, SQL hariç doğruluk, gereksiz "yok" oranı, pass³ (üç seed verilince), ortalama ve standart sapma, token, süre ve sistemler arası işaret testi. `--details` hata analizi için soru başına karar yazar.
- `ornek`: elle puanlanacak tablo. Sistemin adı ve judge'ın kararı görünmez. `karar` sütununa `dogru`, `yanlis` veya `yok` yazılır.
- `uyum`: elle verilen kararlarla judge arasındaki uyum yüzdesi ve Cohen's kappa, uyuşmayan cevaplarla birlikte. Birden çok dosya verilirse kişiler arası uyumu da yazar.
- Judge sistemin adını görmez. Aynı soruya verilen aynı cevap bir kez puanlanır. Soru veya doğru cevap düzeltilirse o kararlar kendiliğinden yeniden istenir. Model, ayar veya talimat değişirse yeni bir `--verdicts` dosyası gerekir.
- Tam olarak "Bu bilgi belgelerde yok." yazan cevaplar modele sorulmaz, doğrudan `yok` sayılır. Bunlar judge'ı ölçmediği için elle puanlama örneğine de girmez.
- Aynı sistemin iki varyantı `ad=yol` ile ayrılır: `naive-baglam=data/runs/x.jsonl`.

## Doğru belge testi (hatanın kaynağı)

Naive RAG yanlış cevap verdiğinde sorun aramada mı, modelde mi? `rag/oracle.py` modele arama sonucu yerine sorunun `evidence` alanındaki parçaları verir. Model, ayarlar ve talimat Naive ile aynıdır. Yalnızca kanıtı olan sorularda (`tek`, `cok`) çalışır. Bu dördüncü bir sistem değil, tanı testidir.

```bash
python -m rag.naive --questions data/questions/ytu_rag_qa.jsonl --split dev --out data/runs/naive-ytu-s0.jsonl
python -m rag.oracle calistir --out data/runs/oracle-ytu-s0.jsonl
python -m rag.judge puanla data/runs/naive-ytu-s0.jsonl data/runs/oracle-ytu-s0.jsonl
python -m rag.judge rapor  data/runs/naive-ytu-s0.jsonl data/runs/oracle-ytu-s0.jsonl --details data/judge/ayrinti.jsonl
python -m rag.oracle kaynak data/runs/naive-ytu-s0.jsonl --details data/judge/ayrinti.jsonl --out data/judge/kaynak.jsonl
```

Final için Naive, `oracle` ve `judge` komutlarının hepsine `--split test` eklenir. Her seed için iki sistem de ayrı dosyaya çalıştırılır, `kaynak` birden çok Naive dosyası alır.

Advanced ve Agentic için `kaynak` komutuna kendi kayıtları ve `--system advanced` veya `--system agentic` verilir. Yalnızca modele gerçekten gösterilen parçalar sayılır: Advanced'de sıralamadan sonra kalan 3 parça, Agentic'te bütün aramalarda gösterilenler. Ajanın SQL ile bulduğu bilgi kanıt sayılmaz. Doğru belge testi her zaman Naive'in talimatıyla çalışır.

`kaynak`, Naive'in her yanlış cevabını dört gruptan birine koyar:

| Grup | Kanıt ilk 5'te miydi? | Doğru belgeyle cevap | Anlamı |
|---|---|---|---|
| `arama` | Hayır | Doğru | Arama düzelirse cevap da düzelebilir |
| `karisma` | Evet | Doğru | Model kanıtı gördü ama öteki parçalar arasında kullanamadı |
| `model` | Evet | Yanlış | Arama yeterli, model yetmiyor |
| `arama+model` | Hayır | Yanlış | Yalnızca aramayı düzeltmek yetmez |

- `tek` türünde kanıtlardan biri yeterli sayılır ve modele ilki verilir. `cok` türünde hepsi gerekir ve hepsi verilir.
- `temperature=0.7` olduğu için tek bir soru şans eseri grup değiştirebilir. Üç seed'in toplamına bakın, tek soruya değil.
- `model` grubundaki sorularda önce sorunun ve doğru cevabın kendisi kontrol edilmeli, hata orada da olabilir.

## Verimlilik tablosu

`rag/efficiency.py`, kayıtlardan soru başına token, süre, model çağrısı, arama ve araç çağrısını çıkarır ve rapora konabilecek bir Markdown tablosu yazar. Model çağırmaz, üç sistemin kayıtlarını da okur.

```bash
python -m rag.efficiency tablo data/runs/naive-ytu-s*.jsonl data/runs/advanced-ytu-s*.jsonl data/runs/agentic-ytu-s*.jsonl --questions data/questions/ytu_rag_qa.jsonl --out data/runs/verimlilik.md
python -m rag.efficiency gpu --out data/runs/gpu-agentic.json -- python -m rag.agentic --questions ... --out ...
```

- Yalnızca bütün dosyalarda bulunan sorular sayılır. İlk sistem oranların tabanıdır. `--questions` verilirse soru türlerine göre de yazar.
- **Süreler** ancak aynı makinede, istekler tek tek gönderildiyse karşılaştırılabilir. İlk soru sunucunun ısınması yüzünden uzun sürebilir, ortancaya da bakın.
- **GPU belleği** bütün kartı ölçer (`nvidia-smi`, yalnızca NVIDIA). vLLM ve llama.cpp belleğin çoğunu baştan ayırdığı için bu sayı daha çok sunucu ayarını gösterir, mimariyi değil. Her sistemden önce sunucuyu yeniden başlatın. Mimarinin bellek ihtiyacı için "En uzun tek istek" satırına bakın. Sonuçlar `--gpu agentic=data/runs/gpu-agentic.json` ile tabloya eklenir.

## Kanıta bağlılık

`rag/baglilik.py`, cevabın modele verilen belgelerden mi çıktığını, yoksa modelin mi uydurduğunu ölçer. Doğruluktan ayrıdır: judge doğru cevabı görmez, yalnızca modele giden belgeleri, soruyu ve cevabı görür. Agentic'te belge yerine bütün araç çıktılarına (SQL ve tarih dahil) bakılır.

```bash
python -m rag.baglilik puanla data/runs/naive-ytu-s0.jsonl data/runs/agentic-ytu-s0.jsonl   # RAG_JUDGE_* ayarlarını kullanır
python -m rag.baglilik rapor  data/runs/naive-ytu-s0.jsonl data/runs/agentic-ytu-s0.jsonl --details data/judge/ayrinti.jsonl --out data/judge/baglilik-ayrinti.jsonl
```

- Judge cevabı iddialara ayırır ve her biri için belgeden alıntı verir. Bütün iddialar belgelerde varsa cevap `bagli`, biri bile yoksa veya çelişiyorsa `bagsiz` sayılır. Cevap vermeyenler `yok` sayılır ve orana girmez.
- Alıntının belgede gerçekten geçtiğini kod denetler. Geçmiyorsa rapor uyarır, o cevaplara elle bakılmalı.
- **SQL sonuçlarına elle bakın.** Judge, sorgunun başka bir şeyi saydığını kaçırabiliyor (ör. ders programı satırlarını sayan sorgudan "kayıtlı öğrenci yok" sonucu). Rapor bu cevapları listeler.
- `--details` (`rag.judge rapor --details` çıktısı) verilirse dört grup çıkar: belgeye dayanan doğru, doğru ama belgede yok (şanslı tahmin), belgeye dayanan yanlış, yanlış ve belgede olmayan ya da belgeyle çelişen (uydurma). Doğruluk judge'ının `yok` (cevap vermedi) dediği cevaplar burada da `yok` sayılır, bu yüzden raporu `--details` ile alın.
- **İki oranı birlikte okuyun.** "Belgeye bağlı" oranı yalnızca cevap verilen sorulardan hesaplanır, çok "yok" diyen sistem bunda iyi görünebilir. "Dayanaksız cevap" oranı bütün soruları sayar.
- Belgeler uzundur: judge sunucusunun bağlamı Naive için 8192, Agentic için 32768 token olmalı.
- Final için `--split test` eklenir. Talimat ([rag/baglilik_talimati.md](rag/baglilik_talimati.md)) yalnızca dev'de değiştirilir.

## Öğrenci diliyle sorular

"butunleme ne zmn" gibi yazılan sorularda hangi sistem bozuluyor? Aynı sorular üç yazımla ölçülür: `asil`, `karaktersiz` (otomatik: Türkçe karakter, büyük harf ve noktalama yok) ve `ogrenci` (buna ek olarak yazım hatası, kısaltma, konuşma dili). Öğrenci dili `data/questions/ogrenci_yazim.csv` dosyasındadır ve depoda yoktur, İsmail'den alınır. Advanced ve Agentic bu branch'te olmadığı için üç sistem, hepsini içeren branch'te çalıştırılır.

```bash
python scripts/student_questions.py        # tabloyu denetler, ytu_rag_qa-karaktersiz.jsonl ve ytu_rag_qa-ogrenci.jsonl yazar
python scripts/eval_student.py arama --advanced --out data/runs/ogrenci-arama-dev.json   # yalnızca arama, model sunucusu gerekmez

# cevaplar: her sistem iki soru dosyasında da çalışır, kayıtlar judge'a adlarıyla verilir
python -m rag.naive --questions data/questions/ytu_rag_qa.jsonl         --split dev --out data/runs/naive-ytu-s0.jsonl
python -m rag.naive --questions data/questions/ytu_rag_qa-ogrenci.jsonl --split dev --out data/runs/naive-ogrenci-ytu-s0.jsonl
python -m rag.judge puanla naive=data/runs/naive-ytu-s0.jsonl naive-ogrenci=data/runs/naive-ogrenci-ytu-s0.jsonl
python -m rag.judge rapor  naive=data/runs/naive-ytu-s0.jsonl naive-ogrenci=data/runs/naive-ogrenci-ytu-s0.jsonl --details data/judge/ogrenci.jsonl
python scripts/eval_student.py cevap data/judge/ogrenci.jsonl   # sistem başına bozulan ve düzelen sorular
python scripts/eval_student.py arac --out data/runs/ogrenci-ilk-arac.jsonl   # SQL sorularında ajan önce hangi aracı seçiyor
```

- **İnsan kontrolü:** CSV'de her satıra bakılır, anlam aynıysa `karar` sütununa `ok`, soru atılacaksa `ret` yazılır. Yazım doğrudan `ogrenci` sütununda düzeltilir. Sonra ilk betik yeniden çalıştırılır.
- Judge ve doğru belge testi soruyu asıl haliyle görür, yalnızca sistemler öğrenci diliyle sorulan soruyu alır.

## Diğer sistemler için

| Modül | Ne sağlar |
|---|---|
| `rag.search.load_retriever(corpus, contextual=False)` | `.search(soru, k)`: parça ve benzerlik puanı listesi. `.chunks`: bütün parçalar. BM25 kurarken `chunk.index_text` kullanın, bağlam açıkken onu da içerir |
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
- `scripts/deneme_sorulari.jsonl` Claude tarafından, parçalara bakılarak yazıldı. Yalnızca aramayı denemek içindir, YTÜ-RAG-QA setine katılmamalıdır. Seçimi dev sorularıyla yeniden kontrol edin.
- Ölçümdeki vektörler CPU'da bfloat16 ile hesaplandı. Örneklenen 16 parçada fp32 ile kosinüs benzerliği en az 0,9999.
