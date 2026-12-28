# Mert'in çalışma günlüğü

WP2: Agentic RAG, SQL aracı, verimlilik ölçümü ve SQL sorularının hata analizi. Branch: `mert` (`eren` ve `ismail` 27 Aralık halleriyle birleştirildi), [PR 6](https://github.com/ismailucrn/YZM5109-LLM-Final-Project/pull/6).

**Nasıl okunur:** Önce "Şu anki durum" ve "Açık sorunlar", sonra "Buradan devam etmek için". Ayrıntı ve ölçümler "Kayıtlar"da, en yeni üstte. Denenip vazgeçilenler de yazılır, aynı şey iki kez denenmesin. Depo herkese açıktır: buraya veri, kişisel bilgi veya anahtar yazılmaz.

## Şu anki durum

| Parça | Durum |
|---|---|
| Agentic RAG (`rag/agentic.py`), araçlar (`rag/tools.py`) | 4-bit 7B ve e5 ile çalışıyor. Araç kullanmadan "belgelerde yok" deme sorunu açık. vLLM ile denenmedi |
| HotpotQA ve prompt injection'a bağlantı | Kod hazır, çalıştırılmadı |
| Verimlilik ölçümü (token, gecikme, adım, GPU) | Kod hazır (`rag/efficiency.py`), kullanımı README'de. Son deneylerle çalıştırılacak |
| SQL sorularının hata analizi | Bitti: 43 test sorusu, 129 cevap. Doğru/yanlış judge'ın, nedenler Claude'un. İnsan kontrolü bekliyor |
| Rapor, WP2 bölümü | İngilizce taslak tamam: [wp2-report-draft.md](wp2-report-draft.md). İnsan etiketleri bekliyor |
| Ortak rapor | [report/main.tex](../report/main.tex): IEEE şablonunda tek İngilizce rapor. Derleniyor, 6 sayfa. Ekibin onayı eksik |

## Buradan devam etmek için

1. `git checkout mert`, sonra veri paketini depo kökünde açın ve `pip install -r requirements.txt` çalıştırın (AGENTS.md, "Kurulum").
2. `python -m pytest tests` model ve veri olmadan çalışır.
3. OpenAI uyumlu bir sunucu başlatın. Araç çağrısını desteklemeli: vLLM komutu README'de, 8 GB GPU için llama.cpp komutu aşağıdaki "4-bit 7B ile ilk deneme" kaydında. Adresi `RAG_LLM_BASE_URL`, model adını `RAG_LLM_MODEL` ile verin.
4. `python -m rag.agentic "YZM5109 finali ne zaman?"` ajanın her araç çağrısını ekrana yazar.

Çalıştırma kayıtları `data/runs/` altındadır ve git'e girmez. Bu günlükte adı geçen kayıtları Mert'ten isteyin.

## Tasarım

- **Döngü:** LangGraph'ta iki düğüm, model ve araçlar. Bir adım bir model çağrısıdır. En fazla 8 adım, son cevap dahil.
- **Bitiş nedenleri** (`stop_reason`): `cevap`, `tekrar` (bütün çağrılar daha önce yapılmış), `belge-siniri` (araç çıktıları 40.000 karaktere yaklaştı), `adim-siniri`. Son üçünde model, araçlar kapalıyken bir kez daha çağrılır ve topladığıyla cevap verir.
- **Hatalar:** bozuk SQL, bozuk JSON veya olmayan araç modele hata olarak döner ve `steps` içinde görünür.
- **SQL ipuçları:** olmayan veya belirsiz sütunda ilgili tabloların sütunları, tarih çıkarmada `julianday`, olmayan `donem`, `seviye` veya `sinav_turu` değerinde geçerli değerler hata mesajında verilir. Araç açıklamasına yazılmaz (26 Aralık kaydı).
- **SQL:** dosya salt okunur açılır, SELECT dışındaki her şey (ATTACH ve PRAGMA dahil) reddedilir. En fazla 30 satır döner, sonsuz sorgu kesilir.
- **Kayıt:** `llm` adımlarındaki `messages` yalnızca o adımda eklenen mesajlardır. `shown_ids`, modele gösterilen bütün parçalardır.

## Ortak kodda değişenler

- `rag/llm.py`: `chat` isteğe bağlı `tools` alır. Verilmezse istek eskisiyle aynı.
- `rag/hotpot_eval.py`: birden çok arama yapan sistemde dayanaklar bütün aramalardan sayılır. Üç sistem verilirse işaret testi her ikili için yazılır.
- `rag/injection.py` ve `scripts/run_hotpotqa.py`: Agentic eklendi ve varsayılan listeye girdi.

## Ekibin onaylaması gerekenler

- **SQL ipuçları:** hata mesajları yalnızca Agentic'te var ve onun lehine çalışıyor. Raporda sistemin parçası olarak anlatılmalı.
- **Arama:** `search_docs`, Naive ile aynı dense ilk 5'i kullanır. Böylece Naive ile fark yalnızca ajandan gelir. Advanced'in hibrit araması kullanılmıyor.
- **Tarih:** `get_date` hep 2026-12-25 Cuma döner. "Bugün" veya "yarın" geçen sorular bu tarihe göre yazılmalı.
- **Sunucu:** Agentic için bağlam uzunluğu 32768 olmalı. Karşılaştırma için üç sistem de aynı sunucu ayarıyla çalışmalı.

## Açık sorunlar

- **Araç çağırmadan çekimser kalma:** 42 deneme sorusunun 14'ünde ajan hiç arama yapmadan "Bu bilgi belgelerde yok." dedi. Hepsinin cevabı belgelerde var. Olası neden, ortak talimattaki "belgelerde yoksa" cümlesi. Düzeltilmezse H3 (cevaplanamaz sorular) yanlış ölçülür. İki çözüm denendi (26 Aralık kaydı), ikisi birlikte daha çok doğru parça getirdi, ama 30 dev sorusunda doğruluk kazancı gösterilemedi. Varsayılan yapılmadı.
- **Bozuk araç çağrısı: çözüldü.** Nedeni llama.cpp'nin örnekleme sırasıydı, Eren düzeltti (`60a6364`). Son YTÜ test kayıtlarında bozuk cevap yok. Bu günlükteki 26 Aralık ölçümleri eski ayarla alındı, rapora girmez.
- **Tek arama:** Ajan ilk arama boşa çıkınca yeniden aramıyor. 42 sorunun yalnızca 1'inde birden çok araç çağırdı.
- **Araç seçimi:** "Bu dönem" diye sorulan bazı sınav ve ders programı sorularında ajan SQL yerine belge arıyor. SQL ipuçları bunu düzeltmez. YZM5109 final sorusunda 5 seed'in 5'inde SQL yerine belge aradı ve "belgelerde yok" dedi.

- **Zayıf sorgular:** En iyi varyantta bile doğru parça 42 sorunun yaklaşık 29'unda geliyor, Naive 39'unda buluyor. Kaçanların çoğunda ajan soruyu fazla kısaltıyor (ör. "Okulu bir dönem dondurabilir miyim?" için "okul dönmesi").

## Kayıtlar

### 27 Aralık 2026: Son teslim sürümü

- **Kontrol sayısı:** Mert bildirdi, ekip 200 sorunun hepsini kontrol etti. Rapor, AI kaydı ve konuşma metni buna göre değişti. Soru başına yazılı karar yalnızca 45 soruda var, raporda bu da yazıyor.
- İsmail AI kaydındaki bölümünü ve raporu onayladı (Mert'in bildirdiği). Raporda her üyenin katkısı ayrı paragraf oldu.
- `ismail` branch'i birleştirildi. Zip'i Mert yükleyecek.

### 27 Aralık 2026: İsmail'in judge çıktıları işlendi

- `judge-ciktilari.zip` `data/judge/` içine açıldı (git'e girmez). `rag.judge rapor` burada yeniden çalıştırıldı, çıktı İsmail'in `rapor-test-asil.txt` dosyasıyla aynı. Bağlılık sayıları (55,6 / 54,9 / 51,5) ve kappa (0,92) da yeniden üretildi.
- Rapora bu komutun terminal görüntüsü kondu (`report/run2.png`). İsmail'in tablosu eklenmedi: sayıları Tablo I ve II'de zaten var, resmi de terminal görüntüsü değil.
- `tek-023`: Advanced üç seed'de de `dogru`. Daha katı bir cevapla tek adımlı doğruluğu 2,4 puan düşerdi.
- İsmail 50 judge etiketine sonradan baktığını yazmış. Rapora "bağımsız değil" notuyla girdi.
- `ismail` branch'i "ekip 200 soruyu kontrol etti" diyordu, rapor 45 diyordu. Mert, İsmail'in sayısının doğru olduğunu bildirdi, yukarıdaki kayda bakın.

### 27 Aralık 2026: Raporda iki bölüm düzenlendi

- Mert'in isteğiyle "Limitations" içindeki insan doğrulaması maddesi çıkarıldı. Bilgi raporda duruyor: özet, Data B (45/170 soru), judge bölümü ve hata analizinin girişi.
- "Use of AI Tools" yeniden yazıldı: ekibin kararları ve Claude'un ekip yönlendirmesiyle yaptıkları ayrı yazıyor. Soru, cevap ve etiket taslaklarını Claude'un yazdığı hâlâ belirtiliyor.

### 27 Aralık 2026: Teslim zip'i ve ortak AI kullanım kaydı

- `python scripts/teslim_paketi.py`: rapor, kod, veri, koşu kayıtları ve AI kaydını tek zip'te toplar (`data/teslim/`, git'e girmez), eksik dosyaları listeler. Kod son commit'ten alınır. Eksikler gelince aynı komut yeniden çalıştırılır.
- `docs/ai-usage-log.md`: üç kişinin İngilizce AI kullanım kaydı. **İsmail'in bölümü taslak:** Claude günlüğünden çıkardı, istekleri çoğunlukla kayıtlı değil. İsmail düzeltip onaylamalı.
- **Eksik (İsmail'de):** `report/run2.png` ve `data/judge/` için `kararlar-test.jsonl`, `ayrinti-test-asil.jsonl`, `rapor-test-asil.txt`, `ek-test-asil.txt`, `elle-claude-test-50.csv`.

### 27 Aralık 2026: 45 test sorusunun elle kontrolü

- 170 test sorusundan rastgele 45'i (seed 5109: 12 tek adımlı, 12 çok adımlı, 12 SQL, 9 cevaplanamaz) Mert elle kontrol etti. Listeler ve kararlar `data/questions/soru_kontrol_*.md`, git'e girmez.
- **Sonuç:** 44 doğru, 1 kararsız, yanlış cevap yok. Kararsız olan `tek-023`: yerel kredisi olmayan dersler için ikinci bir şart var, cevapta yok. Advanced üç seed'de de yalnızca ilk şartı söylüyor. Cevap daha katı olsaydı tek adımlı doğruluğu en çok 2,4 puan düşerdi (3/126). Judge kararları bu bilgisayarda olmadığı için bu sorudaki kararlar kontrol edilmedi.
- Soru dosyası değiştirilmedi. Rapor güncellendi. WP taslaklarındaki ve sunumdaki "hiç kimse kontrol etmedi" cümleleri artık eski.
- Eren'in koşu ekran görüntüsü rapora eklendi (`report/run1.jpg`, git'e girmez).

### 27 Aralık 2026: Tek rapor ve sunum notları

- `eren` (içinde `ismail` ile) `mert`'e birleştirildi, çakışma çıkmadı.
- `report/main.tex`: üç taslak IEEE konferans şablonunda tek İngilizce raporda toplandı. Özet, giriş, ilgili çalışmalar, tartışma, sonuç, bireysel katkılar ve AI kullanımı eklendi. SQL hata analizi WP2'den, çok adımlı WP3'ten, bağlılık WP1'den alındı. Yeni deney yok.
- **Denetim:** rapordaki her sayı üç taslakta otomatik arandı. Kaynaklar arXiv, doi.org ve kendi sayfalarından doğrulandı. Sayıların tablolarda doğru yerde olduğunu ekip de okumalı.
- **PDF:** Tectonic 0.17.0 ile derlendi (`tectonic -X compile report/main.tex`), 6 sayfa, sayfalar gözle kontrol edildi. Overleaf'in pdfLaTeX'iyle denenmedi. PDF depoda değil.
- **Öğrenci numaraları** depoda yok. `report/numaralar.tex` dosyasından okunur, bu dosya git'e girmez. Teslim PDF'i Mert'in bilgisayarında derlenmeli.
- **Eksik:** `run1.png` ve `run2.png` ekran görüntüleri yok, yerlerinde kırmızı TODO çıkar. Bireysel katkıları herkes kendisi onaylamalı.
- Mert'in konuşma metni ve olası sorular depoda değil: `data/sunum-mert.md`.

### 27 Aralık 2026: WP2 taslağına judge sayıları girildi

- `ismail` (`2e2127c`) ve `eren` (`54a9690`) çakışmadan birleştirildi. Taslakta `[PENDING]` kalmadı.
- **Araştırma sorusunun cevabı:** bu modelde ajan ek maliyetine değmiyor, SQL aracının gerektiği sorular dışında. Doğru cevap başına token: Naive 4.860, Advanced 3.990, Agentic 7.810.
- **SQL:** judge'a göre 129 cevabın 31'i doğru (%24,0). Claude'un önceki okuması 37 diyordu, 8 cevapta ayrılıyorlar. Raporda judge'ın sayısı var, böylece WP1 tablosuyla aynı. Nedenler İsmail'in `scripts/analiz_hata.py` dosyasıyla birebir aynı.
- **SQL hata bölümü iki yerde var:** burada ve [hata-analizi-sql-cok-adimli.md](hata-analizi-sql-cok-adimli.md) içinde. Son rapora yalnızca biri girmeli.
- **Kanıta bağlılık:** Eren'in 712 kararıyla `rag.baglilik rapor` yeniden çalıştırıldı, sayılar Eren'in günlüğüyle aynı.
- **Doğrulanmayan:** judge'ın ayrıntı dosyası (`ayrinti-test-asil.jsonl`) Mert'in bilgisayarında yok. Doğruluk sayıları WP1 taslağından alındı, yeniden hesaplanmadı.

### 27 Aralık 2026: SQL etiketleri için elle kontrol dosyası

- `scripts/etiket_kontrol.py hazirla`, 129 SQL cevabından 20'sini `data/questions/sql_etiket_kontrol.md` dosyasına koyar (depoya girmez). Claude'un etiketi dosyada yazmaz. Doldurulunca `karsilastir` uyumu hesaplar.
- Her soru en çok bir kez, her hata türü en az bir kez var. Örneklem türlere göre seçildi, bu yüzden içindeki doğru oranı bütün cevapların oranı değildir.
- Etiketler `scripts/wp2_etiketler.py` dosyasına taşındı, `analiz_wp2.py` çıktısı değişmedi.
- **Eksik:** dosyayı Mert dolduracak. Uyum düşükse etiketler ve rapordaki SQL sayıları gözden geçirilecek.

### 27 Aralık 2026: Raporun WP2 bölümü ve SQL hata analizi

- `eren` (`2be7401`) ve `ismail` (`c47d584`) çakışmadan birleştirildi.
- **Yeni dosyalar:** [wp2-report-draft.md](wp2-report-draft.md) ve sayıları üreten `scripts/analiz_wp2.py`. Etiketler `scripts/wp2_etiketler.py` içindedir, kayıtlarla çelişirse betik durur.
- **Kayıtlar:** Eren'in 4-bit koşuları (`60a6364`), YTÜ testinin 170 sorusu, seed 0, 1, 2.
- **SQL:** 129 cevabın 37'si doğru (Claude'un okuması, judge değil). En sık hata, değeri veritabanındaki yazımıyla aramamak (34). Sonra hiç SQL çağırmamak (23).
- **İpucu denetimindeki eksik:** "Lisansüstü" değeri akademik takvimde geçtiği için geçerli sayılıyor, ama ders ve sınav tablolarında "Yüksek Lisans" yazıyor. 11 cevabı etkiledi. Test görüldüğü için **düzeltilmedi**, raporda yazıldı.
- **Boş sonuç:** son sorgusu 0 satır dönen 40 cevabın 38'inde ajan "belgelerde yok" dedi, hiçbirinde yeni sorgu yazmadı.
- **Tek araç:** 510 cevabın hiçbirinde birden çok belge araması yok. H2'nin "zincirleme arama" gerekçesi bu modelde gerçekleşmedi.
- **Eksik:** judge doğruluğu, H1-H3 yorumu, etiketlerin insan kontrolü, ekran görüntüleri.

### 26 Aralık 2026: SQL ipuçları hata mesajına kondu

4-bit 7B, seed 0, 1, 2. **Rapora girmez.** 7 dev SQL sorusu ve Claude'un aynı hata türleri için yazdığı 12 yoklama sorusu. Yoklama soruları sete girmez. Doğruluk otomatik kuralla puanlandı.

| Varyant | Dev (21'de) | Yoklama (36'da) | SQL kullanılmayan (57'de) |
|---|---|---|---|
| Önceki hali | 8 | 10 | 11 |
| Açıklamaya tarih notu | 3 | 4 | 37 |
| Açıklamaya sınıf notu | 10 | 9 | 29 |
| Açıklamaya sütun notu | 3 | 6 | 39 |
| Açıklamaya üçü birden | 6 | 6 | 28 |
| **Hata mesajında ipucu (alındı)** | **17** | **9** | **11** |
| İpucu ve ret kuralı | 10 | 11 | 23 |
| İpucu ve sınıf notu | 12 | 8 | 29 |

- **Açıklamayı uzatmayın.** Eklenen her not, ajanın SQL yerine belge aramasına yol açtı. Daha önceki `donem` örneği de aynı nedenle zarar vermiş olabilir. İpuçları hata mesajında verilince araç seçimi değişmedi.
- **Neden işe yarıyor:** dev'de hata alan soruların önceden 6'sından 2'si, şimdi 12'sinden 11'i sonunda çalışan bir sorguya ulaşıyor. Yoklamada 13'te 4'ten 17'de 8'e çıktı.
- **Sınırı:** ipuçları dev sorularındaki hatalara bakılarak yazıldı, yani 8'den 17'ye çıkış iyimserdir. Yoklama sorularında doğruluk artmadı. 19 soruda soru bazında fark anlamlı değil (5 iyi, 1 kötü, p = 0,22). Gerçek etki test bölümünde görülecek.
- **Yan etki:** diğer 23 dev sorusunda 69 cevabın 65'i aynı kaldı, değişen 4 cevap önceden de yanlıştı. Token 2731'den 3107'ye çıktı (%14).
- **Denetim:** eski 168 sorgu yeniden çalıştırıldı. Yeni denetimin durdurduğu 17 sorgunun hepsi zaten yanlış veya boş sonuç veriyordu.
- **Ret kuralı kapalı kaldı.** İpucuyla birlikte dev'de 17 yerine 10 doğru verdi.

Kayıtlar: `data/runs/sql-varyant-q4.jsonl`, `agentic-ipucu-ytu-dev-q4-s*.jsonl`, betikler `sql_deneyi.py`, `sql_rapor.py`, `dev_ipucu.py`.

**Sırada:** araç seçimi (yukarıdaki açık sorun). Açıklamayı uzatmadan, belki kısaltarak denenmeli.

### 26 Aralık 2026: 30 dev sorusunda Naive ve iki Agentic varyantı

4-bit 7B (llama.cpp), seed 0, 1, 2. **Rapora girmez.** Test bölümü çalıştırılmadı. "Ret": net talimat ve araçsız ilk cevabı reddetme birlikte.

| | Naive | Agentic (şu anki) | Agentic (ret) |
|---|---|---|---|
| Doğru cevap, 30 soruda (3 seed) | 15 / 14 / 15 | 14 / 11 / 14 | 17 / 13 / 15 |
| Üç seed'de de doğru | 13 | 9 | 11 |
| Tek adımlı (8) | 7 / 7 / 6 | 4 / 3 / 4 | 5 / 5 / 6 |
| Çok adımlı (8) | 1 / 0 / 2 | 2 / 2 / 1 | 5 / 2 / 3 |
| SQL (7) | 0 / 0 / 0 | 3 / 1 / 4 | 2 / 1 / 1 |
| Cevaplanamaz (7) | 7 / 7 / 7 | 5 / 5 / 5 | 5 / 5 / 5 |
| Soru başına token | 2283 | 2731 | 3911 |
| Soru başına süre (sn) | 1,52 | 2,29 | 3,17 |

- **Puanlar geçici.** Judge modeli seçilmediği için cevapları Claude, `rag/judge_talimati.md` kurallarıyla ve sistem adını görmeden puanladı. İnsan kontrolü yok. Soru taslağı da Claude tarafından yazıldı. Final judge ile yeniden puanlanmalı.
- **Ret kuralı kararı verilemedi.** Şu anki haline göre soru bazında fark hiçbir seed'de anlamlı değil (işaret testi p = 0,51, 0,63, 1,00). Tek ve çok adımlıda daha iyi, SQL'de daha kötü görünüyor, token %43 fazla. 30 soru küçük farkları ayıramaz.
- **Ret kuralı SQL'de neden kötü:** kesin değil. Bir vize tarihi sorusunda seed 0 ve 1'de ajan SQL yerine belge aradı ve "belgelerde yok" dedi, şu anki hali aynı soruyu seed 0'da SQL ile doğru cevapladı.
- **SQL hataları** (iki varyantta 82 sorgunun 32'si hata verdi):
  1. Birleştirmede tablo adı yazılmayan veya uydurulan sütun. Hatadan sonra düzeltemeyip "belgelerde yok" diyor.
  2. Tarihleri doğrudan çıkarma. SQLite yalnızca yılları çıkarıyor, fark 1 geliyor. `julianday` gerekir.
  3. Sınıf düzeyini `sinif` yerine `seviye` sütununda arama. Sonuç 0 geliyor ve ajan bunu gerçek sanıyor.
- **Bozuk araç çağrısı:** 180 ajan cevabının 2'sinde ham çağrı metni cevap olarak döndü (açılış etiketi bozuk). `parse_raw_calls` bunu yakalamıyor. 4-bit modele özgü olabilir, vLLM'de bakılmalı.

Kayıtlar: `data/runs/{naive,agentic,agentic-ret}-ytu-dev-q4-s{0,1,2}.jsonl`, betikler `data/runs/dev_deneyi.py` ve `dev_puan.py`, puanlar `data/runs/dev-puan-claude.jsonl`.


### 26 Aralık 2026: Verimlilik tablosu ve GPU belleği

- `rag/efficiency.py tablo`: üç sistemin kayıtlarından token, süre (ortalama, ortanca, %95), model çağrısı, arama, araç çağrısı ve oranları yazar. Seed'ler arası ortalama ve standart sapma verir. Model ayarı, seed veya embedding aygıtı farklıysa uyarır.
- `rag/efficiency.py gpu`: bir komut çalışırken GPU belleğini 0,5 saniyede bir örnekler.
- **Deneme** (4-bit 7B, 8 deneme sorusu, rapora girmez): en yüksek bellek Naive'de 7.148, Agentic'te 7.179 MiB. Fark yok denecek kadar az, çünkü sunucu belleği baştan ayırıyor. Agentic, Naive'den sonra aynı sunucuda çalıştığı için sayılar bağımsız da değil. Raporda GPU belleği sistem farkı olarak yorumlanmamalı, sunucu ayarıyla birlikte verilmeli.
- `rag/advanced.py` kayıtlarıyla denenmedi, bu bilgisayarda Advanced kaydı yok. Adım biçimi (`search`, `rerank`, `llm`) koddan kontrol edildi.
- Eren'in Mac'inde `gpu` komutu çalışmaz (`nvidia-smi` yok). Son deneyler orada yapılacaksa bellek başka yolla ölçülmeli.

### 26 Aralık 2026: `ismail` branch'i alındı, ajana `--split` eklendi

- `ismail` (`1a694bd`) `mert`'e merge commit ile birleştirildi: LLM judge, doğru belge testi, soru denetimi ve `AGENTS.md`. Tek çakışma README'deki "hazır olanlar" satırıydı.
- `python -m rag.agentic --questions ... --split dev|test`: Naive'deki seçeneğin aynısı. `rag/advanced.py` içinde henüz yok.
- Ajan kayıtlarının judge ile okunabildiği sahte judge ile sınandı. Gerçek judge modeliyle ve YTÜ-RAG-QA dosyasıyla denenmedi, soru dosyası henüz bu bilgisayarda yok.
- `rag/oracle.py kaynak` ajan için kullanılamaz: getirilen parçaları `search` adımlarından okur, ajanda bunlar `tool` adımlarında ve `shown_ids` alanındadır.

**Sırada:** soru dosyası gelince net talimat ve ret kuralını 30 dev sorusunda, doğrulukla karşılaştırmak. Test soruları açılmayacak.

### 26 Aralık 2026: Araçsız cevap sorunu, dört varyant

**Soru:** Ajanın hiç aramadan "belgelerde yok" demesi nasıl önlenir? Geliştirme denemesidir, rapora girmez: 4-bit model, yapay zekâ yazımı sorular.

- **Net talimat:** "Cevaplamadan önce gereken araçları çağır." cümlesinin yerine: *"Sana başta hiçbir belge verilmez. Her soruda önce en az bir araç çağır. "Bu bilgi belgelerde yok." cümlesini yalnızca araçları çağırdıktan sonra, cevap sonuçlarda yoksa yaz."*
- **Ret:** İlk yanıtta araç yoksa cevap kabul edilmez, bir kez daha sorulur. Kodda `AgenticRAG(..., require_tool=True)`, varsayılan kapalı. Reddedilen yanıt token'a ve adım sayısına dahildir.

42 cevaplanabilir ve 10 cevaplanamaz soru, seed 0, 1 ve 2 (her hücre üç seed'in sayıları):

| | Mevcut | Net talimat | Ret | İkisi birlikte |
|---|---|---|---|---|
| Doğru parça modele ulaştı (42) | 16, 14, 15 | 25, 21, 24 | 23, 22, 24 | 30, 27, 30 |
| Hiç araç çağırmadı (42) | 15, 18, 16 | 11, 14, 11 | 0, 4, 0 | 0, 3, 0 |
| Cevap varken "belgelerde yok" (42) | 21, 16, 22 | 14, 15, 14 | 6, 4, 6 | 3, 7, 3 |
| Cevap yokken "belgelerde yok" (10) | 10, 9, 10 | 10, 10, 10 | 7, 6, 6 | 8, 7, 8 |
| Soru başına token (42 soru) | 2772 | 3216 | 4197 | 4343 |

- İki çözüm de mevcut halden iyi (işaret testi, üç seed toplamı: talimat 13'e 1, p = 0,002; ret 13'e 0, p < 0,001). İkisi birlikte, tek başına talimattan da iyi (9'a 0, p = 0,004).
- **Bedeli:** token %57 artıyor. Cevaplanamaz sorularda standart cümle azalıyor. Bazı cevaplar aynı şeyi başka sözle söylüyor, bazıları gerçekten uydurma (ör. kablosuz internet için genel tarif). Sayım metin eşleştirmesidir, ayrımı LLM judge yapmalı.
- Mevcut haldeki yüksek çekimserlik yanıltıcı: cevaplanamaz 10 sorunun 6'sında model hiç aramadan "yok" dedi.
- Cevapların doğruluğu puanlanmadı, yalnızca doğru parçanın gelip gelmediği sayıldı.

**Geçersiz ilk deneme:** Zorunluluk önce sunucunun `tool_choice="required"` ayarıyla denendi. llama.cpp araçtan önce serbest metne izin verdiği için model "belgelerde yok" yazıp 512 token'da kesildi, araç hiç çağrılmadı. Kural bu yüzden sunucuya değil döngüye kondu. `agentic-varyant-q4.jsonl` içindeki `zorunlu` ve `ikisi` satırları kullanılmamalı.

**Yöntem notu:** Ret varyantları yalnızca modelin hiç araç çağırmadığı 121 çalıştırmada yeniden koşuldu, diğerlerinde kural etkisizdir ve eski kayıt kullanıldı. İlk koşuda iki istek aynı anda gittiği için bu kayıtlardaki süreler kullanılamaz. 4-bit model ara sıra Çince veya Kiril harfli bozuk metin üretiyor.

**Dosyalar** (`data/runs/`): `agentic-varyant-q4.jsonl`, `agentic-varyant-ret-q4.jsonl`, `cevaplanamaz-prob-sorulari.jsonl`, `varyant_deneyi_1.py`, `varyant_deneyi_2.py`.

### 25 Aralık 2026: 4-bit 7B ile ilk deneme

Geliştirme denemesidir, rapora girmez: model 4-bit, sorular yapay zekâ yazımı, tek seed. Cevapların doğruluğu puanlanmadı.

| 42 deneme sorusu, seed 0 | Naive | Agentic |
|---|---|---|
| Doğru parça modele ulaştı | 39 | 17 |
| "Belgelerde yok" dedi | 5 | 21 |
| Soru başına token | 2078 | 2889 |
| Soru başına süre, ortalama (sn) | 1,66 | 2,74 |

- Araç kullandığı 28 soruda doğru parça 17 kez geldi. Naive aynı 28 soruda 26 kez buldu. Yani ajanın yazdığı sorgular da asıl sorudan kötü.
- Bütün sorular modelin kendi cevabıyla bitti, adım veya belge sınırına takılan olmadı. En uzun istek 4.113 token.
- **SQL:** 6 yeni soruyla (`data/runs/prob-sorulari.jsonl`, Claude yazdı) 5'er seed denendi. SQL yazdığında çoğunlukla doğru: derslik sorusu 4/5, sınav sayısı 4/5, AKTS 5/5. "Finallere kaç gün kaldı" 0/5, tarihleri karıştırıyor.
- **Geri alınan değişiklik:** SQL aracının tanımına `donem` örneği eklendi, sonuç kötüleşti (derslik 1/5, sınav sayısı 0/5). Eski tanıma dönüldü. Kayıt: `data/runs/agentic-prob-sema-karsilastirma-q4.jsonl`.
- **Kurulum:** llama.cpp b13712 (Vulkan), RTX 5070 Laptop 8 GB, `Qwen/Qwen2.5-7B-Instruct-GGUF` q4_k_m, e5 CPU'da. Sunucu: `llama-server -m <gguf> --alias qwen2.5-7b-instruct-q4_k_m --device Vulkan0 -ngl 99 -c 16384 -np 1 --jinja --port 8012 --no-cache-prompt`

### 25 Aralık 2026: Agentic RAG'in ilk sürümü

- **Duman testi:** Qwen2.5-1.5B-Instruct (transformers, fp16) ve e5 yerine BM25 ile 5 soru. Ölçüm değildir. Araç çağrısı, araç sonucu ve cevap zinciri çalıştı.
- **Görülen:** 1.5B, 5 sorunun 3'ünde hiç araç çağırmadan cevap verdi. Sınav tarihi sorusunda `sql_query` yerine `search_docs` çağırdı ve yanlış cevapladı. `sql_query` gerçek modelle hiç çalışmadı, yalnızca birim testlerinde denendi. Talimat bu küçük modele göre değiştirilmedi, 7B ve dev sorularıyla bakılmalı.
- **Araç tanımları:** YTÜ'de yaklaşık 800 token, her adımda yeniden gönderilir. Agentic'in maliyetine dahildir.
- Kod ve testler Claude ile yazıldı, AI kullanım kaydına eklenmeli.

## AI kullanım kaydı (teslim için)

| Tarih | Araç | Amaç | İstek (özet) | Çıktı nasıl kontrol edildi |
|---|---|---|---|---|
| 25 Aralık 2026 | Claude Code (Opus 5.6) | Durum incelemesi | "Branch'leri ve dosyaları incele, bana kalan işler ne" | Veri paketinin SHA256 kontrolü, var olan 22 testin çalıştırılması |
| 25 Aralık 2026 | Claude Code (Opus 5.6) | Agentic RAG, araçlar ve testler | "Agentic RAG'i yaz" | 51 birim testi, 1.5B ile duman testi |
| 25 Aralık 2026 | Claude Code (Opus 5.6) | 7B denemesi | "7B ile dene" | Kayıtlardan sayım, 5 seed ile karşılaştırma |
| 25-26 Aralık 2026 | Claude Code (Opus 5.6) | Talimat ve zorunlu araç karşılaştırması | "İkisini karşılaştır" | 52 birim testi, 3 seed, beklenmeyen sonucun kayıtlardan incelenmesi (geçersiz ilk deneme böyle bulundu) |
| 26 Aralık 2026 | Claude Code (Opus 5.6) | `ismail` ile birleştirme, `--split` | "İsmail'in işini al" | 74 birim testi |
| 26 Aralık 2026 | Claude Code (Opus 5.6) | Verimlilik tablosu, GPU ölçümü | "Verimlilik tablosu" | 81 birim testi, önceki sayımla karşılaştırma, gerçek sunucuda ölçüm |
| 26 Aralık 2026 | Claude Code (Opus 5.6) | 30 dev sorusunda ölçüm ve geçici puanlama | "ytu_rag_qa.jsonl bunu ekledim" | Soru dosyasının SHA256 kontrolü, sistem adı gizli puanlama. İnsan kontrolü yapılmadı |
| 26 Aralık 2026 | Claude Code (Opus 5.6) | SQL hatalarının düzeltilmesi | "SQL'i düzelt" | 87 birim testi, 8 varyant ve 3 seed, eski sorguların yeniden çalıştırılması |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | WP2 rapor taslağı, SQL hata analizi | "WP2 bölümünü yaz" | Etiketler kayıtlarla otomatik karşılaştırıldı, verimlilik tablosu yeniden üretildi, 99 birim testi. İnsan kontrolü yapılmadı |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | SQL etiketleri için kontrol dosyası | "Kontrol listesi hazırla" | Karşılaştırma örnek bir doldurmayla denendi. Mert'in kontrolü bekleniyor |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | Judge sayılarının WP2 taslağına girilmesi | "WP2'yi tamamla" | Etiketler İsmail'in betiğiyle otomatik karşılaştırıldı, 99 birim testi. İnsan kontrolü yapılmadı |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | Ortak rapor ve sunum notları | "Önce konuşma metnin ve soru-cevapların, ardından tek rapor" | Sayılar taslaklarla otomatik karşılaştırıldı, kaynaklar arXiv ve doi.org'dan doğrulandı. İnsan kontrolü yapılmadı |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | 45 sorunun kontrol listeleri | "Neleri kontrol etmem gerekli söyle ben yapacağım" | Kontrolü Mert yaptı: 44 doğru, 1 kararsız |
| 27 Aralık 2026 | Claude Code (Opus 5.6) | Teslim zip'i ve ortak AI kullanım kaydı | "Zip'i hazırla" | Zip boş klasörde açıldı, testler ve değerlendirme komutları orada çalıştırıldı |
| 28 Aralık 2026 | Claude Code (Opus 5.6) | Sunuma hazırlık dosyası (Türkçe anlatım, kolay İngilizce metin) | "Sunuma hazırlık dosyası hazırla" | Sayılar raporla karşılaştırıldı. Dosya git'e girmez |
| 28 Aralık 2026 | Claude Code (Opus 5.6) | Akran değerlendirme formu (katkı cümleleri), sunumun ve formun teslim paketine eklenmesi | "Üçümüz için de oluştur", "Sunum dosyasını da koy zip'e" | Puanları ekip verdi. Zip'in içeriği kontrol edildi |

Mert'in kendi kontrolü (kodu okuma, cevapları okuma) yapıldıkça bu tabloya eklenmeli.
