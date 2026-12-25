# Mert'in çalışma günlüğü

WP2: Agentic RAG, SQL aracı, verimlilik ölçümü ve SQL sorularının hata analizi. Branch: `mert` (`eren` üzerine kurulu).

## Şu anki durum

| Parça | Durum |
|---|---|
| Agentic RAG (`rag/agentic.py`), araçlar (`rag/tools.py`) | Yazıldı, birim testleri geçiyor. 7B modelle ve e5 indeksiyle denenmedi |
| HotpotQA ve prompt injection'a bağlantı | Kod hazır, çalıştırılmadı |
| Verimlilik ölçümü (token, gecikme, adım, GPU) | Kayıtlarda token, gecikme, adım ve araç çağrısı var. Tablo kodu ve GPU belleği yok |
| SQL sorularının hata analizi | Sorular bekleniyor |

## Tasarım

- **Döngü:** LangGraph'ta iki düğüm, model ve araçlar. Bir adım bir model çağrısıdır. En fazla 8 adım, son cevap dahil.
- **Bitiş nedenleri** (`stop_reason`): `cevap`, `tekrar` (bütün çağrılar daha önce yapılmış), `belge-siniri` (araç çıktıları 40.000 karaktere yaklaştı), `adim-siniri`. Son üçünde model, araçlar kapalıyken bir kez daha çağrılır ve topladığıyla cevap verir.
- **Hatalar:** bozuk SQL, bozuk JSON veya olmayan araç modele hata olarak döner ve `steps` içinde görünür.
- **SQL:** dosya salt okunur açılır, SELECT dışındaki her şey (ATTACH ve PRAGMA dahil) reddedilir. En fazla 30 satır döner, sonsuz sorgu kesilir.
- **Kayıt:** `llm` adımlarındaki `messages` yalnızca o adımda eklenen mesajlardır. `shown_ids`, modele gösterilen bütün parçalardır.

## Ortak kodda değişenler

- `rag/llm.py`: `chat` isteğe bağlı `tools` alır. Verilmezse istek eskisiyle aynı.
- `rag/hotpot_eval.py`: birden çok arama yapan sistemde dayanaklar bütün aramalardan sayılır. Üç sistem verilirse işaret testi her ikili için yazılır.
- `rag/injection.py` ve `scripts/run_hotpotqa.py`: Agentic eklendi ve varsayılan listeye girdi.

## Ekibin onaylaması gerekenler

- **Arama:** `search_docs`, Naive ile aynı dense ilk 5'i kullanır. Böylece Naive ile fark yalnızca ajandan gelir. Advanced'in hibrit araması kullanılmıyor.
- **Tarih:** `get_date` hep 2026-12-25 Cuma döner. "Bugün" veya "yarın" geçen sorular bu tarihe göre yazılmalı.
- **Sunucu:** Agentic için bağlam uzunluğu 32768 olmalı. Karşılaştırma için üç sistem de aynı sunucu ayarıyla çalışmalı.

## Kayıtlar

### 25 Aralık 2026: Agentic RAG'in ilk sürümü

- **Duman testi:** Qwen2.5-1.5B-Instruct (transformers, fp16) ve e5 yerine BM25 ile 5 soru. Ölçüm değildir. Araç çağrısı, araç sonucu ve cevap zinciri çalıştı.
- **Görülen:** 1.5B, 5 sorunun 3'ünde hiç araç çağırmadan cevap verdi. Sınav tarihi sorusunda `sql_query` yerine `search_docs` çağırdı ve yanlış cevapladı. `sql_query` gerçek modelle hiç çalışmadı, yalnızca birim testlerinde denendi. Talimat bu küçük modele göre değiştirilmedi, 7B ve dev sorularıyla bakılmalı.
- **Araç tanımları:** YTÜ'de yaklaşık 800 token, her adımda yeniden gönderilir. Agentic'in maliyetine dahildir.
- Kod ve testler Claude ile yazıldı, AI kullanım kaydına eklenmeli.
