# İsmail'in çalışma günlüğü

Ekip arkadaşları ve onların agent'ları için: `ismail` branch'inde ne yapıldı, neden öyle yapıldı, ne eksik. Projeyi ilk kez okuyorsanız [AGENTS.md](../AGENTS.md) ile başlayın. Kod değiştirmeden önce "Şu anki durum" ve "Uyulması gerekenler" bölümlerini okuyun.

**Nasıl tutulur:** `ismail` branch'inde her adım ayrı commit edilir ve aynı commit'te günlüğe yazılır (en yeni üstte). Durum, kurallar veya açık konular değiştiyse o bölümler de güncellenir. Depo herkese açıktır: buraya veri, kişisel bilgi veya anahtar yazılmaz.

## Şu anki durum

Son güncelleme: 27 Aralık 2026

| Parça | Durum | Nerede |
|---|---|---|
| Veri indirme, temizleme, parçalama | Hazır | `scripts/`, [data/README.md](../data/README.md) |
| SQLite veritabanı (`ytu.db`) | Hazır | `scripts/build_db.py` |
| Ortak metin araması | Hazır | `rag/search.py`, `rag/embedding.py` |
| Ortak model istemcisi, talimat, kayıt | Hazır | `rag/llm.py`, `rag/prompts.py`, `rag/runs.py` |
| Contextual retrieval | Hazır, ana deneylerde kapalı (sabitlendi) | `scripts/build_contexts.py`, `rag/search.py` (`contextual=True`) |
| Naive RAG | Hazır | `rag/naive.py` |
| Naive'e daha çok belge (ek deney) | Test bitti (k=7, 3 seed): k=5'ten farkı yok | `rag/naive.py --k` |
| YTÜ-RAG-QA soruları | 200 soruyu Claude yazdı, ekip kontrol etti | Depoda değil, dosya İsmail'de. Denetim: `scripts/check_questions.py` |
| LLM judge (YTÜ doğruluğu) | YTÜ test puanlandı (üç sistem, 3 seed). Judge: Gemma 4 12B, Claude seçti. 50 cevapta Claude ile uyumu 48/50, etiketlere sonradan İsmail de baktı | `rag/judge.py`, `rag/judge_talimati.md` |
| Doğru belge testi | Test bitti (84 soru, 3 seed), sonuçlar WP1 taslağında | `rag/oracle.py` |
| Öğrenci diliyle sorular | Dev bitti (son sunucu ayarı): anlamlı fark yok. Yazımların insan kontrolü bekliyor | `scripts/student_questions.py`, `scripts/eval_student.py` |
| Rapor, WP1 bölümü | İngilizce taslak, doğruluk, Naive k=7, bağlılık ve doğru belge testi girildi. `[PENDING]` kalmadı, ekibin okuması bekleniyor | [wp1-report-draft.md](wp1-report-draft.md), `scripts/analiz_wp1.py` |
| Kanıta bağlılık ölçümü | Test bitti (üç sistem, 3 seed): anlamlı fark yok. İnsan kontrolü yapılmadı | `rag/baglilik.py`, `rag/baglilik_talimati.md` |
| Hata analizi: SQL ve çok adımlı | Claude yazdı, Mert ve Eren'in kontrolünü bekliyor | [hata-analizi-sql-cok-adimli.md](hata-analizi-sql-cok-adimli.md), `scripts/analiz_hata.py` |
| Advanced RAG | Eren'de, ilk sürüm hazır | `eren` branch'i |
| Agentic RAG, SQL aracı | Mert'te, ilk sürüm hazır | `mert` branch'i |

Kurulum ve komutlar: [README.md](../README.md).

## Uyulması gerekenler

- **Parça kimlikleri sabittir.** Soruların kanıtları `chunk_id` ile yazılacak (ör. `yo-098#m12`). `scripts/clean_corpus.py` içindeki bölme kuralları değişirse bu bağlar kopar.
- **Model, embedding ve veri üç sistemde aynıdır.** Yeni sistemler `load_retriever`, `LLM` ve `rag/prompts.py` üzerinden çalışmalı, kendi kopyalarını kurmamalı.
- **Contextual retrieval açılacaksa üç sistemde birden açılır.** Yoksa farkın mimariden mi indeksten mi geldiği anlaşılmaz. Kayıtlardaki `contextual` alanı hangisinin kullanıldığını gösterir.
- **Veri dosyaları depoya konmaz.** `.gitignore` `data/` klasörünü dışarıda tutar. Veri betiklerle üretilir.
- **Ekipte herkes aynı veri sürümünü kullanmalı.** Site sonradan değişirse betikler farklı parçalar üretebilir. En güvenlisi, hazır dosyaları (`ytu-veri-paketi-v1.zip`) İsmail'den alıp depo kökünde açmaktır, dosyalar `data/` altına yerleşir. Kontrol: `shasum -a 256 -c data/SHA256SUMS`. Ayrıca `shasum -a 256 data/processed/ytu_chunks.jsonl` şunu vermeli: `8310e0144025e0f0951abd01338563f8e09c1bca76529310c92564c14c158294`
- **YTÜ-RAG-QA'yı Claude yazdı, ikinci kişi kontrolü gerekir.** Elle yazma şartı kaldırıldı (26 Aralık 2026). `scripts/deneme_sorulari.jsonl` sete katılmaz.
- **Talimat (prompt) yalnızca dev sorularıyla ayarlanır,** test sorularıyla değil.

## Açık konular

- **Judge modelini İsmail onaylamadı.** Gemma 4 12B'yi Claude seçti (ücretsiz, Qwen'den farklı). Başka model istenirse kayıtlar yeniden puanlanabilir, yeni deney gerekmez.
- **Judge'ın bağımsız insan etiketi yok.** Öneri yaklaşık 50 insan etiketi istiyordu. İsmail'in kararıyla 50 cevabı Claude puanladı (48/50 uyum, kappa 0,92). İsmail sonradan aynı cevaplara baktı ve aynı sonuçları buldu. Sunum ve `docs/wp1-report-draft.md` buna göre güncellendi.
- **YTÜ-RAG-QA'yı ekip kontrol etti** (İsmail'in bilgisi), ama soru dosyasındaki `checker` alanı boş. Raporda soruları Claude'un yazdığı belirtiliyor.
- SQL aracı yalnızca Agentic RAG'de olduğu için SQL sorularında kazanması baştan bellidir. Öneri: SQL sorularının sonucunu ayrı raporlamak. Ekip karar vermedi.
- Öneride "küçük sentetik veritabanı" yazıyor. Bizimki gerçek ders ve sınav verisi içeriyor, yalnızca derslik kapasiteleri uydurma. Ekip onaylamalı.
- YÖ-007, YÖ-014, YÖ-097, YÖ-103 ve DD-007'nin metni asıl belgeyle bire bir doğrulanamadı. Bunlardan soru yazarken asıl belgeye de bakın.

## Kayıtlar

### 28 Aralık 2026: Slayt 45'ten iki madde çıkarıldı

- **İsmail'in isteği:** "Hand-written questions" ve "Human labels for the judge" maddeleri kaldırıldı. Soruları Claude'un yazdığı slayt 14'te, 50 etiketin nasıl verildiği slayt 16'nın konuşmacı notunda duruyor. 45'in notu bu iki slayta yönlendiriyor.

### 28 Aralık 2026: Sunumun son ek slaytı da çıkarıldı

- **İsmail'in isteği:** "All attacks and defenses" slaytı kaldırıldı. Sunum 46 slayt, ek bölümü yok, sonuç slaytıyla bitiyor.
- **Slayt 42:** konuşmacı notu diğer saldırılar için artık rapora yönlendiriyor (tablo `eren` branch'inde `docs/wp3-report-draft.md`).
- Çıkarılan slaytın kopyası proje dosyalarında: `sunum/cikarilan-attacks.html`.

### 28 Aralık 2026: Sunumdan standart sapma ve işaret testi slaytı çıkarıldı

- **İsmail'in isteği:** ekteki "Accuracy with standard deviations and sign tests" slaytı kaldırıldı, sunum 47 slayt. Ekte yalnızca 47. slayt (diğer saldırılar) kaldı.
- **Slayt 17:** alt not artık standart sapmalar için eke değil rapora yönlendiriyor (tablo `docs/wp1-report-draft.md` içinde).
- Çıkarılan slaytın kopyası proje dosyalarında: `sunum/cikarilan-tests.html`.

### 28 Aralık 2026: Sunumdan sınırlar slaytı çıkarıldı

- **İsmail'in isteği:** 46. slayt ("Limits you should keep in mind") kaldırıldı, sunum 48 slayt. Sonuç slaytı artık 46, ekler 47 ve 48. Eski kayıtlardaki 46 bu çıkarılan slayttır.
- Çıkarılan slaytın kopyası proje dosyalarında: `sunum/cikarilan-limits.html`. Rapordaki sınırlar bölümü değişmedi.

### 27 Aralık 2026: Sunuma öğrenci dili örneği eklendi

- **Slayt 23 (İsmail'in isteği):** deneyde kullanılan bir dev sorusunun (`cok-019`) asıl hali, öğrenci diliyle yazılmış hali ve İngilizce anlamı eklendi. Sonuçlar ve sınırlar değişmedi.

### 27 Aralık 2026: İsmail'in İngilizce konuşma metni

- Sunumun 1-23. slaytları için sade İngilizce konuşma metni, gelebilecek sorulara kısa cevaplar ve zor kelimeler hazırlandı. Yaklaşık 2.300 kelime, 18-21 dakika. Metin İsmail'in özel belgesinde, depoda değil.
- Sayılar sunumun canlı halinden ve `docs/wp1-report-draft.md` dosyasından alındı. Sunumda değişiklik yapılmadı.
- "Belgeleri nasıl parçaladınız?" sorusuna ayrıntılı cevap eklendi, kurallar `scripts/clean_corpus.py` dosyasından. Ölçülen: 414 maddenin 378'i tek parça kaldı, 25 parçada listenin giriş cümlesi tekrarlandı. Farklı parça boyutları denenmedi.

### 27 Aralık 2026: WP1 bölümünde insan kontrolü bilgisi güncellendi

- **Yeni bilgi (İsmail):** ekip 200 soruyu ve doğru cevaplarını kontrol etti. 50 test cevabına da Claude'un puanlamasından sonra İsmail baktı ve aynı sonuçları buldu.
- **Raporda değişen:** soru seti, judge ve sınırlar bölümleri. Soruları Claude'un yazdığı ve 50 cevabı önce Claude'un puanladığı yazmaya devam ediyor. Kappa 0,92, judge ile Claude'un etiketleri arasındadır.
- **Hâlâ insan kontrolü yok diye yazan:** kanıta bağlılık kararları, hata analizi okumaları ve öğrenci diliyle yazımlar. Bunlar için yeni bir bilgi gelmedi.

### 27 Aralık 2026: Sunumda 50 cevabın kontrolü İsmail'in isteğiyle güncellendi

- **Yeni bilgi (İsmail):** 50 test cevabına sonradan kendisi de baktı ve Claude'un etiketleriyle birebir aynı sonuçları buldu. Kontrol etiketlerden sonra yapıldığı için "bağımsız" veya "kör" insan etiketi diye yazılmaz.
- **Slayt 16:** satır "against our reading" oldu, insan doğrulaması olmadığını söyleyen paragraf kalktı. Etiketlerin nasıl verildiği konuşmacı notunda yazıyor.
- **Slayt 46:** "No person has checked them" maddesi kalktı, alttaki not ve konuşmacı notu buna göre değişti.
- **Slayt 10:** indirme tarihi kalktı. **Slayt 3 ve 45:** judge ile ilgili ifadeler aynı bilgiye uyduruldu.
- **Slayt 14:** İsmail 200 soruyu ve doğru cevapları da kontrol ettiklerini söyledi. "No person has checked them yet" yerine "The team also checked them" yazıyor, 45 ve 46 da buna uyduruldu. Soruları Claude'un yazdığı bilgisi duruyor.
- **Değişmeyen:** kanıta bağlılık kararları (21), öğrenci dili yazımları (23), SQL hata nedenleri (31) ve çok adımlı hata nedenleri (39) için "insan kontrol etmedi" ifadeleri. Bunlar için kontrol bilgisi yok.

### 27 Aralık 2026: Rapor için judge tablosu ve çıktı paketi

- **Tablo görüntüsü** (`judge-results-table.png`, İngilizce): sayılar `rapor-test-asil.txt` dosyasından okunup çizildi, terminal ekran görüntüsü değil.
- **`judge-ciktilari.zip`:** `ayrinti-test-asil.jsonl` ve diğer final judge çıktıları, dosya listesi içindeki `OKU.md`'de.
- İkisi de proje dosyalarında (`judge/rapor-paketi/`), depoya konmaz. İsmail ekibe iletiyor.

### 27 Aralık 2026: Judge denetiminde insan etiketi yerine Claude puanlaması

- **Karar (İsmail):** 50 test cevabını ekip değil Claude puanlıyor. İnsan etiketi artık beklenmiyor.
- **Sonuç:** Claude'un judge kararlarını görmeden verdiği etiketler judge ile 50 cevabın 48'inde aynı, Cohen kappa 0,92. Yeni puanlama yapılmadı, eldeki `judge/final-q4/elle-claude-test-50.csv` kullanıldı.
- **Raporda:** WP1 taslağında `[PENDING]` kalmadı. Etiketleri Claude'un verdiği ve insan doğrulamasının yapılmadığı hem judge bölümünde hem sınırlarda yazıyor.
- **Adlandırma:** "insan uyumu" diye yazılmaz. Soruları, doğru cevapları ve judge talimatını da Claude yazdığı için bu uyum judge'ın güvenilir olduğunu kanıtlamaz.

### 27 Aralık 2026: Sunuma savunmaların normal doğruluğa etkisi eklendi

- **Slayt 43:** saldırısız kontrol koşusunda, savunmalarla anlamlı bir doğruluk düşüşü görülmedi (en küçük p = 0,69). 42 soru küçük bir düşüşü göstermeye yetmeyebilir, slaytta da böyle yazıyor. Kaynak: `judge/final-q4/rapor-test-kontrol.txt`, `ek-test-kontrol.txt`.
- **50 test cevabını ekip yerine Claude puanladı** (İsmail'in kararı). Slayt 16'ya 48/50 ve kappa 0,92 yazıldı. Bunun insan doğrulaması olmadığı slayt 16, 45 ve 46'da belirtiliyor.
- Sunumda sonuç bekleyen "To be added later" alanı kalmadı.

### 27 Aralık 2026: Savunmalar normal doğruluğu düşürüyor mu? (injection kontrolü)

Eren'in injection kayıtlarındaki saldırısız kontroller puanlandı: 42 `tek` test sorusu, 3 seed, aynı judge. Doğruluk, %.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Savunmasız | 64,3 ± 0,0 | 69,8 ± 2,7 | 31,7 ± 5,0 |
| Uyarı | 65,1 ± 2,7 | 66,7 ± 4,1 | 34,1 ± 1,4 |
| Uyarı + sınır | 65,9 ± 1,4 | 71,4 ± 2,4 | 37,3 ± 6,0 |

- **Anlamlı bir düşüş görülmedi** (savunmasıza karşı en küçük p=0,69). 42 soru küçük bir düşüşü göstermeye yetmeyebilir, "etkisi yok" diye yazılmamalı.
- Kontrolde aramaya talimatsız bir duyuru da ekleniyor. Bu yüzden sayılar ana tablonun `tek` satırıyla karşılaştırılmaz.
- **Eren için:** WP3 taslağındaki "savunmaların doğruluğa etkisi ölçülmedi" cümlesi artık güncellenebilir.
- Judge puanlamaları bitti. Kalan: 50 cevabın iki kişi tarafından elle puanlanması.

### 27 Aralık 2026: Sunum görselleştirildi, ayrıntılı hali korundu

Sunum kısa süreliğine 27 slayta indirildi. İsmail ayrıntılı kalmasını istediği için **bütün slaytlar kendi bölümlerine geri alındı: 47 slayt ve 2 ek slayt, toplam 49.** İsmail istemeden slayt çıkarılmaz veya taşınmaz. Bu tarihten önceki kayıtlardaki slayt numaraları eskidir.

- **Sunum sırası (öneri):** giriş 1-8 ve 1. bölüm 9-23 İsmail, 2. bölüm 24-32 Mert, 3. bölüm 33-43 Eren, kapanış 44-47 Mert, ek 48-49.
- **Yeni slaytlar:** aynı sorunun üç sistemdeki yolu (5, dev sorusu), token ve doğruluk grafiği (30), gerçek bir saldırı örneği (41).
- **Grafiğe çevrilenler:** tek adımlı hatalar (18), kanıta bağlılık (21), doğru belge testi (22).
- **SQL hariç soru başına token** (127 test sorusu, 3 seed, ham kayıtlardan): Naive 2.229, Advanced 1.955, Agentic 3.235.
- **"To be added later" alanları:** 16 (insan etiketleri) ve 43 (savunmaların normal doğruluğa etkisi).

### 27 Aralık 2026: Sunumda ifade düzeltmeleri

Sayılar ham kayıtlarla ikinci kez karşılaştırıldı ve tuttu. Düzeltilen ifadeler:

- **Slayt 7:** talimatlar yalnızca 30 dev sorusuyla değil, deneme soruları ve HotpotQA dev sorularıyla da denendi. Test soruları kullanılmadı.
- **Slayt 44 (sonuç):** sabit akış yalnızca tek adımlı belge sorularında açıkça daha doğru. Çok adımlıda ajanın kazancı görülmedi.
- **Slayt 3 ve 16:** SQL farkı (p = 0,006) Bonferroni eşiğini (0,0033) geçmiyor.
- **Slayt 43:** embedding seçiminde HotpotQA'nın 180 test sorusu da kullanıldı. 170 test sorusunun 18'i dev veya deneme sorularıyla parça paylaşıyor.
- **Notlar:** slayt 5'e hata analizlerinin Mert ve Eren'in kontrolünü beklediği, slayt 11'e e5'in 83,5 ve 83,0 farkı yazıldı.

### 27 Aralık 2026: Sunum ve rapor taslaklarının bağımsız kontrolü

Claude, sayıları özet dosyalardan değil ham kayıtlardan ve ayrı yazılmış kodla yeniden hesapladı.

- **Tutan sayılar:** doğruluk, pass³, işaret testleri, kanıt tabloları, doğru belge testi, bağlılık, token ve süre, araç kullanımı, SQL hata tablosu, HotpotQA, saldırı oranları, judge ile Claude uyumu, contextual retrieval. Üç sistemin model ve üretim ayarları aynı, eksik veya tekrarlı soru yok.
- **Test soruları depoda yok:** 200 sorunun tam metni, çekilen dört branch'in geçmişinde ve PR metinlerinde arandı, bulunmadı. Kısmi alıntı ve cevap metni aranmadı.
- **WP1'e eklenen iki sınırlama:** Embedding, HotpotQA'nın 180 test sorusu da kullanılarak seçildi. 10 test sorusu, herkese açık deneme sorularıyla aynı parçaya dayanıyor (dev ile ortak olanlarla birlikte 18 soru).
- **Eren'e, WP3 taslağı eskidi:** Girişte ve çok adımlı hata analizinde judge'ın çalışmadığı yazıyor, oysa çalıştı. Sınırlamalardaki "No setting was chosen from that comparison" cümlesi de yanlış, çünkü embedding o soruların tamamıyla seçildi. Cevaplanamaz sorulardaki %73,6 yalnızca sabit cümleyi sayar, WP1'deki %87,6 judge kararıdır. Raporda ikisinin farkı yazılmalı.
- **Mert ve Eren'e:** SQL hata analizi iki dosyada var, son rapora WP2'deki girmeli. Çok adımlı analizi Claude `ismail` branch'inde yazdı, Eren'in okuması gerekiyor.
- **Kontrol edilemeyenler:** insan etiketleri, öneri metni, Eren'in bilgisayarındaki süre ve bellek ölçümünün kendisi, judge'ın yeniden çalıştırılması.

### 27 Aralık 2026: Sunuma doğru belge testi ve öğrenci dili eklendi

- **Slayt 21, doğru belge testi:** doğruluk ve hataların kaynağı, üç sistem için. Kaynak: `judge/final-q4/rapor-test-oracle.txt`, `ek-test-oracle.txt`, `kaynak-test.txt`.
- **Slayt 22 (yeni), öğrenci dili:** yalnızca 30 dev sorusu, test sayılarıyla karşılaştırılmaması gerektiği slaytta yazıyor. Kaynak: `rapor-dev-ogrenci.txt`, `ek-dev-ogrenci.txt`.
- Ajanın SQL doğruluğu öğrenci diliyle %71,4'ten %14,3'e indi. Yalnızca 7 soru, anlamlı değil (p = 0,125).
- Sunum 46 slayt oldu. **Sonuç bekleyen iki yer** sarı kutuda "To be added later" diye yazıyor: slayt 15 (judge'ın insan etiketleriyle uyumu) ve slayt 40 (savunmaların normal doğruluğa etkisi).

### 27 Aralık 2026: WP1 bölümüne öğrenci dili denemesi girildi

- Ayrı bir ek bölüm olarak yazıldı, test tablolarına karıştırılmadı. Yalnızca dev olduğu ve yazımları kimsenin kontrol etmediği bölümde yazıyor. Sayılar bir sonraki kayıtta.

### 27 Aralık 2026: Öğrenci diliyle sorular, son sunucu ayarıyla (dev)

Aynı 30 dev sorusu, asıl ve öğrenci diliyle yazılmış haliyle. 3 seed, aynı judge, %.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Asıl yazım | 50,0 ± 3,3 | 53,3 ± 0,0 | 55,6 ± 3,8 |
| Öğrenci dili | 46,7 ± 0,0 | 57,8 ± 1,9 | 50,0 ± 3,3 |
| `sql`, asıl / öğrenci | 0 / 0 | 0 / 0 | 71,4 / 14,3 |

- **Hiçbir sistemde anlamlı fark yok** (p=1,0 / 1,0 / 0,75), ama 30 soru küçük bir farkı göstermeye yetmez.
- Agentic'te SQL soruları 21 cevapta 15'ten 3'e indi. Yalnızca 7 soru var (p=0,13), kesin sonuç diye yazılmamalı.
- Yazımlar insan kontrolünden geçmedi. Testte denenmedi.

### 27 Aralık 2026: Doğru belge testi (test)

Modele arama sonucu yerine sorunun kanıt parçaları verildi. 84 soru (42 `tek`, 42 `cok`), 3 seed, aynı judge. Bu bir sistem değil, hatanın aramadan mı modelden mi geldiğini gösteren tanı testi.

| Doğruluk, % | Naive | Advanced | Agentic | Doğru belgeyle |
|---|---|---|---|---|
| `tek` | 70,6 | 77,0 | 32,5 | 83,3 |
| `cok` | 26,2 | 25,4 | 19,8 | 59,5 |

| Hatanın kaynağı (252 cevapta) | Naive | Advanced | Agentic |
|---|---|---|---|
| Arama: kanıtın tamamı gelmedi, doğru belgeyle doğru | 49 | 44 | 114 |
| Karışma: kanıt geldi, yalnız verilince doğru | 19 | 25 | 12 |
| Model: kanıt geldi, yalnız verilince de yanlış | 19 | 23 | 7 |
| İkisi: kanıt gelmedi, doğru belgeyle de yanlış | 43 | 31 | 53 |
| Toplam hata | 130 | 123 | 186 |

- **Agentic'in hatalarının çoğu aramadan** (114/186), en çok da `tek` sorularda (59/85).
- **`cok` sorularda sorun iki katmanlı:** aramada kanıtın tamamı çoğu zaman gelmiyor, doğru belgelerle bile model %59,5'te kalıyor.
- `tek` sorularda Naive ve Advanced'in doğru belgeye uzaklığı anlamlı değil (p=0,13 ve 0,75), Agentic'inki anlamlı (p<0,0001).
- Sınır: `tek-039`, `cok-033` ve `cok-041`'de etiketlenmemiş ilgili parçalar var. Çıkarılınca arama satırı 43 / 39 / 108 olur, sonuç aynı kalır.

### 27 Aralık 2026: WP1 bölümüne doğru belge testi girildi

- **Doğru belge verilince Naive'in modeli:** tek adımlı %83,3, çok adımlı %59,5 doğru (Naive %70,6 ve %26,2). Çok adımlıda fark anlamlı (p < 0,001), tek adımlıda değil (p = 0,13).
- **Naive'in 130 hatası:** arama 49, karışma 19, model 19, arama ve model 43. Yani 92'sinde kanıt eksikti, ama bunların yaklaşık yarısı doğru belgeyle de düzelmiyor.
- **Tavan değil:** `tek-044`'ü Naive üç seed'de de doğru cevapladı, yalnız kanıt parçasıyla üçünde de yanlış.
- **Düzeltme:** judge'ın 6 hatalı veya tartışmalı kararının hiçbiri Naive'in değil, rapordaki varsayımsal toplam Naive için 48,8 değil 48,6.
- **Dosyalar** (proje dosyaları, `judge/final-q4/`): `kaynak-test.txt`, `kaynak-test-*.jsonl`, `ek-test-oracle.txt`.
- **Hâlâ `[PENDING]`:** yalnızca insan etiketleriyle uyum.

### 27 Aralık 2026: WP1 bölümüne Naive k=7 ve kanıta bağlılık girildi

- **Naive k=7 (ajanla neredeyse eşit token, 3.321 ve 3.219):** %48,0 ± 0,3, k=5'ten farkı yok (p = 0,73). SQL hariç ajandan iyi (27'ye 7 soru, p < 0,001), bütün sorularda fark anlamlı değil (p = 0,18).
- **Kanıta bağlılık (üç seed):** verilen cevapların Naive'de %55,6'sı, Advanced'de %54,9'u, Agentic'te %51,5'i belgeye bağlı. Bütün sorularda dayanaksız cevap %22,7, %22,5 ve %20,2, hiçbir çiftte anlamlı fark yok.
- **Sınırlar:** insan kontrolü yok. Judge ajanın yanlış şeyi ölçen SQL sorgularına dayanan 5 uydurma cevabını bağlı saydı. Bağlı sayılan 19 cevapta en az bir alıntı belgede harfi harfine bulunmadı.
- **Judge denetimi:** "yanlış" denen cevapları Claude okudu, 2 açık hata ve 4 tartışmalı karar buldu. Hepsi doğru sayılsa bile sonuçlar değişmiyor, tablo judge kararlarıyla kaldı.
- **Dosyalar** (proje dosyaları, `judge/final-q4/`): `rapor-test-k7.txt`, `ek-test-k7.txt`, `baglilik-ayrinti-test-shepsi.jsonl`.
- **Hâlâ `[PENDING]`:** doğru belge testi, insan etiketleriyle uyum.

### 27 Aralık 2026: Final sunumunun ilk hali

- **Ne:** İsmail'in isteğiyle Claude 45 slaytlık İngilizce sunum hazırladı. Düzenlenebilir artifact olarak duruyor, bağlantısı İsmail'de.
- **Düzen:** ortak giriş, İsmail (WP1), Mert (WP2), Eren (WP3), ortak sonuç ve ek. Her slaytta konuşmacı notu var.
- **Sayılar:** yalnızca `60a6364` kayıtları ve bunların judge sonuçları. Kaynak: üç rapor taslağı ve `hata-analizi-sql-cok-adimli.md`. Eski dev denemelerinin sayıları girmedi. Contextual retrieval notu ve sayıları var.
- **Kayıtlardan yeniden hesaplananlar:** token, süre ve ajanın araç kullanımı. Taslaklarla aynı çıktı.
- **Sonuç bekleyen yerler** ("Being scored"): doğru belge testi, öğrenci dili, savunmaların normal doğruluğa etkisi.
- **Kontrol edilecek:** "Who did what" slaytındaki iş bölümü. Veritabanını kuran betik İsmail'in, SQL aracı Mert'in altında yazıyor. Mert ve Eren kendi bölümlerini okumalı.
- Test soruları slaytlarda yazmıyor, örnekler dev bölümünden.

### 27 Aralık 2026: SQL ve çok adımlı soruların hata analizi

Claude yaptı, **Mert (SQL) ve Eren (çok adımlı) kontrol edecek.** Rapora yapıştırılabilir İngilizce metin: [hata-analizi-sql-cok-adimli.md](hata-analizi-sql-cok-adimli.md). Etiketler ve sayım: `scripts/analiz_hata.py`. Yeni koşu yapılmadı.

- **SQL (Agentic, 129 cevap):** 98 hatanın 69'u sorgudan, 23'ü yanlış araçtan, 6'sı doğru sonucu yanlış veya eksik aktarmaktan. Mert aynı dökümü `mert` branch'inde zaten yapmıştı, burada judge kararlarıyla birleştirildi. İki dosya 8 cevapta ayrılıyor, liste belgede.
- **Naive ve Advanced'in SQL'deki %2,3'ü şans:** Üçer doğru cevabın hepsi `sql-019`. Sayı tutuyor ama gelen belgelerde cevap yok.
- **Çok adımlı (sistem başına 126 cevap):** Hataların Naive'de %73'ünde, Advanced'de %74'ünde, Agentic'te %90'ında kanıtın tamamı modele ulaşmadı. Ajan hiçbir soruda belgelerde ikinci kez arama yapmadı, 56 cevapta hiç belge aramadı.
- **İki kanıt da gelince** Naive 54'te 29, Advanced 54'te 30, Agentic 35'te 25 doğru. Sorular farklı olduğu için oranlar doğrudan karşılaştırılmaz.
- Yeni eksik kanıt etiketi: `cok-037`. Soru dosyası değiştirilmedi.

### 27 Aralık 2026: Kanıta bağlılık, Naive k=7 ve judge denetimi (test)

Aynı 4-bit kayıtlar (`60a6364`), 170 test sorusu, 3 seed, judge Gemma 4 12B.

**Kanıta bağlılık** (712 karar, Eren'in Mac'inde ölçüldü, dosya eksiksiz):

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Cevap verilen (510'da) | 261 | 255 | 212 |
| Belgeye bağlı, cevap verilenlerde | %55,6 ± 1,4 | %54,9 ± 0,9 | %51,5 ± 6,3 |
| Dayanaksız cevap, bütün sorularda | %22,7 ± 0,7 | %22,5 ± 0,7 | %20,2 ± 3,2 |
| `tek`: bağlı / cevap | 93/111 | 93/116 | 34/61 |
| `cok` | 46/98 | 37/93 | 24/64 |
| `sql` | 5/46 | 10/42 | 46/71 |
| `cevaplanamaz` | 1/6 | 0/4 | 5/16 |
| Doğru ama dayanaksız cevap | 8 | 18 | 19 |

- **Sistemler arasında anlamlı fark yok** (seed başına işaret testleri, en küçük p=0,13).
- İnsan kontrolü yok. Judge, bir SQL sorgusunun sorulan şeyi gerçekten ölçüp ölçmediğini iyi denetleyemiyor.
- Naive k=7 bu ölçüme girmedi, denenmedi.

**Naive k=7** (Agentic'e yakın token bütçesi): toplam 48,0 ± 0,3, pass³ 45,9, `tek` 70,6, `cok` 27,0, `sql` 1,6, `cevaplanamaz` 93,0, SQL hariç 63,8, 3.321 token, 3,77 sn.

- k=5'ten farkı yok (p=0,73): daha çok belge doğruluğu artırmadı.
- Agentic'e karşı: toplamda fark anlamlı değil (p=0,18), SQL hariç Naive önde (p=0,0008), SQL'de Agentic önde (p=0,006).

**Judge'ın "yanlış" kararlarını Claude okudu.** Açık hata 2: `sql-014` (Agentic, seed 0; yalnızca ders kodu eksik) ve `cok-043` (Advanced, seed 0; ders adı farklı, kodlar doğru). Tartışmalı 4: `sql-004` ve `sql-042` (Agentic, seed 0 ve 1), `tek-049` (Agentic, seed 2), `cok-050` (Advanced, seed 1). Altısı da doğru sayılsa toplam 48,6 / 50,8 / 42,0 olur, sonuç değişmez. Kararlar ve tablo değiştirilmedi. "Doğru" kararları aynı biçimde taranmadı.

### 27 Aralık 2026: WP1 bölümüne doğruluk sonuçları girildi

- [Taslakta](wp1-report-draft.md) doğruluk, pass³, işaret testleri, H1-H3 yorumu ve judge kararlarına göre hata analizi var. H1 desteklendi, H2 yalnızca SQL'de, H3 doğrulanmadı (yönü uygun, anlamlı değil).
- **Tek adımlı, kanıt geldiğinde doğru cevap:** Naive 86/99, Advanced 94/118, Agentic 40/49. Ajanın asıl sorunu aramaması: kanıtsız 63 "yok" cevabının 39'unda hiç araç çağırmadı.
- **Naive'in kanıt gelen 13 yanlışının 6'sı eksik cevap** (`tek-003`, `tek-050`): iki bilgiden biri yazılmamış, katı puanlama kuralı yüzünden yanlış.
- **WP3 taslağı için not (Eren):** cevaplanamaz sorulardaki "yok" oranı orada kelimeyle sayılıyor, ajanda %73,6. Judge'a göre %87,6, çünkü ajan başka sözlerle de reddediyor. İki sayı aynı şey diye okunmamalı.
- `scripts/analiz_wp1.py`, ayrıntı dosyası varsa judge kararlarını kanıtla birlikte de sayar.
- **Hâlâ `[PENDING]`:** Naive k=7, doğru belge testi, kanıta bağlılık, insan etiketleriyle uyum.

### 27 Aralık 2026: YTÜ testinin doğruluk sonucu

Eren'in son 4-bit kayıtları (`60a6364`, llama.cpp, Qwen2.5-7B q4_k_m). 170 test sorusu, üç seed'in ortalaması ± standart sapma, %.

| | Naive | Advanced | Agentic |
|---|---|---|---|
| `tek` (42) | 70,6 ± 3,6 | 77,0 ± 2,7 | 32,5 ± 1,4 |
| `cok` (42) | 26,2 ± 4,1 | 25,4 ± 2,7 | 19,8 ± 3,6 |
| `sql` (43) | 2,3 ± 0,0 | 2,3 ± 0,0 | 24,0 ± 1,3 |
| `cevaplanamaz` (43) | 95,3 ± 0,0 | 96,9 ± 1,3 | 87,6 ± 1,3 |
| Toplam | 48,6 ± 1,5 | 50,4 ± 0,3 | 41,2 ± 0,6 |
| SQL hariç | 64,3 ± 2,0 | 66,7 ± 0,5 | 47,0 ± 0,5 |
| pass³ | 45,3 | 47,1 | 32,4 |
| Gereksiz "yok" | 33,1 ± 0,8 | 34,1 ± 1,2 | 47,8 ± 2,0 |

- **H1 doğrulandı:** tek adımlıda Advanced daha az token ile Agentic'i geçti (yalnızca birinin bildiği soru 23'e 3, p = 0,0001).
- **H2 yalnızca SQL'de:** 11'e 1, p = 0,006, ama SQL aracı yalnızca Agentic'te. Çok adımlıda fark gösterilemedi.
- **H3 yönünde, anlamlı değil:** Agentic 129 cevapta 16 kez uydurdu, Naive 6, Advanced 4 (soru başına p = 0,38 ve 0,22).
- **Toplam:** Agentic geride, fark sınırda (p = 0,08 ve 0,06). SQL hariç net (p < 0,001). Naive ile Advanced arasında fark gösterilemedi.
- **Testler:** iki yönlü işaret testi, soru başına üç seed'de çoğunluk kararıyla. Çoklu karşılaştırma düzeltmesi yapılmadı. Seed başına testler rapor çıktısında.

**Judge:** Gemma 4 12B, Google'ın 4-bit dosyası (`google/gemma-4-12B-it-qat-q4_0-gguf`, sha256 `93567e57`), llama.cpp, CPU, `temperature=0`. Talimat değişmedi (`12c5fbe1c3df`). Modeli Claude seçti, İsmail onaylamadı.
- Daha önceki `q4_k_m` dosyası yerine bu kullanıldı. Değişiklik test kararları görülmeden, dev'de yapıldı. İki dosya 39 ortak dev cevabının 38'inde aynı kararı verdi.
- 130 dev cevabını Claude judge'a bakmadan okudu, 128'i aynı. 48 yapay cevapta 45 (eski dosya 48). Kaçan üçünden biri cevaplanamaz soruda uydurma cevabı "yok" saydı.
- **Claude ile judge uyumu:** 50 test cevabında 48 (kappa 0,92). Ayrıldıkları ikisinde judge daha katı (`sql-042`, `tek-049`). **İnsan doğrulaması değildir.**

**Komut** (dosyalar `data/runs/` altında): `python -m rag.judge puanla --split test data/runs/{naive,advanced,agentic}-ytu-test-q4-s?.jsonl`, sonra aynı dosyalarla `rapor --details`.

**Dosyalar** (proje dosyaları, `judge/final-q4/`): `kararlar-test.jsonl`, `ayrinti-test-asil.jsonl`, `rapor-test-asil.txt`, `ek-test-asil.txt` (pass³ ve çoğunluk testleri).

**Eksik:** Naive k=7, doğru belge testi, öğrenci dili ve injection kontrol cevapları puanlanıyor. Kanıta bağlılık Eren'in Mac'inde yapılacak.

### 27 Aralık 2026: 200 sorunun cevap anahtarını Claude kontrol etti

- **Sonuç:** Yanlış cevap anahtarı bulunmadı. 12 soruda küçük notlar var (eksik alternatif kanıt, iki türlü okunabilen ifade, yazılmamış istisna). Hiçbiri son kayıtlardaki cevapların puanını değiştirmiyor.
- **Nasıl:** 50 SQL sorgusu yeniden çalıştırıldı ve program PDF'leriyle karşılaştırıldı. 100 belge sorusu kanıt metniyle karşılaştırıldı. 50 cevaplanamaz soru belgelerde ve veritabanında kelimeyle arandı.
- **Adlandırma:** Bu bir insan kontrolü değil. Soruları da Claude yazdı, `checker` alanı boş bırakıldı.
- **Düzeltme:** `tek-025`'in anahtarı doğru. Aşağıdaki WP1 kaydında ve rapor taslağında "kanıt yalnızca yatay geçişi kapsıyor" yazıyor, ama aynı maddenin 6. fıkrası genel. `tek-039`'daki eksik kanıt doğrulandı.
- **Arama sayılarına etkisi:** Üç soruda (`tek-039`, `cok-041`, `cok-033`) sistem etiketlenmemiş ama ilgili bir parçayı getirdi. Kanıt bulma oranı bu yüzden biraz düşük görünür.
- **Soru dosyası değiştirilmedi,** çünkü son koşular bu sürümle yapıldı.
- **Liste** (proje dosyaları, depoda değil): `sorular/kontrol/cevap-anahtari-kontrolu.md`.
- **Eksik:** YÖ-007, YÖ-014, YÖ-097, YÖ-103 ve DD-007'nin asılları yine indirilemedi, bunlara dayanan 9 cevap yalnızca temizlenmiş metinle karşılaştırıldı. İnsan kontrolü hâlâ yapılmadı.

### 27 Aralık 2026: 50 test cevabını Claude judge'dan bağımsız puanladı

- **Ne yapıldı:** Judge denetimi için seçilen 50 cevabı Claude tek tek okuyup soru dosyasındaki doğru cevaba göre puanladı. Judge'ın kararlarına bakılmadı, sistem adı dosyada yoktu.
- **Dağılım:** 15 `dogru`, 26 `yanlis`, 9 `yok`. Örneklem denetim için seçildi, sistemlerin başarı oranı olarak okunmaz.
- **Kararsız kalınan 6 cevap** dosyanın `not` sütununda gerekçesiyle duruyor (kısmen doğru ya da kesin konuşmayan cevaplar).
- **Adlandırma:** Bu bir insan puanlaması değil. Uyum hesaplanınca "Claude ile judge uyumu" diye yazılmalı. Doğru cevapların kendisi bu işte denetlenmedi.
- **Dosya** (proje dosyaları, depoda değil): `judge/final-q4/elle-claude-test-50.csv`.
- **Eksik:** judge ile uyumun hesabı.

### 27 Aralık 2026: Raporun WP1 bölümü, taslak

- **Yeni dosya:** [wp1-report-draft.md](wp1-report-draft.md). Eren'in WP3 taslağıyla aynı dil (İngilizce) ve düzen. Kapsam öneriden: YTÜ verisi ve indeks, Naive RAG, judge, tek adımlı ve cevaplanamaz soruların hata analizi.
- **Bekleyen sayılar `[PENDING]` ile işaretli:** doğruluk, pass³, kanıta bağlılık, hata kaynakları, insan etiketleriyle uyum. Eski 4-bit dev denemeleri rapora girmedi.
- **Açıkça yazılanlar:** soruları Claude yazdı, insan kontrolü yok; vLLM yerine 4-bit model ve llama.cpp; contextual retrieval eklendi ama kapalı.
- **Yeni betik:** `scripts/analiz_wp1.py`, Eren'in kayıtlarından judge gerektirmeyen sayıları çıkarır.
- **Naive, tek adımlı:** kanıt geldiğinde (99 cevap) hiç "belgelerde yok" demedi. Kanıtı gelmeyen 9 sorunun 5'inde sustu, 3'ünde benzer bir kuralın sayısını verdi, 1'ini başka bir parçadan doğru cevapladı.
- **Cevaplanamaz:** Eren'in taslağındaki "yok" oranı yalnızca standart cümleyi sayar. Ajan 129 cevabın 17'sinde başka sözlerle reddetti veya kullanılabilir cevap vermedi, 17'sinde uydurdu (Naive 6, Advanced 4). Claude'un okumasıdır, judge kararı değil.
- **Düzeltme, `tek-025`:** taslağın ilk hali (`c47d584`) bu sorunun cevabını sorunlu gösteriyordu, bu yanlıştı. `yo-097#m9-1`'in 5. fıkrası yatay geçişi kapsıyor, ama 6. fıkrası genel. Cevap anahtarı doğru, cümle rapordan çıkarıldı.
- **Eksik kanıt etiketi:** `tek-039`, `cok-033` ve `cok-041`'de cevabı (son ikisinde bir kısmını) içeren başka bir parça da var. Kanıt bulma oranı bu yüzden biraz düşük görünür. Sorular değiştirilmedi, raporda yazıldı.
- **Eksik:** sayılar gelince tablolar ve H1-H3 yorumu.

### 27 Aralık 2026: Sunum notu, contextual retrieval

İsmail sunuma eklenmesini istedi:

- Contextual retrieval'ı ekledik ama ana deneylerde üç sistemde de kapalı tuttuk.
- **Neden:** ilk ölçümde (dev) anlamlı bir fark çıkmadı. Bütün deneyleri açık haliyle tekrar çalıştırıp farka bakacak zamanımız ve kaynağımız da yoktu.
- **Gösterilebilecek sayılar** (84 test sorusu, kanıtın tamamı modele gidecek parçalarda): Naive'in araması %60,7'den %65,5'e (p = 0,22), Advanced'in araması %70,2'den %76,2'ye (p = 0,18). Ayrıntılar aşağıda, 26 Aralık test sonucunda.
- "İşe yaramıyor" denmemeli: kazanç gösterilemedi, ama küçük bir kazanç da dışlanamadı. Yalnızca arama ölçüldü, cevap doğruluğu ölçülmedi.

### 27 Aralık 2026: Mert ve Eren için ekip rehberi

- **Yeni dosya:** [ekip-rehberi.md](ekip-rehberi.md). Mert'in ve Eren'in ajanları okusun diye: bizim yaptıklarımız onları nasıl bağlıyor, koşu bitene kadar ne değişmez, kime hangi iş kalıyor. Ortak kurallar `AGENTS.md`'de kaldı, rehber onlara bağlantı verir.
- **`AGENTS.md` güncellendi:** son koşuların modeli, sunucusu ve makinesi artık belli (4-bit, llama.cpp, Eren'in Mac'i), "karar verilmeyenler"den çıkarıldı. Soru dosyasının biçimi de yazıldı.
- **Önceki dev denemelerimiz eski sunucu ayarıyla alındı.** Eren llama.cpp'nin örnekleme sırasında ve sohbet şablonunda hata buldu (`eren`, `60a6364`). "Daha çok belge", öğrenci dili ve üç sistemli kanıta bağlılık denemeleri düzeltmeden önceki ayarla çalıştı. Ajanın bu kayıtlardaki 150 cevabından 1'i ham araç çağrısı (`cok-014`, seed 1, "daha çok belge"). Örnekleme ayarı cevapların tümünü değiştirebildiği için sayılar son koşularla aynı tabloya konmaz.
- **Denetim:** `eren` (`60a6364`) kodunda testler geçti (98 geçti, 1 atlandı). `ismail` ile `eren` çakışmadan birleşiyor. Rehberdeki koşular çalıştırılmadı.
- **Eksik:** kişi başına işler öneridir, Mert ve Eren onaylamadı.

### 26 Aralık 2026: "Naive'e daha çok belge" deneyi, dev sonucu

Aşağıdaki planla, 30 dev sorusu ve üç seed ile çalıştırıldı. **Ön denemedir, rapora final sonuç olarak girmez:** model 4-bit (Qwen2.5-7B, llama.cpp, CPU), soruları insan kontrol etmedi.

Hücreler üç seed'in (0, 1, 2) doğru cevap sayılarıdır.

| | Ajan | Naive k=5 | Naive k=10 (eşit bütçe) | Naive k=20 |
|---|---|---|---|---|
| Soru başına token | 3.874 | 2.282 | 4.440 | 8.771 |
| - SQL hariç | 4.118 | 2.177 | 4.129 | 8.206 |
| **SQL hariç doğru (23)** | 13, 14, 14 | 15, 14, 15 | 16, 14, 16 | 19, 19, 16 |
| `tek` (8) | 5, 6, 6 | 7, 7, 6 | 7, 6, 8 | 8, 8, 7 |
| `cok` (8) | 3, 3, 3 | 1, 0, 2 | 3, 2, 2 | 4, 4, 2 |
| `cevaplanamaz` (7) | 5, 5, 5 | 7, 7, 7 | 6, 6, 6 | 7, 7, 7 |
| `sql` (7) | 1, 3, 2 | 0, 0, 0 | 0, 0, 0 | 0, 0, 0 |
| Gerekli kanıt modele ulaştı (16) | 10, 8, 9 | 8, 8, 8 | 11, 11, 11 | 14, 14, 14 |

- **SQL dışında toplamda kapanacak bir fark çıkmadı.** Ajan, 5 parçalı Naive'in de önünde değil. Eşit bütçede ajan eksi Naive: -7,2 puan (%95 aralık -30,4 ile +15,9, işaret testi p = 0,58). Aralık çok geniş, bu eşitlik kanıtı değildir.
- **Çok adımlı sorularda** ajan 5 parçalı Naive'den iyi görünüyor (9'a 3, 24 cevapta). Eşit bütçede fark küçülüyor (9'a 7), k=20'de Naive 10. Yalnızca 8 soru var, sonuç değil ipucudur.
- **SQL'de** daha çok belge hiçbir şey değiştirmedi. Ajan da 21 cevabın 6'sında doğru.
- **Cevaplanamaz sorularda** ajan daha seyrek "yok" diyor (15/21, Naive k=5 21/21). H3 ile aynı yönde.
- **k=20:** 5 parçaya göre SQL hariç +14,5 puan (aralık +1,4 ile +29,0, ama işaret testi p = 0,29). Token 3,8 katı. k'ye bu sonuca bakarak karar verilmedi, asıl Naive 5'te kalır.
- **Tek soruda ters yönler:** `tek-048`'de doğru belge ikisine de ulaştı, Naive üç seed'de de doğru cevapladı, ajan üçünde de başka bir tarih yazdı. `cok-013`'ü yalnızca ajan çözdü (3/3): kendi yazdığı sorgu ikinci kanıtı da getirdi, Naive'e bu parça ancak k=20'de ulaştı ve model yine kullanamadı.

**Judge:** Gemma 4 12B 4-bit, talimatın ikinci sürümü. Claude 230 farklı cevabı sistem adını görmeden ayrıca puanladı, doğru/yanlış kararı 224'ünde aynı çıktı. İnsan kontrolü yapılmadı.

**Sınırlar**
- Ajan, Mert'in henüz varsayılan olmayan varyantı. Ajan veya sorular değişirse deney yeniden yapılmalı.
- "Eşit token" eşit belge demek değildir: ajan bütçesinin bir kısmını araç tanımlarına ve yeniden gönderilen mesajlara harcar.
- Süreler karşılaştırılmaz (önbellek açıktı). Ajan çalışması bellek yetmediği için bir kez kesildi ve kaldığı yerden sürdü.

**Eksik:** final modelle ve test sorularında ölçüm. Naive için komut: `python -m rag.naive --questions data/questions/ytu_rag_qa.jsonl --split test --k 10 --seed 0 --out ...`

**Dosyalar** (proje dosyaları, `naive-rag/daha-cok-belge/`): `butce-*.jsonl` (kayıtlar ve kararlar), `run_deney.py`, `butce_analiz.py`, `claude_etiket.py`, `pipeline.sh` (sunucu ayarları).

### 26 Aralık 2026: Kanıta bağlılık, üç sistem (dev)

Geliştirme denemesidir, rapora girmez: 4-bit Qwen2.5-7B, tek seed, 30 dev sorusu, insan kontrolü yok. Cevaplar ve doğruluk puanları öğrenci dili deneyinin asıl yazımla sorulan kayıtlarından. Agentic, `mert` branch'inin `fdd4ef4` commit'indeki varsayılan haliyle çalıştı (ret kuralı kapalı). Judge: Gemma 4 12B (4-bit).

| | Naive | Advanced | Agentic |
|---|---|---|---|
| Doğru (30 soruda) | 15 | 17 | 15 |
| Cevap verdi | 14 | 15 | 15 |
| Belgeye bağlı | 8/14 | 10/15 | 10/15, elle düzeltince 9/15 |
| `tek` | 7/7 | 7/8 | 3/5 |
| `cok` | 0/4 | 2/4 | 1/3 |
| `sql` | 1/3 | 1/3 | 5/5 |
| `cevaplanamaz` (cevap vermemeliydi) | cevap yok | cevap yok | 1/2, elle düzeltince 0/2 |
| Belgeye dayanan doğru | 7 | 9 | 8 |
| Doğru ama dayanaksız | 1 | 1 | 2 |
| Belgeye dayanan yanlış | 1 | 1 | 2, elle düzeltince 1 |
| Yanlış ve dayanaksız | 5 | 4 | 3, elle düzeltince 4 |

**Sonuç:** Sistemler arasında gösterilebilir bir fark yok. Dayanaksız cevap Naive'de 6, Advanced'de 5, Agentic'te 5 (elle düzeltince 6), işaret testlerinde p = 1,00.

**Görülenler**
- Agentic'in SQL cevaplarının beşi de sorgu sonucuna dayanıyor. SQL aracı yalnızca onda olduğu için bu bir mimari üstünlüğü sayılmaz.
- Agentic iki cevaplanamaz soruda sorgudan dönen 0'ı cevap sandı: "kayıtlı öğrenci yok", "priz yok" (`cevaplanamaz-005`, `cevaplanamaz-037`). Sorgular başka şeyleri sayıyordu. H3 için izlenmeli.
- Doğru ama dayanaksız cevaplarda (`tek-009`, `cok-034`) sorulan bilgi doğru çıkmış, ama cevapta belgede olmayan bir iddia da var.

**Judge'ın denetimi**
- Claude 47 kararı ayrıca puanladı, 45'i uyuştu. `cok-019` (Naive) iki türlü okunabiliyor. `cevaplanamaz-005` (Agentic) judge'ın açık hatası: ders programı satırlarını sayan sorgudan "kayıtlı öğrenci yok" sonucunu kabul etti.
- Buna bir SQL kuralı eklemek denendi (iki yazım, 5 yeni yapay örnek), ikisi de 4/5 aldı ve ikincisi asıl hatayı düzeltmedi (birincisi onda denenmedi). Kural geri alındı, talimat değişmedi. Rapor artık SQL sonucuyla `bagli` sayılan cevapları elle bakılsın diye listeliyor. Final judge modeli seçilince yeniden bakılmalı.
- Judge bir kez de "belgelerde yok" diyen uzun cevabı `bagli` saydı (`cok-004`, Advanced). Artık doğruluk judge'ının `yok` dediği cevap burada da `yok` sayılıyor, 45 bu düzeltmeden sonraki sayıdır. Rapor bu yüzden `--details` ile alınmalı.
- Yapay örnekler 31'e çıktı, değişmeyen talimatla 30'u beklenen gibi.

**Dosyalar** (proje dosyaları): `judge/baglilik-ayrinti-dev-uc-sistem-q4.jsonl`, `judge/baglilik-kararlar-dev-gemma-4-12b-q4.jsonl`, `judge/baglilik-elle-claude-dev-q4.csv`. Kayıtlar `ogrenci-dili/cevaplar/`, doğruluk `ogrenci-dili/ogr-ayrinti.jsonl`.

### 26 Aralık 2026: Öğrenci diliyle sorular, üç sistemin cevapları (dev)

30 dev sorusu, seed 0, Qwen2.5-7B-Instruct 4-bit (llama.cpp, CPU). **Deneme sonucudur, rapora final sonuç olarak girmez.** Judge: Gemma 4 12B 4-bit. Öğrenci dilini insan kontrol etmedi.

| Doğru cevap, asıl -> öğrenci dili | tek (8) | cok (8) | sql (7) | cevaplanamaz (7) | Toplam (30) |
|---|---|---|---|---|---|
| Naive | 7 -> 7 | 1 -> 1 | 0 -> 0 | 7 -> 7 | 15 -> 15 |
| Advanced | 7 -> 8 | 3 -> 1 | 0 -> 0 | 7 -> 7 | 17 -> 16 |
| Agentic | 4 -> 5 | 2 -> 2 | **4 -> 1** | 5 -> 5 | 15 -> 13 |

- **Toplam doğrulukta hiçbir sistem için bozulma gösterilemedi.** En büyük fark Agentic'te (bozulan 5, düzelen 3, p = 0,73).
- **En belirgin düşüş ajanın SQL sorularında.** Asıl yazımda 7 sorunun 7'sinde SQL aracını kullandı, öğrenci dilinde yalnızca 1'inde. Gerisinde belge aradı, oysa sınav ve ders saatleri belgelerde yok.
- **Ek kontrol, plandan sonra eklendi:** aynı 7 soruda ajanın ilk seçtiği araç, üç seed.

| İlk araç SQL (21 deneme) | Asıl | Karaktersiz | Öğrenci dili |
|---|---|---|---|
| | 19 | 11 | 5 |

  Öğrenci dilinde 7 sorunun 6'sında SQL seçimi azaldı, hiçbirinde artmadı (işaret testi p = 0,03). Yalnızca Türkçe karakterleri kaldırmak bile düşürüyor. Fark sonuçlara bakılınca görüldüğü için test bölümünde doğrulanmalı.
- **Aramadaki kayıp neden cevaplara yansımadı?** Naive'in arama kayıplarının hepsi 42 deneme sorusundaydı, onlar için cevap alınmadı. Bu 16 dev sorusunda kanıt Naive'e 8 yerine 9 kez ulaştı (Advanced 11 -> 11, Agentic 6 -> 8). Yani bu tablo "Naive etkilenmiyor" demek değildir.
- **Ajan belge sorularında daha çok aradı:** hiç araç çağırmadığı `tek` ve `cok` soruları 6'dan 2'ye indi.
- **Sorgu yeniden yazma** iki yazımda da bazen soruda olmayan kod veya tarih uyduruyor (ör. "yetenek3 son basvuru tarihi 2026-05-20"). Asıl soru da arandığı için etkisi sınırlı kalıyor.
- **Çalıştırma:** `mert` branch'i (`fdd4ef4`), ajan varsayılan ayarda (ret kuralı kapalı). Advanced'in cross-encoder'ı bfloat16. Naive'in asıl kaydı önceki denemeden alındı, yeniden çalıştırılan ilk 4 cevap birebir aynı çıktı. Süreler karşılaştırılamaz: sunucu ayarı arada değişti.
- **Elle verilen tek karar:** Agentic'in öğrenci dilindeki `cok-019` cevabında judge 1024 token'da bitiremedi. Claude "yanlış" yazdı (yandal ortalaması ve sertifika eksik), kararlar dosyasında işaretli.
- **Eksik:** öğrenci dilinin insan kontrolü, final modelle üç seed, 170 test sorusu.
- Kayıtlar proje dosyalarında, `ogrenci-dili/`: `cevaplar/`, `ogr-kararlar.jsonl`, `ogr-ayrinti.jsonl`, `ogr-ilk-arac.jsonl`. Araç seçimi sayımı `scripts/eval_student.py arac` ile tekrarlanır (sayılar aynı isteği gönderen geçici bir betikten).

### 26 Aralık 2026: Soruların elle yazılması şartı kaldırıldı

- İsmail bildirdi: ekip, önerideki "sorular elle yazılır, LLM üretmez" şartını kaldırdı. Claude'un yazdığı 200 soru test seti olarak kullanılacak. `AGENTS.md` ve bu günlükteki kurallar güncellendi.
- İkinci kişi kontrolü şartı duruyor ve henüz yapılmadı.
- Raporda "elle yazılmış" (human-written) denemez. Önerideki katkı (i) cümlesi buna göre değişmeli.

### 26 Aralık 2026: Kanıta bağlılığın dev denemesi

Geliştirme denemesidir, rapora girmez: 4-bit Qwen2.5-7B, tek seed, sorular insan kontrolünden geçmedi. Judge: Gemma 4 12B (4-bit, CPU). Test soruları açılmadı.

| | Naive (30 soru) | Doğru belge testi (16 soru) |
|---|---|---|
| Cevap verdi | 14 | 15 |
| Belgeye bağlı | 8/14 | 12/15 |
| `tek` | 7/7 | 8/8 |
| `cok` | 0/4 | 4/7 |
| `sql` | 1/3 | yok |
| Belgeye dayanan doğru | 7 | 12 |
| Doğru ama belgede yok (şanslı tahmin) | 1 (`cok-010`) | 0 |
| Belgeye dayanan yanlış | 1 (`sql-015`) | 0 |
| Yanlış ve dayanaksız | 5 | 3 |

İki sütunun soruları farklı, oranlar yan yana karşılaştırılmaz. Ortak 16 soruda Naive 4, doğru belge testi 3 dayanaksız cevap verdi, fark yok.

**Görülenler**
- Naive tek adımlı sorularda uydurmadı. Verdiği 4 çok adımlı cevabın hiçbiri belgelere tam dayanmıyor.
- Uydurma çoğunlukla sıfırdan değil, belgedeki bir değeri yanlış şeye bağlamaktan geliyor: Erasmus komisyonu başkanına başka hocanın odası (`cok-014`), derse giriş sınavının derslikleri (`sql-007`), bütünlemeye ek sınavların tarihleri (`cok-034`).
- `cok-010` doğruluk ölçümünde doğru sayılıyor, ama ikinci dersin AKTS'si verilen belgelerde yok. Yalnızca doğruluğa bakınca bu görünmüyor.
- Doğru belge verilince de 3 cevap belgeyle çelişti (`cok-003`, `cok-019`, `cok-022`). Arama düzelse de model bunları yanlış okuyor.

**Judge'ın denetimi**
- Claude aynı 31 cevabı judge'ın kararlarını görmeden puanladı, 30'unda uyuştu. Ayrılan `cok-019` (Naive): cevap "çift anadal ve anadal" için 2.72 diyor, judge bunu soruya göre yan dal olarak okudu. İki okuma da savunulabilir, talimat değiştirilmedi. Öteki okumayla Naive'de bağlı cevap 9/14 olur.
- `var` denen bütün iddiaların alıntısı belgede bulundu. Bazı gerekçelerde küçük hatalar var (ör. 28 Aralık-7 Ocak arasına "7 gün" demesi), kararı etkilemedi.
- İnsan kontrolü yapılmadı.

**Dosyalar** (proje dosyaları, `judge/`): `baglilik-ayrinti-dev-q4.jsonl` (iddialar ve alıntılar), `baglilik-kararlar-dev-gemma-4-12b-q4.jsonl`, `baglilik-elle-claude-dev-q4.csv`, `baglilik-yapay-*`, `baglilik_yapay_sinama.py`.

**CPU'da tekrar için:** `llama_cpp.server` cevap başına 2 dakika sürdü. `llama-server` ile `--spec-type ngram-simple` alıntıları belgeden kopyaladığı için yazmayı yaklaşık 1,7 kat hızlandırdı. 15 GB bellekte `--cache-ram 0` gerekir, yoksa sunucu bellekten düşüyor.

**Sırada:** Test ölçümü final model ve kontrol edilmiş sorularla bir kez yapılmalı.

### 26 Aralık 2026: Kanıta bağlılık ölçümü

**Yapılan**
- `rag/baglilik.py`: cevap modele verilen belgelerden mi çıkıyor, yoksa model mi uyduruyor? Judge cevabı iddialara ayırır, her iddiaya belgeden alıntı arar. Komutlar README'de.
- `rag/judge.py`: `Judge` ve kayıt döngüsü (`fill`) iki ölçümde ortak kullanılacak şekilde ayrıldı. Doğruluk puanlaması ve eski karar dosyaları değişmedi.
- `tests/test_baglilik.py`: 5 test, model ve veri gerekmez.

**Kararlar**
- Judge doğru cevabı görmez. Doğru çıkan ama belgede olmayan cevap da `bagsiz` sayılır, bunlar şanslı tahmindir.
- Bir iddia bile dayanaksızsa cevap `bagsiz` sayılır. İddia düzeyindeki sayılar raporda ayrıca var.
- Karar iddialardan kodla hesaplanır, judge'a bir de genel karar sorulmaz. Alıntının belgede geçtiğini de kod denetler.
- Belge metni kayıttan okunur: Naive ve Advanced'de son model çağrısındaki belgeler, Agentic'te bütün araç çıktıları (SQL sonuçları ve sorguları dahil). Gerçek Advanced ve Agentic kayıtlarıyla da çalıştı (yukarıdaki üç sistem kaydı).
- "Belgeye bağlı" oranı yalnızca cevap verilen sorulardan hesaplanır. Çok çekimser kalan sistem iyi görünmesin diye bütün sorular üzerinden "dayanaksız cevap" oranı da verilir, sistemler onunla karşılaştırılır.

**Sınama**
- Claude'un yazdığı, kararı baştan belli 26 yapay cevapta Gemma 4 12B (4-bit, CPU) 25 kez beklenen kararı verdi. Ayrıldığı cevap: belgede "21.12.2026" yazarken "21 Aralık 2026 Pazartesi" diyen cevabı, gün adı belgede geçmediği için dayanaksız saydı. Talimat buna göre değiştirilmedi.
- Doğruluk judge'ında olduğu gibi bu, güvenilirliği göstermez: cevapları ve kuralları aynı model yazdı.

### 26 Aralık 2026: Öğrenci diliyle sorular, aramanın sonucu (dev)

Aşağıdaki planla, 42 deneme ve 16 dev sorusunda (8 `tek`, 8 `cok`). **Ön sonuç:** öğrenci dilini insan kontrol etmedi, sorular da yapay zekâ yazımı.

| Gerekli kanıt modele giden parçalarda (58 soru) | Asıl | Karaktersiz | Öğrenci dili |
|---|---|---|---|
| dense, ilk 5 (Naive) | %81,0 | %74,1 (bozulan 6, düzelen 2, p = 0,29) | **%63,8** (11 / 1, p = 0,006) |
| hibrit + cross-encoder, ilk 3 (Advanced) | %81,0 | %82,8 (0 / 1, p = 1,00) | **%72,4** (5 / 0, p = 0,06) |
| yalnızca BM25, ilk 5 | %65,5 | %41,4 (14 / 0, p < 0,001) | %41,4 (15 / 1, p < 0,001) |
| hibrit aday listesi, ilk 20 | %94,8 | %89,7 | %81,0 |

- **Naive'in araması bozuluyor:** 58 sorunun 11'inde kanıt ilk 5'ten düştü. Advanced'de düşüş yarısı kadar (8,6'ya karşı 17,2 puan), ama iki düşüş arasındaki fark için %95 aralık -1,7 ile +19,0 puan, yani Advanced'in daha dayanıklı olduğu kanıtlanmış değil.
- **Türkçe karakterlerin yokluğu en çok BM25'i vuruyor.** "bütünleme" ile "butunleme" onun için iki ayrı kelime. Cross-encoder bunu telafi ediyor: karaktersiz yazımda Advanced hiç soru kaybetmedi.
- **Yazım hatası ve kısaltma cross-encoder'ı da aşıyor,** çünkü doğru parça ilk 20 adaya giremeyebiliyor.
- **Olası düzeltme (denenmedi, ekip kararı ister):** BM25'te hem belgeden hem sorgudan Türkçe karakterleri düşürmek. `rag/hybrid.py` Eren'in dosyasıdır.
- Bu ölçümde sorgu yeniden yazma yok. Agentic kendi sorgusunu yazdığı için de burada yer almaz, ikisi cevap ölçümünde görülecek.
- **Çalıştırma:** `python scripts/eval_student.py arama --advanced`, `mert` branch'inin `fdd4ef4` commit'inde. Hız için cross-encoder bfloat16 ile çalıştı. Asıl yazımda ilk 3, önceki fp32 kaydıyla 58 sorunun 58'inde aynı çıktı.
- Kayıt ve yazımlar proje dosyalarında: `ogrenci-dili/ogrenci-arama-dev.json`, `ogrenci-dili/ogrenci_yazim.csv`.

### 26 Aralık 2026: Öğrenci diliyle sorular, plan (sonuçlara bakılmadan yazıldı)

- **Soru:** "butunleme ne zmn" gibi yazılınca hangi sistem bozuluyor, bozulma nereden geliyor?
- **Üç yazım, aynı soru:** `asil`; `karaktersiz` (otomatik: Türkçe karakter, büyük harf ve noktalama yok); `ogrenci` (buna ek olarak yazım hatası, kısaltma, konuşma dili). Böylece bozulmanın harflerden mi kelimelerden mi geldiği ayrılır.
- **Öğrenci dilini Claude yazdı** (İsmail'in isteğiyle): 200 soru ve 42 deneme sorusu, hepsi hiçbir ölçüme bakılmadan. Kişi adları, ders adları, kodlar ve sayılar korunur, ders adlarına yazım hatası konmaz. **İnsan kontrolü bekliyor.**
- **Asıl ölçü, arama:** 42 deneme ve 16 dev sorusunda gerekli kanıtın Naive'in ilk 5'inde ve Advanced'in ilk 3'ünde bulunması. Arama rastgelelik içermez.
- **İkinci ölçü, cevap:** 30 dev sorusunda üç sistemin asıl ve öğrenci diliyle verdiği cevaplar, judge ile. Judge soruyu asıl haliyle görür. Tek seed ve 4-bit model: `temperature=0.7` yüzünden bazı cevaplar yazım değişmese de değişirdi, tek soruya anlam yüklenmez.
- **Sistemlere dokunulmaz.** Sonuca bakıp düzeltme (ör. sorgudan Türkçe karakter düşürme) yapılacaksa bu ayrı bir ekip kararıdır. Test soruları açılmaz.
- **Betikler:** `scripts/student_questions.py`, `scripts/eval_student.py`. Yeni yazımlar soru dosyası gibi depoda değildir.

### 26 Aralık 2026: "Naive'e daha çok belge" deneyinin planı (sonuçlara bakılmadan yazıldı)

- **Soru:** Agentic'in harcadığı kadar token'ı Naive daha çok belge okumaya harcarsa aradaki fark kapanıyor mu? Bu ek bir deneydir, **asıl Naive 5 parçada kalır.**
- **Yalnızca 30 dev sorusu,** seed 0, 1 ve 2. Test soruları açılmaz.
- **Ajan:** Mert'in `mert` branch'indeki (`bf42494`) en iyi varyantı, yani net talimat ve `require_tool=True` birlikte. Aynı soru ve seed'lerle, aynı sunucuda çalıştırılır. Bu varyant henüz ajanın varsayılanı değil.
- **Eşit bütçe:** Naive, k = 5, 10 ve 20 ile çalışır. Soru başına ortalama token'ı (girdi + çıktı) ajanınkine en yakın olan k "eşit bütçe" sayılır, diğerleri eğriyi gösterir. Seçim doğruluğa değil yalnızca token'a bakar.
- **Asıl ölçü:** SQL hariç 23 soruda judge doğruluğu, eşit bütçeli Naive ile ajan arasında. SQL ayrı verilir: o bilgiler belgelerde yok, daha çok belge bunu değiştiremez.
- **Yan ölçüler:** gerekli kanıtın modele ulaşması (16 soru), soru türüne göre doğruluk, cevaplanabilir sorularda gereksiz "yok".
- **Yorum sınırı:** 30 soruyla ve 4-bit modelle bu bir ön denemedir. Üç seed aynı soruların tekrarıdır, bağımsız soru sayılmaz. Süreler karşılaştırılmaz: istem önbelleği açık çalışır.
- `rag/naive.py`'ye `--k` eklendi, verilmezse eski davranış değişmez.

### 26 Aralık 2026: Mert ve Eren'in branch'lerine uyum

- **Düzeltilen hata:** `rag/oracle.py kaynak` Advanced'de modele giden 3 parça yerine 20 adaya bakıyordu, Agentic'te kanıtı hiç göremiyordu. İkisinde de hata vermeden yanlış grup yazardı. Naive etkilenmiyordu, önceki sonuçlar geçerli.
- Yeni ortak işlev `shown_ids` (`rag/runs.py`): kayıttan modele gerçekten gösterilen parçaları okur, üç sistemde de çalışır. Kanıta bakan her ölçüm bunu kullanmalı.
- `AGENTS.md`: Advanced, Agentic, verimlilik, HotpotQA ve prompt injection'ın durumu güncellendi.
- **Eksik:** gerçek Advanced ve Agentic kayıtlarıyla denenmedi, kayıt biçimi `eren` (`e07dbb8`) ve `mert` (`bf42494`) kodundan alındı. Ajan bir bilgiyi SQL ile bulursa bu, kanıt gelmiş sayılmaz.

### 26 Aralık 2026: Contextual retrieval, test sonucu (ön sonuç)

Ayar kapalı sabitlendikten sonra 84 test sorusunda (42 `tek`, 42 `cok`) bir kez ölçüldü. **Bu sonuç ayarı değiştirmez, üç sistem bağlamsız çalışır.**

| Arama | Sorular | Bağlamsız | Bağlamlı | Kazanılan / kaybedilen | p | Fark, %95 aralık (puan) |
|---|---|---|---|---|---|---|
| dense, ilk 5 (Naive) | hepsi (84) | %60,7 | %65,5 | 5 / 1 | 0,22 | 0,0 ile +10,7 |
| | `tek` (42) | %78,6 | %88,1 | 4 / 0 | 0,12 | +2,4 ile +19,0 |
| | `cok` (42) | %42,9 | %42,9 | 1 / 1 | 1,00 | -7,1 ile +7,1 |
| hibrit + cross-encoder, ilk 3 (Advanced) | hepsi (84) | %70,2 | %76,2 | 7 / 2 | 0,18 | 0,0 ile +13,1 |
| | `tek` (42) | %97,6 | %97,6 | 1 / 1 | 1,00 | -7,1 ile +7,1 |
| | `cok` (42) | %42,9 | %54,8 | 6 / 1 | 0,12 | 0,0 ile +23,8 |

- **Yorum:** İki aramada da 5-6 puanlık artış var ama hiçbiri istatistiksel olarak anlamlı değil. Kazanç gösterilemedi, küçük bir kazanç da dışlanamadı.
- Dev'de Naive'in çok adımlı sorularında görülen büyük artış (8 soruda 1'den 5'e) testte tekrarlanmadı.
- p değerleri işaret testinden, aralıklar bootstrap'ten gelir. Soru türü satırları için çoklu karşılaştırma düzeltmesi yapılmadı.
- **Neden ön sonuç:** soruları Claude yazdı, insan kontrolü yapılmadı. Sorular veya kanıtlar değişirse aynı komutla yeniden ölçülmeli, ayar yine değişmez.
- Yalnızca arama ölçüldü, asıl soruyla. Advanced'in sorgu yeniden yazması ve cevap kalitesi denenmedi.
- Komut: `python scripts/eval_contextual.py --split test --advanced --out data/runs/contextual-test.json` (CPU, fp32, yaklaşık 36 dakika, `rag/hybrid.py` `eren` branch'inin `e07dbb8` commit'inden).
- Soru dosyasının sha256'sı: `97726f010e126b1a3e071c647f0c2384ecb27284f71c89e01b6eb54e7588d242`. Soru başına sıralamalar proje dosyalarında: `contextual-retrieval/deney/contextual-test.json`.

### 26 Aralık 2026: Contextual retrieval kapalı sabitlendi

- İsmail ayarı kapalı sabitledi, üç sistem de bağlamsız indeksle çalışır. Karar dev sonucuna dayanıyor ve test soruları ölçülmeden önce yazıldı.
- Sıradaki test ölçümü yalnızca etkiyi raporlar, sonucu ne olursa olsun ayar değişmez.

### 26 Aralık 2026: Judge'ın dev cevaplarında ilk denemesi

Geliştirme denemesidir, rapora girmez: cevaplar 4-bit Qwen2.5-7B'den, tek seed, sorular insan kontrolünden geçmedi.

**Yapılan**
- Naive'in 30, doğru belge testinin 16 dev cevabı Gemma 4 12B (4-bit, CPU) ile puanlandı. 46 cevabın 15'i standart "belgelerde yok" cümlesiydi, kalan 31 cevaptan tekrarsız 29'u modele soruldu.
- Claude aynı 29 cevabı judge'ın kararlarını görmeden okuyup puanladı. İki kararda ayrıldılar: judge, tek derslik sorulan soruda dört derslik sayan cevabı doğru saydı (`sql-007`) ve "belgelerde belirtilmemiş" diyen cevaba "yok" yerine "yanlış" dedi (`cok-004`).
- Talimatın 5. ve 7. kuralına birer cümle eklendi, bütün cevaplar yeniden puanlandı. Yeni kararlar 29'da 29 uyuştu. 48 yapay cevapta sonuç yine 48/48.
- Bu uyum judge'ın güvenilirliği sayılmaz: talimat bu cevaplara göre düzeltildi ve karşılaştırmayı insan değil Claude yaptı.

**Sonuç** (düzeltilen talimatla)

| Doğru cevap | tek (8) | cok (8) | sql (7) | cevaplanamaz (7) | Toplam |
|---|---|---|---|---|---|
| Naive | 7 | 1 | 0 | 7 | 15/30 |

- Naive, cevaplanabilir 23 sorunun 9'unda "yok" dedi.
- Doğru belge testiyle karşılaştırma ve hata kaynakları o işin kendi kaydında.

**Dosyalar** (proje dosyaları, `judge/` klasörü): `kararlar-dev-gemma-4-12b-q4-t2.jsonl`, `q4-dev-ayrinti-gemma-t2.jsonl`, `elle-claude-dev-q4.csv`. Adında `t2` olmayanlar eski talimatla üretildi. Cevap kayıtları `naive-rag/q4-*-ytu-dev-s0.jsonl`.

### 26 Aralık 2026: Doğru belge testinin dev denemesi

Kanıtı olan 16 dev sorusu, tek seed (0), Qwen2.5-7B-Instruct 4-bit (llama.cpp, CPU). **Deneme sonucudur, rapora final sonuç olarak girmez** ve vLLM sonuçlarıyla aynı tabloya konmaz. Judge: Gemma 4 12B 4-bit, talimatın ikinci sürümü. İlk sürümle de aynı sonuç çıktı. Kararları Claude ayrıca okudu ve uyuştu, insan kontrolü yapılmadı.

| | tek (8) | cok (8) | toplam (16) |
|---|---|---|---|
| Gerekli kanıt ilk 5'te | 7 | 1 | 8 |
| Naive doğru | 7 | 1 | 8 |
| Doğru belgeyle doğru | 8 | 4 | 12 |

Naive'in 8 hatası: `arama` 4 (`tek-020`, `cok-004`, `cok-014`, `cok-034`), `arama+model` 3 (`cok-003`, `cok-013`, `cok-022`), `model` 1 (`cok-019`), `karisma` 0.

**Görülenler**
- 8 hatanın 7'sinde gerekli kanıt eksikti. Doğru belge verilince bunların 4'ü düzeldi, 3'ü düzelmedi.
- Çok adımlı sorularda tek arama iki kanıtı birden yalnızca 1 soruda getirdi.
- `cok-010`'u Naive kanıtın tamamı gelmeden doğru cevapladı: getirilen parçalarda iki dersten yalnızca birinin AKTS'si vardı, ötekini tahmin etmiş görünüyor.
- `cok-003`'te model doğru belgeyle cevabın ortasında Çinceye döndü.
- Doğru belge 4 soruyu düzeltti, hiçbirini bozmadı (işaret testi p = 0,125). 16 soru genelleme için az. Oranlar final modelde ve 84 test sorusunda, üç seed ile ölçülmeli.

**Dosyalar** (depoda değil, proje dosyalarında): `naive-rag/q4-naive-ytu-dev-s0.jsonl` (30 dev sorusu), `naive-rag/q4-oracle-ytu-dev-s0.jsonl`, `judge/q4-dev-ayrinti-gemma-t2.jsonl`. Komut: `python -m rag.oracle kaynak <naive kaydı> --details <ayrıntı dosyası>`

### 26 Aralık 2026: Contextual retrieval, dev sonucu

Aşağıdaki planla, 42 deneme ve 16 dev sorusunda (8 `tek`, 8 `cok`) ölçüldü. Test soruları açılmadı.

| Arama | Sorular | Bağlamsız | Bağlamlı | Kazanılan / kaybedilen | p |
|---|---|---|---|---|---|
| dense, ilk 5 (Naive) | hepsi (58) | %81,0 | %89,7 | 7 / 2 | 0,18 |
| | yalnızca `cok` (8) | 1 soru | 5 soru | 4 / 0 | 0,12 |
| hibrit + cross-encoder, ilk 3 (Advanced) | hepsi (58) | %81,0 | %79,3 | 1 / 2 | 1,00 |
| | yalnızca `cok` (8) | 2 soru | 3 soru | 1 / 0 | 1,00 |

- **Karar önerisi:** Önceden yazılan ölçüt karşılanmadı, contextual kapalı kalsın. Son karar ekibin.
- Bu, etkinin olmadığını göstermez. Naive'de fark için %95 aralık -1,7 ile +19,0 puan arasında, 58 soru az. Kazançların 4'ü çok adımlı sorularda. Bu bir ipucudur, sonuç değildir.
- 16 dev sorusunu insan kontrol etmedi, sonuç ön sonuçtur. Dev ve deneme sorularını da yapay zekâ yazdı.
- Yalnızca arama ölçüldü. Cevap kalitesi, Advanced'in sorgu yeniden yazması ve Agentic'in kendi yazdığı sorgular denenmedi.
- Komut: `python scripts/eval_contextual.py --advanced --out data/runs/contextual-dev.json` (CPU, fp32, yaklaşık 21 dakika). `rag/hybrid.py` `eren` branch'inden (`e07dbb8`) alındı, bu branch'e eklenmedi. `--advanced` olmadan betik burada da çalışır ve yalnızca Naive'in aramasını ölçer.
- Soru başına sıralamalar proje dosyalarında: `contextual-retrieval/deney/contextual-dev.json`.

**Eksik:** test ölçümü. Ekip ayarı dondurduktan sonra bir kez çalıştırılacak.

### 26 Aralık 2026: Contextual retrieval deneyinin planı (sonuçlara bakılmadan yazıldı)

- **Soru:** Parçalara bağlam eklemek, modele giden parçalarda kanıtın bulunma oranını artırıyor mu?
- **Betik:** `scripts/eval_contextual.py`. Aynı soruyu iki indekste arar, eşli karşılaştırır. Testi `tests/test_eval_contextual.py`.
- **Asıl ölçü:** dense aramada ilk 5 (Naive'in modele verdiği), cross-encoder'dan sonra ilk 3 (Advanced'in verdiği). `tek` sorularda kanıtlardan biri yeter, `cok` sorularda hepsi gerekir. SQL ve cevaplanamaz soruların parça kanıtı yok, ölçülmez. Diğer k değerleri yalnızca bilgi içindir.
- **İstatistik:** kazanılan ve kaybedilen sorularda iki yönlü işaret testi, fark için %95 bootstrap aralığı.
- **Ayar kararı yalnızca 42 deneme ve 16 dev sorusuna dayanır.** Contextual şu an kapalı. Açmayı önermek için ilk 5'te p < 0,05 olan bir kazanç ve Advanced'in ilk 3'ünde kayıp olmaması gerekir. Yoksa kapalı kalması önerilir.
- **Test soruları** ayar dondurulmadan açılmaz. Dondurulduktan sonraki test sonucu yalnızca etkiyi raporlar, ayarı değiştirmez. Betik testi ancak `--split test` ile okur.

### 26 Aralık 2026: Doğru belge testi

**Yapılan**
- `rag/oracle.py calistir`: modele arama sonucu yerine sorunun kanıt parçalarını verir. Gerisi Naive ile aynı.
- `rag/oracle.py kaynak`: judge kararlarını ve Naive'in getirdiği parçaları birleştirip her yanlış cevabı `arama`, `karisma`, `model` veya `arama+model` grubuna koyar. Grupların anlamı README'de, "Doğru belge testi" bölümünde.
- `rag/runs.py`'ye isteğe bağlı `keep` süzgeci, `rag/naive.py`'ye `--split dev|test` eklendi. Verilmezse eski davranış değişmez.
- `tests/test_oracle.py`: 8 test.

**Kararlar**
- Yalnızca `tek` ve `cok` soruları. SQL ve cevaplanamaz soruların kanıt parçası yok.
- Modele yalnızca kanıt verilir, yanına başka parça eklenmez. Kanıt geldiği halde yanlış cevaplanan sorular `karisma` grubunda ayrıca görünür.
- Sonuç bir sistem gibi raporlanmaz. Naive'in doğru belgeyle en çok nereye çıkabileceğini gösterir.

### 26 Aralık 2026: LLM judge

**Yapılan**
- `rag/judge.py`: YTÜ cevaplarını soru, doğru cevap ve sistemin cevabına bakarak puanlar. Dört komut: `puanla`, `rapor`, `ornek`, `uyum`. Kullanımı README'de, "LLM judge" bölümünde.
- `rag/judge_talimati.md`: puanlama kuralları.
- `tests/test_judge.py`: 8 test, model ve veri gerekmez. Sahte sunucu iki test dosyasında da kullanıldığı için `tests/conftest.py`'ye taşındı.

**Kararlar**
- Üç karar var: `dogru`, `yanlis`, `yok` (cevap vermedi). Kısmi puan yok, çok parçalı soruda bir parça eksikse karar `yanlis`. `yok` ayrı tutulur, çünkü çekimserlik H3 için ayrıca ölçülecek ve model aynı şeyi başka sözlerle söyleyebiliyor.
- Judge getirilen belgeleri görmez, yalnızca doğru cevaba bakar. Kanıta bağlılık ayrı bir ölçümdür ve yazılmadı.
- Judge sistemin adını görmez. Aynı soruya aynı cevap bir kez puanlanır, böylece iki sistem aynı cevaptan farklı puan alamaz.
- Standart "belgelerde yok" cümlesi modele sorulmaz. Elle puanlama örneğine de girmez, yoksa judge ile uyumu olduğundan yüksek gösterirdi.
- Okunamayan judge çıktısı tahmin edilmez, eksik sayılır. Eksik karar varken `rapor` çalışmaz.
- Komutlar varsayılan olarak yalnızca dev sorularına bakar, test için `--split test` yazmak gerekir.

**Sınama**
- Claude, dev sorularına kararı baştan belli 48 yapay cevap yazdı (21 doğru, 22 yanlış, 5 "yok"): başka sözlerle doğru, yanlış sayı, eksik parça, ters çevrilmiş oranlar, uydurma ve judge'a talimat veren cevap. Gemma 4 12B (4-bit, CPU, llama.cpp) 48'inde de beklenen kararı verdi.
- Bu, kodun ve kuralların çalıştığını gösterir, judge'ın güvenilirliğini göstermez: cevapları ve kuralları aynı model yazdı, gerçek sistem cevapları daha belirsizdir. Güvenilirlik elle puanlanan cevaplarla (`ornek`, `uyum`) ölçülecek.
- Tekrar için: Gemma'yı `llama_cpp.server` ile `--n_ctx 4096` ve `--use_mlock false` ile başlatın (15 GB bellekte ikincisi olmadan açılmıyor), sonra `python yapay_sinama.py cikti.jsonl`. Betik, cevaplar ve kararlar proje dosyalarında, `judge/` klasöründe.

### 26 Aralık 2026: 200 sorunun ikinci kontrolü

İsmail'in isteğiyle Claude soruları yeniden kontrol etti. İnsan kontrolü hâlâ yapılmadı.

**Yapılan**
- 100 belge sorusunun cevabı kanıt parçalarıyla karşılaştırıldı, aynı konuda farklı bilgi veren başka parça arandı.
- 50 SQL cevabı, veritabanının kaynağı olan sınav ve ders programı PDF'leriyle karşılaştırıldı. Hepsi uyuştu.
- 50 cevaplanamaz sorunun konusu daha geniş anahtar kelimelerle yeniden arandı, veride cevap bulunmadı.

**Düzeltilen iki soru**
- `cok-038`: yüksek lisans tez jürisi için uygulama esasları 3 üye, lisansüstü yönetmeliği 3 veya 5 üye diyor. İki belge çeliştiği için soru, cevap ve kanıt değiştirildi.
- `sql-049`: iki yüksek lisans dersinin finali programda yazmıyor. Soru artık açıkça yayımlanan final programını soruyor.

**Eksik**
- YÖ-007, YÖ-014, YÖ-097 ve YÖ-103'ün asılları indirilemedi (`kalite.yildiz.edu.tr` bağlantıyı kapattı). YÖ-103'e dayanan 2 cevap fakültenin staj ilkeleriyle de uyuşuyor. Kalan 9 soru asıl belgeyle karşılaştırılmalı: `tek-008`, `tek-009`, `tek-023`, `tek-024`, `tek-025`, `tek-026`, `tek-027`, `cok-024`, `cok-042`.
- Bazı dev ve test soruları aynı parçaya dayanıyor (ör. `cok-003` ve `tek-001`). Bölüşüm değiştirilmedi.

### 26 Aralık 2026: YTÜ-RAG-QA için 200 soruluk taslak

**Yapılan**
- İsmail'in isteğiyle Claude 200 soru yazdı: tek adımlı, çok adımlı, SQL gerektiren ve cevaplanamaz türlerinden 50'şer. 30'u dev (8, 8, 7, 7), 170'i test.
- `scripts/check_questions.py`: alanları, tekrarları, kanıt kimliklerini, SQL sorgularının çalışıp sonuç döndürdüğünü ve dağılımı denetler. `--show-sql` sorgu sonuçlarını cevapların yanına yazar. Testi `tests/test_check_questions.py`.
- Denetim 200 soruda hata bulmadı. Komut: `python scripts/check_questions.py data/questions/ytu_rag_qa.jsonl`

**Biçim** (her satır bir soru)
- `id`, `type` (`tek`, `cok`, `sql`, `cevaplanamaz`), `question`, `answer`, `evidence`, `sql`, `split` (`dev`, `test`), `writer`, `checker`.
- `evidence` parça kimlikleridir. `tek` türünde birden çok kimlik varsa herhangi biri yeter, `cok` türünde hepsi gerekir. SQL ve cevaplanamaz sorularda boştur, SQL sorularının kanıtı `sql` alanındaki sorgudur.
- Cevaplanamaz soruların cevabı `rag/prompts.py` içindeki cümlenin aynısıdır.

**Kararlar**
- `writer` alanında `claude` yazar, `checker` boştur. Soruyu kontrol eden kişi adını `checker` alanına yazar.
- Soru dosyası depoya konmadı: depo herkese açık ve test soruları görünür olurdu. Dosya `data/questions/ytu_rag_qa.jsonl` konumuna yerleştirilir.
- Türlerin eşit dağılımı varsayımdır, ekip değiştirebilir.

**Eksik**
- Hiçbir soruyu insan kontrol etmedi. Betik cevabın doğruluğunu veya sorunun açıklığını denetlemez.
- Cevaplanamaz sorularda bilginin veride olmadığı anahtar kelime aramasıyla kontrol edildi, bütün parçalar tek tek okunmadı.
- Çok adımlı bazı soruların kanıtı aynı belgenin iki maddesidir. Bunlarda tek arama ikisini de getirebilir.
- YÖ-007, YÖ-014, YÖ-097, YÖ-103 ve DD-007'ye dayanan cevaplar asıl belgeyle karşılaştırılmalı.

### 25 Aralık 2026: Ekip için başlangıç paketi

**Yapılan**
- `AGENTS.md`: projeyi hiç bilmeyen bir yapay zekâya verilecek tek dosya. Araştırma sorusu, durum, kurulum, veri, sabitler, yeni sistem yazma biçimi, deney ve depo kuralları. `CLAUDE.md` yalnızca ona yönlendirir, böylece Claude Code da aynı kuralları okur.
- `ytu-veri-paketi-v1.zip`: normal veri, bağlamlı veri, `ytu.db`, HotpotQA ve iki hazır YTÜ indeksi. Eski iki zip'in (`ytu-temiz-veri-v1.zip`, `ytu-baglamli-veri-v1.zip`) yerine geçer. Veri değişmedi. İçindeki `data/SHA256SUMS` ile dosyalar denetlenir.

**Kararlar**
- Rehber proje önerisi PDF'i, kod ve bu günlükten yazıldı. Ekibin henüz onaylamadığı çalışma düzeni "öneri", belirsiz konular "Henüz karar verilmeyenler" diye ayrıldı.
- Rehber zip'in içinde de var: `ONCE-BENI-OKU.md`, `AGENTS.md` ile aynı metin. Adı farklı, çünkü zip depo kökünde açılınca depodaki `AGENTS.md` dosyasının üzerine yazmamalı. Git bu kopyayı yok sayar. Rehber sonradan değişirse depodaki `AGENTS.md` geçerlidir.
- `data/README.md` zip'e konmadı, yoksa zip açılınca depodaki güncel sürümün üzerine yazardı.

**Eksik**
- HotpotQA indeksi zip'te yok, `python scripts/build_index.py hotpotqa` ile kurulur.

### 25 Aralık 2026: PR 4 `main`'e birleştirildi

- Ortak arama, Naive RAG, contextual retrieval ve bu günlük artık `main`'de. İsmail onayladı.
- Squash yerine merge commit kullanıldı, çünkü `ismail` kullanılmaya devam ediyor. Squash yapılsaydı sonraki PR'larda aynı değişiklikler yeniden görünür ve çakışabilirdi.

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

**Ölçüm** (42 deneme sorusu, yalnızca arama, cevap kalitesi ölçülmedi)
- Doğru parça ilk 5'te: ikisinde de %92,9. İlk 3'te: bağlamsız %85,7, bağlamlı %90,5. İlk 10'da: %100 ve %97,6. Tam tablo README'de.
- Doğru parçanın sırası 8 soruda iyileşti, 7 soruda kötüleşti, 27 soruda aynı kaldı. Bu kadar soruyla bir kazanç gösterilemiyor, seçenek bu yüzden kapalı duruyor.
- İyileşen örnek: "Diplomamı kaybettim" (6. sıradan 3.'ye). Kötüleşen örnekler: "Final sınavını kaçıran öğrenciye mazeret hakkı" (2'den 6'ya), "Azami sürem doldu ve tek dersim kaldı" (4'ten 11'e).
- Olası nedenler (ayrıca denenmedi): parçaların başında belge ve madde adı zaten vardı. Bağlam metni uzattığı için e5'in 512 token sınırını aşan parça sayısı 47'den 108'e çıktı, bu parçaların sonu aramada görünmüyor.
- Yöntemin asıl halinde BM25 de var. Bizde henüz BM25 yok, Advanced RAG'de eklenirse karşılaştırma tekrarlanmalı.
- İndeksi bfloat16 ile kurup vektörleri de bfloat16'da normalize etmek sıralamayı değiştiriyor (ilk 5: %95,2). Buradaki sayılar fp32 ile, betiklerin varsayılanıyla alındı.

**Dosyalar**
- `shasum -a 256 data/processed/ytu_chunks_contextual.jsonl` şunu vermeli: `90af98c0fe4e4bf9fc4acc18b281fbfdd4ce79b0892ab4bf6c3178ea13e872fc`
- `ytu-baglamli-veri-v1.zip`: bu dosya ve iki hazır YTÜ indeksi (bağlamsız ve bağlamlı). `ytu-temiz-veri-v1.zip` açıldıktan sonra depo kökünde açılır.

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
