# Eren'in çalışma günlüğü

WP3: Advanced RAG, HotpotQA, güvenlik ölçümü ve çok adımlı soruların hata analizi. Branch: `eren`.

## Şu anki durum

| Parça | Durum |
|---|---|
| Advanced RAG (`rag/advanced.py`, `rag/hybrid.py`) | Hazır, talimatlar donduruldu |
| HotpotQA (`scripts/run_hotpotqa.py`, `rag/hotpot_eval.py`) | Naive ve Advanced 8-bit modelle bitti. 4-bit ile üç sistem yeniden çalıştırılacak |
| Prompt injection (`rag/injection.py`) | Deneme sorularıyla 8-bit pilot bitti. 4-bit ile, Agentic dahil yeniden çalıştırılacak |
| Rapor | WP3 bölümünün İngilizce taslağı: [wp3-report-draft.md](wp3-report-draft.md) |

## Diğer sistemler için

- **Agentic'i güvenlik deneyine eklemek:** `rag/injection.py` içindeki `SYSTEMS`'e bir satır. Sistem `defense` parametresini almalı, talimatı `system_prompt(corpus, defense)` ile, belge metnini `document_text(metin, defense)` ile üretmeli (`rag/prompts.py`) ve `llm` adımlarına `messages` yazmalı.
- **Agentic'i HotpotQA'ya eklemek:** `scripts/run_hotpotqa.py` içindeki sistem listesine bir satır. Puanlama aynı kayıt biçimini okur.
- `rag/prompts.py` ve `rag/naive.py` dosyalarına `defense` parametresi eklendi. Varsayılan "yok", modele giden metin ve kayıtlardaki ayarlar eskisiyle aynı.

## Açık konular

- Ekip, Advanced RAG'deki kaynak isteyen cümleyi onaylamalı.
- HotpotQA'nın ilk 20 sorusu dev sayıldı, sonuçlar kalan 180 sorudandır. Agentic de aynı ayrımı kullanmalı.
- Sonuçlar 8-bit modelle (`mlx-community/Qwen2.5-7B-Instruct-8bit`, MLX) alındı. Üç sistem de aynı modelle çalışmalı, vLLM sonuçlarıyla karıştırılmamalı.

## Kayıtlar

### 26 Aralık 2026: 4-bit modele geçiş ve toplu çalıştırma

- Son deneyler Eren'in Mac'inde (M5 Pro), üç sistem de aynı ayarla: llama.cpp b13712 (Metal), `Qwen/Qwen2.5-7B-Instruct-GGUF` q4_k_m, bağlam 32768. Sunucu: `scripts/serve_llama.py`. Önceki 8-bit sonuçlar bu tablolara karıştırılmaz.
- `scripts/run_ytu.py`: YTÜ-RAG-QA'da sistemleri sırayla çalıştırır. `python -m rag.advanced` artık `--split dev|test` alır.
- `agentic-zorunlu`: ilk yanıtında araç çağırmayan ajana bir kez daha soran sürüm (`require_tool`). YTÜ, HotpotQA ve injection betiklerinde seçilebilir. Varsayılan hâlâ `agentic`.
- **8-bit MLX'te bulunan hata:** model kopyasının sohbet şablonu araç çağrısı örneğini çift süslü parantezle gösteriyor, model bunu taklit edince çağrılar okunamıyor ve ajan boş cevap veriyordu. `scripts/serve_mlx.py` düzeltilmiş şablon kullanır. Hatalı kayıtlar `GECERSIZ-sablon-` ile ayrıldı, kullanılmamalı.
- 4-bit deneyleri henüz çalıştırılmadı.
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
