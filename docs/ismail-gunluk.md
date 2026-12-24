# İsmail'in çalışma günlüğü

Ekip arkadaşları ve onların agent'ları için: `ismail` branch'inde ne yapıldı, neden öyle yapıldı, ne eksik. Kod değiştirmeden önce "Şu anki durum" ve "Uyulması gerekenler" bölümlerini okuyun.

**Nasıl tutulur:** `ismail` branch'inde her adım ayrı commit edilir ve aynı commit'te günlüğe yazılır (en yeni üstte). Durum, kurallar veya açık konular değiştiyse o bölümler de güncellenir. Depo herkese açıktır: buraya veri, kişisel bilgi veya anahtar yazılmaz.

## Şu anki durum

Son güncelleme: 24 Aralık 2026

| Parça | Durum | Nerede |
|---|---|---|
| Veri indirme, temizleme, parçalama | Hazır | `scripts/`, [data/README.md](../data/README.md) |
| SQLite veritabanı (`ytu.db`) | Hazır | `scripts/build_db.py` |
| Ortak metin araması | Hazır | `rag/search.py`, `rag/embedding.py` |
| Ortak model istemcisi, talimat, kayıt | Hazır, vLLM ile denenmedi | `rag/llm.py`, `rag/prompts.py`, `rag/runs.py` |
| Contextual retrieval | Hazır, varsayılan olarak kapalı | `scripts/build_contexts.py`, `rag/search.py` (`contextual=True`) |
| Naive RAG | Hazır | `rag/naive.py` |
| YTÜ-RAG-QA soruları (yaklaşık 200, elle) | Başlamadı | |
| Ölçüm kodu (doğruluk, LLM judge) | Başlamadı | |
| Advanced RAG | Başlamadı | |
| Agentic RAG, SQL aracı | Başlamadı | |

Kurulum ve komutlar: [README.md](../README.md).

## Uyulması gerekenler

- **Parça kimlikleri sabittir.** Soruların kanıtları `chunk_id` ile yazılacak (ör. `yo-098#m12`). `scripts/clean_corpus.py` içindeki bölme kuralları değişirse bu bağlar kopar.
- **Model, embedding ve veri üç sistemde aynıdır.** Yeni sistemler `load_retriever`, `LLM` ve `rag/prompts.py` üzerinden çalışmalı, kendi kopyalarını kurmamalı.
- **Contextual retrieval açılacaksa üç sistemde birden açılır.** Yoksa farkın mimariden mi indeksten mi geldiği anlaşılmaz. Kayıtlardaki `contextual` alanı hangisinin kullanıldığını gösterir.
- **Veri dosyaları depoya konmaz.** `.gitignore` `data/` klasörünü dışarıda tutar. Veri betiklerle üretilir.
- **Ekipte herkes aynı veri sürümünü kullanmalı.** Site sonradan değişirse betikler farklı parçalar üretebilir. En güvenlisi, hazır dosyaları (`ytu-temiz-veri-v1.zip`) İsmail'den alıp depo kökünde açmaktır, dosyalar `data/` altına yerleşir. Kontrol: `shasum -a 256 data/processed/ytu_chunks.jsonl` şunu vermeli: `8310e0144025e0f0951abd01338563f8e09c1bca76529310c92564c14c158294`
- **Test sorularını insanlar yazar.** `scripts/deneme_sorulari.jsonl` Claude tarafından yazıldı, yalnızca aramayı denemek içindir. YTÜ-RAG-QA setine katılmaz.
- **Talimat (prompt) yalnızca dev sorularıyla ayarlanır,** test sorularıyla değil.

## Açık konular

- vLLM için GPU nereden bulunacak? Belli değil. Kod başka bir OpenAI uyumlu sunucuyla da çalışır.
- SQL aracı yalnızca Agentic RAG'de olduğu için SQL sorularında kazanması baştan bellidir. Öneri: SQL sorularının sonucunu ayrı raporlamak. Ekip karar vermedi.
- Öneride "küçük sentetik veritabanı" yazıyor. Bizimki gerçek ders ve sınav verisi içeriyor, yalnızca derslik kapasiteleri uydurma. Ekip onaylamalı.
- YÖ-007, YÖ-014, YÖ-097, YÖ-103 ve DD-007'nin metni asıl belgeyle bire bir doğrulanamadı. Bunlardan soru yazarken asıl belgeye de bakın.

## Kayıtlar

### 24 Aralık 2026: Contextual retrieval

**Yapılan**
- 799 YTÜ parçasının her birine 1-2 cümlelik Türkçe bağlam yazıldı (ortanca 29 kelime): `data/processed/ytu_chunks_contextual.jsonl`. Eski `ytu_chunks.jsonl` olduğu gibi duruyor.
- Aramaya `contextual` seçeneği eklendi: `load_retriever("ytu", contextual=True)` ve betiklerde `--contextual`. Bağlamlı ve bağlamsız indeks ayrı klasörlerde. Kapalıyken arama eskisi gibi çalışır.
- `scripts/eval_search.py --contextual` ikisini aynı sorularla yan yana ölçer.
- Yeni test: bağlam modele giden metne karışmıyor, veri sürümü değişirse eski bağlamlar reddediliyor.

**Kararlar**
- Bağlamları Claude Haiku yazdı (Claude Code alt agent'ları, `haiku` seçeneği, 24 Aralık 2026). İsmail Haiku veya Sonnet istedi. Haiku seçildi: ilk 41 bağlam örneklenip okundu ve yeterli bulundu. API anahtarı veya ek ücretli servis kullanılmadı.
- Talimat: `scripts/baglam_talimati.md`. Her model kendi belgelerinin tamamını okudu. Deneme soruları gösterilmedi.
- Bağlam yalnızca aranan metne eklenir, cevap yazan modele gitmez. Parça kimlikleri değişmez, sorulara yazılan kanıtlar bozulmaz.
- HotpotQA'ya eklenmedi: oradaki her paragraf zaten tek başına bir belge.

**Denetim**
- 799 parçanın hepsinde bağlam var, hepsi birbirinden farklı. Bağlamlardaki sayılar belgeyle otomatik karşılaştırıldı, belgede olmayan sayı çıkmadı. Bütün metinler tek tek okunmadı.
- Dosya kontrolü: `shasum -a 256 data/processed/ytu_chunks_contextual.jsonl` şunu vermeli: `90af98c0fe4e4bf9fc4acc18b281fbfdd4ce79b0892ab4bf6c3178ea13e872fc`

### 24 Aralık 2026: Tek branch ve bu günlük

- İsmail'in işi artık tek branch'te toplanıyor: `ismail`. Her iş için ayrı branch açılmıyor.
- PR 3'teki iş bu branch'e taşındı, yerine PR 4 açıldı.
- İşi `main` veya `ismail` içinde olan iki eski branch GitHub'dan silindi: `claude/project-thread-9rwqb0` ve `claude/project-thread-f686y2`.

### 24 Aralık 2026: Ortak metin araması ve Naive RAG

**Yapılan**
- Dense arama: 799 YTÜ parçası ve 1.993 HotpotQA paragrafı. Bütün vektörlere bakan kesin kosinüs araması. Veri az olduğu için FAISS gibi bir kütüphane yok.
- Naive RAG: ilk 5 parça ve tek model çağrısı. Her çalıştırmanın bütün adımları JSONL olarak kaydediliyor.
- 4 birim test (`python -m pytest tests`).

**Kararlar**
- Embedding: önerideki iki adaydan `multilingual-e5-large`. Doğru parça ilk 5'te: YTÜ'de ikisi de %92,9 (42 deneme sorusu). HotpotQA'da iki dayanağın ikisi de: e5 %83,5, bge-m3 %75,0. Tam tablo README'de.
- Varsayılan üretim ayarları: `temperature=0.7`, `top_p=0.8`, `max_tokens=512`. Öneri, seed 0, 1, 2 ve sıfırdan büyük sıcaklık istiyor.
- Model istemcisi başarısız çağrıyı kendiliğinden yeniden denemez, çünkü gecikme ölçümünü bozar. Toplu çalıştırma yarıda kalırsa aynı komutla sürer.

**Görülenler**
- Qwen2.5-7B-Instruct'ın 4-bit sürümüyle (CPU, llama.cpp) 11 YTÜ sorusu denendi. Cevapları Claude okuyarak değerlendirdi: 6 doğru, 3 kısmen doğru, 2 yanlış. Bu bir ölçüm sonucu değildir, yalnızca çalıştığını gösterir.
- "Final sınavını kaçıran öğrenciye mazeret hakkı veriliyor mu?": doğru madde (`yonetmelik-lisans#m30`) geldi ama model yanıldı. Madde "final" yerine "yarıyıl sonu sınavı" diyor, neden bu olabilir.
- "Diplomamı kaybettim": arama diploma maddesi yerine diploma eki maddesini getirdi, cevap da yanlış oldu.
- HotpotQA'da model, meslek soran bir soruya "No" dedi. Talimattaki "yes or no" ifadesi buna yol açmış olabilir, dev sorularıyla bakılmalı.

### 22 Aralık 2026: Temizleme, parçalama ve veritabanı (PR 2)

**Yapılan**
- Belgeler temizlendi, maddelere ve başlıklara göre 799 parçaya bölündü (`ytu_chunks.jsonl`).
- SQLite veritabanı: 98 ders, 303 müfredat satırı, 115 sınav, 81 ders programı satırı, 129 takvim olayı, 18 derslik.
- 28 otomatik denetim (`scripts/check_data.py`), hepsi geçti.
- Tam akademik takvimler ve lisansüstü mevzuat eklendi. İlk aktarımda YÖ-098'de bozulan satırlar düzeltildi.

**Kararlar**
- Eski dönem belgeleri silinmedi, arama dışında tutuldu.
- Ders ve sınav saatleri yalnızca veritabanında. Metinde de olsalar SQL sorularını düz arama çözebilirdi.
- İçeriği yazılmamış 69 ders yalnızca veritabanında. Ders içeriği soruları kalan 29 dersten yazılmalı.
- YZM2041, YZM3012, YZM4012 ve YZM4240 kodları ikişer farklı derse ait. Birleştirmelerde koda değil `ders_id` alanına bakın.

### 22 Aralık 2026: Veri toplama (PR 1)

**Yapılan**
- YTÜ mevzuatı, akademik takvim, Yapay Zeka ve Veri Mühendisliği bölüm sitesi ve Bologna'daki 98 ders indirildi.
- HotpotQA'dan tekrarlanabilir 200 soru seçildi (160 bridge, 40 comparison). Genelleme testi içindir, YTÜ verisiyle karıştırılmaz.

**Bilinmesi gerekenler**
- Lisans yönetmeliği betikle inmeyebilir (sunucu zaman aşımı). Elle indirme adımı `data/README.md` içinde.
- Aday adlarını içeren iki yüksek lisans sınıf listesi bilerek alınmadı.
