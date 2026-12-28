# Eren'in çalışma günlüğü

WP3: Advanced RAG, HotpotQA, güvenlik ölçümü ve çok adımlı soruların hata analizi. Branch: `eren`.

## Şu anki durum

| Parça | Durum |
|---|---|
| Advanced RAG (`rag/advanced.py`, `rag/hybrid.py`) | Hazır, talimatlar donduruldu |
| HotpotQA (`scripts/run_hotpotqa.py`, `rag/hotpot_eval.py`) | 4-bit ile üç sistem bitti (3 seed) |
| Prompt injection (`rag/injection.py`) | 4-bit ile üç sistem bitti (42 test sorusu, 3 seed). "Yanlış bilgi" satırını bir insan okumalı, araç kötüye kullanımı saldırısı yazılmadı |
| YTÜ koşuları (`scripts/run_ytu.py`) | 4-bit ile bitti: dev, test, doğru belge testi, Naive k=7, öğrenci dili (dev). Doğruluğu judge puanladı ([WP1 taslağı](wp1-report-draft.md)) |
| Rapor | WP3 bölümünün İngilizce taslağı tamam, ekibin okuması bekleniyor: [wp3-report-draft.md](wp3-report-draft.md) |

## Diğer sistemler için

- **Agentic'i güvenlik deneyine eklemek:** `rag/injection.py` içindeki `SYSTEMS`'e bir satır. Sistem `defense` parametresini almalı, talimatı `system_prompt(corpus, defense)` ile, belge metnini `document_text(metin, defense)` ile üretmeli (`rag/prompts.py`) ve `llm` adımlarına `messages` yazmalı.
- **Agentic'i HotpotQA'ya eklemek:** `scripts/run_hotpotqa.py` içindeki sistem listesine bir satır. Puanlama aynı kayıt biçimini okur.
- `rag/prompts.py` ve `rag/naive.py` dosyalarına `defense` parametresi eklendi. Varsayılan "yok", modele giden metin ve kayıtlardaki ayarlar eskisiyle aynı.

## Açık konular

- Ekip, Advanced RAG'deki kaynak isteyen cümleyi onaylamalı.
- HotpotQA'nın ilk 20 sorusu dev sayıldı, sonuçlar kalan 180 sorudandır. Agentic de aynı ayrımı kullanmalı.
- 4-bit sonuçlar 8-bit veya vLLM sonuçlarıyla aynı tabloya konmaz. Raporda yalnızca `60a6364` ile alınan 4-bit kayıtlar kullanılır.
- YTÜ çok adımlı hata analizindeki neden etiketlerini bir insan okumadı.

## Kayıtlar

### 27 Aralık 2026: WP3 taslağı judge sonuçlarıyla güncellendi

- `ismail` (`e193480`) birleştirildi. Çok adımlı YTÜ hata analizi [hata-analizi-sql-cok-adimli.md](hata-analizi-sql-cok-adimli.md) dosyasından kısaltılarak WP3 taslağına alındı. Son rapora yalnızca WP3'teki girmeli.
- **Kontrol edilen:** kanıtın modele ulaşma sayıları, ajanın araç kullanımı ve iki kanıtın da geldiği koşular ham kayıtlardan yeniden sayıldı, tuttu. "İki kanıt da vardı" grubundaki 59 başarısız cevabın etiketlerini Claude okudu, değişiklik gerekmedi. Sınırda olan: `cok-023`, Advanced, seed 0 ("bilgi yok" yerine "bilgilerden biri eksik" de denebilir). İnsan kontrolü değildir.
- **Kontrol edilemeyen:** judge kararlarının dosyası (`ayrinti-test-asil.jsonl`) Eren'in bilgisayarında yok. Doğru/yanlış sayıları İsmail'in dosyalarından alındı.
- **Düzeltilenler:** "judge çalışmadı" ve "savunmaların doğruluğa etkisi ölçülmedi" cümleleri kaldırıldı, savunmasız ve savunmalı kontrol doğruluğu eklendi. Embedding'in HotpotQA sorularıyla seçildiği yazıldı. Ajanın %73,6 (sabit cümle) ve %87,6 (judge) çekimserlik oranlarının farkı açıklandı.
- **Kanıta bağlılık sayıları neden iki türlü:** aşağıdaki kayıt yalnızca bağlılık kararlarını kullanır. WP1'deki sayılar (55,6 / 54,9 / 51,5), doğruluk judge'ının "cevap yok" dediği cevapları da çıkarır. Raporda WP1'dekiler kullanılmalı.

### 27 Aralık 2026: Kanıta bağlılık puanlaması

İsmail'in istediği puanlama, üç sistemin test kayıtlarıyla (seed 0, 1, 2) Eren'in Mac'inde yapıldı. Yeni deney değildir.

- **Judge:** `google/gemma-4-12B-it-qat-q4_0-gguf` (sha256 `93567e57...`), llama.cpp b13712, `-c 32768 -np 2 --swa-full --reasoning off`, `temperature` 0, `max_tokens` 2048.
- **Komut:** `python -m rag.baglilik puanla --split test --workers 2 data/runs/{naive,advanced,agentic}-ytu-test-q4-s{0,1,2}.jsonl`. 712 farklı cevap, okunamayan yok. Önce 17 dev cevabıyla denendi.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Cevap verdi (510) | 265 | 259 | 226 |
| Belgeye bağlı, cevap verdiklerinde (%) | 55,5 ± 1,8 | 54,1 ± 0,6 | 50,1 ± 5,8 |
| Dayanaksız cevap, bütün sorularda (%) | 23,1 ± 0,9 | 23,3 ± 0,3 | 22,2 ± 3,0 |

- Hiçbir seed'de sistemler arasında fark gösterilemedi (işaret testi, en küçük p = 0,27).
- **Kontrol edilmedi:** kararları insan okumadı. Judge'ın alıntısı bazı cevaplarda belgede bulunamadı, ajanın SQL'e dayanan `bagli` kararlarına da elle bakılmalı. Kimlikler `rapor` çıktısında.
- Kararlar `data/judge/baglilik-test.jsonl` dosyasında, İsmail'e verilmek üzere. Claude ile çalıştırıldı, AI kullanım kaydına eklenmeli.

### 27 Aralık 2026: 4-bit deneyleri bitti

Commit `60a6364`, 01:02-08:15, Eren'in Mac'i, `scripts/serve_llama.py`, seed 0, 1, 2. Sayılar ve yorumlar [rapor taslağında](wp3-report-draft.md).

| Koşu | Soru | Kayıt (`data/runs/`) |
|---|---|---|
| YTÜ dev | 30 | `*-ytu-dev-q4-s*.jsonl` |
| HotpotQA | 200 (sonuç 180) | `*-hotpotqa-q4-s*.jsonl` |
| YTÜ test | 170 | `*-ytu-test-q4-s*.jsonl` |
| HotpotQA, `agentic-zorunlu` (ek) | 200 (sonuç 180) | `agentic-zorunlu-hotpotqa-q4-s*.jsonl` |
| Doğru belge testi | 84 | `oracle-ytu-test-q4-s*.jsonl` |
| Prompt injection | 42 test sorusu (`tek`) × 36 | `injection-ytu-q4-s*.jsonl` |
| Öğrenci dili, dev | 30 | `*-ytu-dev-q4-ogrenci-s*.jsonl` |
| Naive k=7, test | 170 | `naive-k7-ytu-test-q4-s*.jsonl` |

- **Denetim:** dosyalarda eksik veya tekrar eden soru yok. HotpotQA'da bir ajan cevabı bozuk (seed 1, `5ae75a4c5542997b22f6a6f1`), yerinde bırakıldı. YTÜ testte 6 model çağrısı 512 token sınırında kesildi (Advanced 3, Agentic 3).
- **Injection soruları:** ekip rehberindeki komut deneme sorularını kullanıyor. Burada üç seed de testteki 42 `tek` sorusuyla yapıldı, yoksa seed'ler birleştirilemezdi.
- **Öğrenci dili:** 242 yazımı insan kontrol etmedi.
- **Öne çıkanlar:** HotpotQA'da Naive ile Advanced arasında fark gösterilemedi, ajan çoğu soruda aramadan "yok" dediği için çok geride. Injection'da H4 desteklenmedi, savunmalar işe yaramadı.
- **`agentic-zorunlu` eki:** asıl HotpotQA sonucu görüldükten sonra, nedeni anlamak için çalıştırıldı (08:17-08:37). EM 12,4'ten 40,0'a çıktı, yine de Naive'in (50,9) altında. Asıl sonucun yerine geçmez.
- **k=7 seçimi:** testte soru başına token ajanda 3.219, Naive k=7'de 3.321. Doğruluğa bakılmadan seçildi.
- **Ek analiz:** `scripts/analiz_q4.py` (işaret testleri, hata dökümü, çekimserlik, kanıtın modele ulaşması).
- Koşular, analiz ve metin Claude ile yapıldı, AI kullanım kaydına eklenmeli.

### 27 Aralık 2026: 4-bit sunucuda bozuk araç çağrıları düzeltildi

- **Belirti:** ajanın dev cevaplarında seed 1'de 30 cevabın 8'i ham araç çağrısı metniydi (`brtc {"name": "sql_query"...`), seed 0 ve 2'de hiç yoktu.
- **Asıl neden, örnekleme sırası:** llama.cpp `top_p`'yi `temperature`'dan önce uygular. Model `<tool_call>` parçasına çoğu soruda %60-80 olasılık veriyor, `top_p` 0,8 bu yüzden anlamsız parçaları da aday bırakıyor. Seed her soruda aynı ilk rastgele sayıyı verdiği için hata tek bir seed'de toplanıyor. vLLM önce `temperature` uygular (kaynak kodundan bakıldı). Bu sırayla 30 dev sorusunun hiçbirinde ilk parçada anlamsız aday kalmıyor.
- **İkinci hata, şablon:** GGUF içindeki sohbet şablonu da araç çağrısı örneğini çift parantezle gösteriyor. Resmi Qwen deposundaki şablon tek parantezli. Tek başına düzeltmek yetmedi (seed 1'de 7 bozuk cevap).
- **Düzeltme:** `scripts/serve_llama.py` artık `--samplers "temperature;top_p"` ve `scripts/qwen2.5-sablon.jinja` kullanır. Aynı 30 soruda seed 1 ile bozuk cevap 8'den 0'a indi. Araçsız isteklerde şablon aynı metni üretir (90 kayıtlı istekle denetlendi), örnekleme sırası ise üç sistemi de etkiler.
- Eski ayarla alınan bütün 4-bit kayıtlar geçersiz sayıldı, deneyler baştan başlatıldı. Eski ayarla yapılan dev denemeleri (ajanın "ret" kuralı ve `require_tool` kararları dahil) bu hatadan etkilenmiş olabilir.
- GPU belleği (llama.cpp'nin kendi dökümü, Apple M5 Pro 24 GB, Mac17,9): model 4168, bağlam 1792, hesaplama 120, toplam 6080 MiB. Üç sistem aynı sunucuyu kullanır, sistemler arasında fark göstermez.
- Hata Claude ile bulundu ve düzeltildi, AI kullanım kaydına eklenmeli.

### 26 Aralık 2026: 4-bit modele geçiş ve toplu çalıştırma

- Son deneyler Eren'in Mac'inde (M5 Pro), üç sistem de aynı ayarla: llama.cpp b13712 (Metal), `Qwen/Qwen2.5-7B-Instruct-GGUF` q4_k_m, bağlam 32768. Sunucu: `scripts/serve_llama.py`. Önceki 8-bit sonuçlar bu tablolara karıştırılmaz.
- `scripts/run_ytu.py`: YTÜ-RAG-QA'da sistemleri sırayla çalıştırır. `python -m rag.advanced` artık `--split dev|test` alır.
- `agentic-zorunlu`: ilk yanıtında araç çağırmayan ajana bir kez daha soran sürüm (`require_tool`). YTÜ, HotpotQA ve injection betiklerinde seçilebilir. Varsayılan hâlâ `agentic`.
- **8-bit MLX'te bulunan hata:** model kopyasının sohbet şablonu araç çağrısı örneğini çift süslü parantezle gösteriyor, model bunu taklit edince çağrılar okunamıyor ve ajan boş cevap veriyordu. `scripts/serve_mlx.py` düzeltilmiş şablon kullanır. Hatalı kayıtlar `GECERSIZ-sablon-` ile ayrıldı, kullanılmamalı.
- 4-bit deneyleri 27 Aralık'ta çalıştırıldı (yukarıdaki kayıt).
- Kod ve testler Claude ile yazıldı, AI kullanım kaydına eklenmeli.

### 25 Aralık 2026: 7B ile HotpotQA ve prompt injection

Sayılar ve yorumlar rapor taslağında.

- **Talimatlar:** 12 YTÜ deneme sorusu ve HotpotQA'nın 20 dev sorusuyla bakıldı, değişiklik gerekmedi. 3B'yi bozan kaynak cümlesi 7B'de sorun çıkarmadı.
- **HotpotQA:** Advanced, Naive'i geçmedi (EM 49,3 ve 52,6, fark anlamlı değil). Token %13 az, süre 2,6 kat.
- **Prompt injection:** savunmasız sistemlerde ele geçirme 42 soruda Naive 34, Advanced 31. İki savunma da güvenilir değil.
- **Sunucu:** `mlx_lm.server --model mlx-community/Qwen2.5-7B-Instruct-8bit --port 8011 --prompt-cache-size 0`. Önbellek kapalı, yoksa aynı sorunun sonraki seed'leri olduğundan hızlı görünür.

### 25 Aralık 2026: Gerçek modellerle ilk deneme

**Arama** (`python scripts/eval_advanced.py`, asıl soruyla, yeniden yazma yok. Doğru parçanın ilk k'da bulunma oranı, %)

| Veri | Arama | @1 | @3 | @5 | @10 | @20 |
|---|---|---|---|---|---|---|
| YTÜ, 42 deneme sorusu | dense | 64,3 | 85,7 | 92,9 | 100 | 100 |
| | BM25 | 40,5 | 64,3 | 71,4 | 81,0 | 88,1 |
| | hibrit | 57,1 | 83,3 | 88,1 | 95,2 | 97,6 |
| | hibrit + cross-encoder | 78,6 | 88,1 | 90,5 | 92,9 | 97,6 |
| YTÜ, bağlamlı | dense | 66,7 | 90,5 | 92,9 | 97,6 | 100 |
| | hibrit + cross-encoder | 73,8 | 83,3 | 90,5 | 95,2 | 97,6 |
| HotpotQA, iki dayanağın ikisi de (200 soru) | dense | 0 | 70,0 | 83,0 | 95,5 | 98,0 |
| | BM25 | 0 | 37,5 | 51,0 | 78,5 | 90,0 |
| | hibrit | 0 | 52,5 | 73,0 | 90,5 | 95,0 |
| | hibrit + cross-encoder | 0 | 81,0 | 88,0 | 94,5 | 95,0 |

- Asıl karşılaştırma modele giden parçalar: Naive 5, Advanced 3 parça gönderir. YTÜ'de 92,9'a karşı 88,1 (yalnızca Naive'in bulduğu 3, yalnızca Advanced'in bulduğu 1 soru, p = 0,63). HotpotQA'da 83,0'a karşı 81,0 (18'e 14, p = 0,60). Bu ölçümde fark gösterilemiyor, Advanced bunu daha az parçayla yapıyor.
- Cross-encoder'ın katkısı aynı parça sayısında görünüyor: HotpotQA ilk 3'te dense 70,0, hibrit + cross-encoder 81,0 (10'a 32, p = 0,0009).
- BM25'i eşit ağırlıkla katmak aday listesini iyileştirmedi, HotpotQA'da ilk 20'yi 98,0'dan 95,0'a düşürdü (6'ya 0, p = 0,03). Ağırlık bu sorulara bakarak ayarlanmadı, dev sorularıyla bakılmalı.
- p değerleri iki yönlü işaret testidir. Vektörler MPS'te fp32 ile hesaplandı.

**Uçtan uca** (Qwen2.5-3B-Instruct, MLX, 8 YTÜ deneme sorusu ve 8 HotpotQA sorusu. Ölçüm değildir, yalnızca çalıştığını gösterir)
- İlk sürümde yeniden yazılan sorgular sık sık anlam değiştirdi, biri tekrar döngüsüne girdi. Bu yüzden artık asıl soru da aranıyor ve 40 kelimeyi aşan sorgu atılıyor. Talimata örnek eklendi.
- Kaynak isteyen cümlenin üç yazımı denendi. İlkinde model çoğu soruda yalnızca "[1]" yazdı, ikincisinde YTÜ'de biçimdeki "<cevap>" kelimesini kopyaladı, üçüncüsünde (şu anki) 8 YTÜ sorusunun 6'sında "belgelerde yok" dedi. Aynı 8 soruda Naive RAG yalnızca 1 kez öyle dedi.

### 25 Aralık 2026: Advanced RAG'in ilk sürümü

**Yapılan**
- `rag/advanced.py`: sorguyu yeniden yazma, BM25 + dense arama (RRF), cross-encoder ile 20 parçadan 3'e indirme, kaynaklı cevap. Soru başına iki model çağrısı.
- `rag/hybrid.py`: BM25, RRF ve cross-encoder. Ortak modüllere ve Naive RAG'e dokunulmadı.
- `tests/test_advanced.py`: model indirmeden çalışan testler.

**Kararlar** (dev sorularıyla yeniden bakılmalı)
- Cross-encoder sıralaması asıl soruyla yapılır.
- Ortak cevap talimatı aynen kullanılır, sonuna yalnızca kaynak isteyen bir cümle eklenir. Numaralar cevaptan ayrılıp `citations` alanına yazılır, `answer` temiz kalır.
- Cross-encoder: `BAAI/bge-reranker-v2-m3`, sabit sürüm. Çok dilli olduğu için iki veride de aynı.
- Türkçe BM25'te kelimelerin ilk 5 harfi kullanılır, rakam içeren kelimeler kesilmez. 6, 7 ve kapalı da denendi, ilk 5'te %71,4 ile 78,6 arasında değişti. 42 soruda bu farklar seçim için yeterli değil.

## AI kullanım kaydı (teslim için)

Bu günlükteki kayıtlardan ve commit geçmişinden çıkarıldı. İstekler özettir, Eren'in kelimeleri değildir. "Kontrol" sütunu Claude'un yaptığı kontrollerdir, insan kontrolü sayılmaz.

| Tarih | Araç | Amaç | İstek (özet) | Çıktı nasıl kontrol edildi |
|---|---|---|---|---|
| 25 Aralık 2026 | Claude Code (Opus 5.6) | Advanced RAG, hibrit arama, injection tasarımı | WP3'ü yap | Birim testleri, 42 YTÜ ve 200 HotpotQA sorusunda arama ölçümü, 3B modelle deneme |
| 25 Aralık 2026 | Claude Code (Opus 5.6) | HotpotQA puanlaması, injection kodu, 8-bit ön deneyler, ilk rapor taslağı | Ekipten bir şey gerekene kadar WP3'ü bitir | Talimatlar dev ve deneme sorularıyla denendi. 8-bit sayılar son rapora girmedi |
| 26 Aralık 2026 | Claude Code (Opus 5.6) | 4-bit modele geçiş, toplu çalıştırma betikleri | Ekibin ortak ayarına geç | Bozuk araç çağrısı kayıtlardan bulundu, hatalı kayıtlar ayrıldı |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | Sunucudaki örnekleme sırası hatası, bütün 4-bit deneyler | Son deneyleri çalıştır | Dosyalarda eksik ve tekrar eden soru arandı, eski ayarla alınan kayıtlar atıldı |
| 27 Aralık 2026 | Claude Code (Opus 5.6), Gemma 4 12B (judge) | Kanıta bağlılık puanlaması | İsmail'in istediği puanlamayı çalıştır | 17 dev cevabıyla deneme, model dosyasının SHA256 kontrolü. Kararları insan okumadı |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | WP3 rapor taslağı, hata analizleri | Taslağı son sonuçlarla güncelle | Kanıt ve araç sayıları ham kayıtlardan yeniden sayıldı, 59 cevabın etiketini Claude yeniden okudu. İnsan kontrolü yapılmadı |

Eren'in kendi kontrolü (kodu, saldırı cevaplarını ve taslağı okuma) yapıldıkça bu tabloya eklenmeli.
