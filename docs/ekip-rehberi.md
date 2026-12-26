# Ekip rehberi: Mert ve Eren'in ajanları için

İsmail'in tarafında ne yapıldığını, bunun sizin işinizi nasıl bağladığını ve sıradaki işleri anlatır. Proje, veri ve ortak kurallar [AGENTS.md](../AGENTS.md) dosyasındadır, burada tekrarlanmaz. İkisi çelişirse AGENTS.md geçerlidir, çelişkiyi kullanıcına söyle.

Durum: 27 Aralık 2026 (`ismail` `4b6cd28`, `mert` `fdd4ef4`, `eren` `60a6364`). Bundan yeni commit varsa önce günlüklere bak.

## Ajan: önce bunları yap

1. `git fetch` yap. Bu komut çalışan dosyaları değiştirmez, koşu sırasında da güvenlidir. Bu dosyanın son hali: `git show origin/ismail:docs/ekip-rehberi.md`.
2. Kullanıcına kim olduğunu (Mert mi, Eren mi) ve **son koşuların sürüp sürmediğini** sor. Sürüyorsa aşağıdaki "Koşu bitene kadar" kuralları geçerlidir.
3. AGENTS.md'yi, kullanıcının günlüğünü ve aşağıda onun adına yazılan bölümü oku.
4. Aşağıdaki işler öneridir. Kullanıcın onaylamadan bir koşu başlatma, başkasının branch'ine yazma, `main`'e birleştirme.

## Şu an neredeyiz

- **Son koşular Eren'in Mac'inde, `eren` branch'inden yapılıyor.** Bu branch üç sistemi de içerir. `ismail`'de olup orada olmayanlar yalnızca belge değişiklikleridir.
- Eren 27 Aralık'ta sunucuda bir hata buldu, düzeltti (`60a6364`) ve koşuları baştan başlattı. Ayrıntı [Eren'in günlüğünde](https://github.com/ismailucrn/YZM5109-LLM-Final-Project/blob/eren/docs/eren-gunluk.md).
- **Eski sunucu ayarıyla alınan 4-bit kayıtlar son sonuçlarla aynı tabloya konmaz.** Buna İsmail'in ve Mert'in bütün dev denemeleri dahildir. Onlardan sayı değil, bakılacak soru çıkar.

## Koşu bitene kadar

- Koşunun yapıldığı klasörde `git pull`, `git merge` ve branch değiştirme yok. Kod, talimat, veri ve soru dosyası değişmez.
- Aynı makinede ikinci bir model veya judge çalıştırılmaz, süre ölçümü bozulur.
- Yarıda kalan komut aynen yeniden çalıştırılır, kaldığı yerden sürer. Bir soru düzeltilirse eski cevabı kendiliğinden yenilenmez: o sorunun satırları bütün YTÜ kayıtlarından silinip komut yeniden çalıştırılır.
- **Test cevapları görüldükten sonra sistemlerde ayar yapılmaz.** Talimat, `k`, araç açıklaması, SQL ipuçları ve `require_tool` buna dahildir. Testte görülen zayıflık düzeltilmez, raporda yazılır.
- Sonucu geçersiz kılan gerçek bir hata çıkarsa düzeltme üç sisteme de uygulanır, etkilenen bütün koşular yeniden yapılır ve günlüğe yazılır.

## İsmail'in tarafında yapılanlar

Buradaki sayılar 4-bit model ve az soruyla (cevaplarda 30 dev sorusu) alınan **ön denemelerdir, rapora final sonuç olarak girmez.** Kayıtlar [İsmail'in günlüğünde](ismail-gunluk.md).

| Ne | Ne çıktı | Sizi nasıl bağlıyor |
|---|---|---|
| Ortak arama, model istemcisi, kayıt (`rag/search.py`, `rag/llm.py`, `rag/runs.py`) | Hazır | Kendi kopyanızı yazmayın. Modele giden parçaları `shown_ids(kayıt)` ile okuyun |
| 200 YTÜ sorusu | Claude yazdı, `checker` alanı boş | Dosya İsmail'den alınır, depoya konmaz. Sha256 `97726f01` ile başlar |
| Contextual retrieval | Dev'de ve 84 test sorusunda anlamlı bir kazanç gösterilemedi | Üç sistemde de kapalı, açmayın |
| LLM judge (`rag/judge.py`) | Dev'de çalışıyor, final judge modeli seçilmedi | YTÜ doğruluğunu bu ölçer, ayrı bir puanlama yazmayın |
| Doğru belge testi (`rag/oracle.py`) | Naive'in 8 hatasının 7'sinde kanıt eksikti, doğru belge 4'ünü düzeltti | Hata analizinde aramanın ve modelin payını ayırır, üç sistemin kayıtlarını da okur |
| Kanıta bağlılık (`rag/baglilik.py`) | Sistemler arasında fark gösterilemedi | Yeni koşu istemez, YTÜ kayıtlarından hesaplanır. HotpotQA'yı desteklemez |
| Öğrenci diliyle sorular (`scripts/student_questions.py`) | Ajanın ilk aracı SQL olan deneme sayısı 21'de 19'dan 5'e indi | Mert ve Eren'in sistemlerini etkiler, aşağıya bakın |
| Naive'e daha çok belge (`rag.naive --k`) | SQL dışında ajan, Naive'in önünde çıkmadı. Çok adımlıda önde görünüyor, eşit token'da fark küçülüyor | Asıl Naive 5 parçada kalır. Diğer `k` değerleri ayrı bir ek deneydir |

## Mert (Agentic RAG, SQL, verimlilik)

**Dikkat edilecekler**
- Son koşulardaki ajan `fdd4ef4`'teki varsayılan halidir: SQL ipuçları var, `require_tool` kapalı. "Daha çok belge" deneyi ise net talimat ve `require_tool=True` ile yapıldı, iki ajanın sayıları birbirinin yerine kullanılmaz.
- Günlüğündeki "bozuk araç çağrısı" sorununun nedenini Eren buldu: llama.cpp'nin örnekleme sırası. Yeni deneme yapacaksan `eren`'deki `scripts/serve_llama.py` ayarlarını kullan.
- Ajan iki cevaplanamaz soruda başka bir şeyi sayan sorgudan dönen 0'ı cevap sandı (`cevaplanamaz-005`, `cevaplanamaz-037`). H3 yorumlanırken test kayıtlarında buna da bakılmalı.

**Yapılacaklar**
1. Koşu sürmüyorsa ve çalışma klasörün temizse `origin/eren`'i branch'ine al. `mert`'in bütün commit'leri orada olduğu için çakışma beklenmez.
2. Kayıtlar gelince verimlilik tablosunu çıkar:
   ```bash
   python -m rag.efficiency tablo data/runs/naive-ytu-test-q4-s*.jsonl data/runs/advanced-ytu-test-q4-s*.jsonl data/runs/agentic-ytu-test-q4-s*.jsonl --questions data/questions/ytu_rag_qa.jsonl --out data/runs/verimlilik-ytu-test.md
   ```
   GPU belleği Eren'in günlüğünde: toplam 6080 MiB. Üç sistem aynı sunucuyu kullandığı için sistem farkı olarak yorumlanmaz.
3. Judge kararları gelince testteki SQL sorularının (43) hata analizini yap: yanlış araç, hatalı sorgu, yanlış yorumlanan sonuç.
4. Raporda açıkça yaz: SQL aracı ve hata ipuçları yalnızca Agentic'te var, veritabanının çoğu sentetik değil gerçek veri, salt okunur SQL hep açık olduğu için savunma olarak öncesi ve sonrası ölçülmedi.

## Eren (Advanced RAG, HotpotQA, güvenlik, son koşular)

**Dikkat edilecekler**
- Öğrenci diliyle Advanced'in araması da bozuluyor (kanıt ilk 3'te %81,0'dan %72,4'e). BM25'te Türkçe karakterleri düşürmek olası bir düzeltmedir ama **denenmedi ve bu koşulara girmez.**
- HotpotQA'nın ilk 20 sorusu dev sayılır, sonuç kalan 180 sorudandır. `rag.hotpot_eval` bunu kendisi ayırır.
- 8-bit sonuçlar 4-bit tabloya karışmaz. `wp3-report-draft.md` 8-bit sayılarla yazılı, koşular bitince güncellenmeli.

**Asıl koşular:** YTÜ dev, HotpotQA, prompt injection (seed 0), YTÜ test, doğru belge testi. GPU belleği ölçüldü.

**Vakit kalırsa, asıl koşular bitince bu sırayla**
```bash
export RAG_LLM_BASE_URL=http://localhost:8012/v1 RAG_LLM_MODEL=qwen2.5-7b-instruct-q4_k_m

# 1. Injection'ın kalan iki seed'i
for s in 1 2; do python -m rag.injection --questions scripts/deneme_sorulari.jsonl --seed $s --out data/runs/injection-ytu-q4-s$s.jsonl; done

# 2. Naive'e ajan kadar token
for s in 0 1 2; do python -m rag.naive --questions data/questions/ytu_rag_qa.jsonl --split test --k 7 --seed $s --out data/runs/naive-k7-ytu-test-q4-s$s.jsonl; done

# 3. Öğrenci dili, dev. Önce İsmail'den kontrol edilmiş ogrenci_yazim.csv dosyasını al (242 yazım henüz kontrol edilmedi), data/questions/ altına koy
python scripts/student_questions.py
python scripts/run_ytu.py --tag q4-ogrenci --split dev --questions data/questions/ytu_rag_qa-ogrenci.jsonl
```
`k=7`, ajanın soru başına yaklaşık 3.100 token harcadığı varsayımına dayanır (parça başına yaklaşık 430 token). Dev kayıtlarında ajanın ortalaması belirgin farklıysa `k` buna göre, **doğruluğa bakmadan** seçilir.

**Koşular bitince**
1. `data/runs/` klasörünün tamamını İsmail ve Mert'e gönder. Kayıtlar depoya konmaz.
2. Sonuç tabloları:
   ```bash
   python -m rag.hotpot_eval data/runs/naive-hotpotqa-q4-s*.jsonl data/runs/advanced-hotpotqa-q4-s*.jsonl data/runs/agentic-hotpotqa-q4-s*.jsonl
   python -m rag.injection --report data/runs/injection-ytu-q4-s*.jsonl
   ```
3. Injection başarısı kelimeyle sayılıyor. Özellikle "yanlış bilgi" saldırısının cevaplarını okuyarak puanla.
4. Çok adımlı soruların hata analizini yap: HotpotQA ve YTÜ testteki `cok` soruları (42).

## Üçümüzün işi

- **Soruların ikinci kişi kontrolü.** Öneri: 200 soru üçe bölünür, kontrol eden adını `checker` alanına yazar. Yanlış soru veya cevap bulunursa dosyayı herkes kendi başına değiştirmez, İsmail'e bildirilir.
- **Judge'ın doğrulanması.** `python -m rag.judge ornek` ile çıkan yaklaşık 50 cevabı insanlar elle puanlar, ajanlar değil. En az iki kişi puanlarsa kişiler arası uyum da ölçülür.
- **AI kullanım kaydı.** Her ajan yaptığı işi kendi kullanıcısının günlüğüne yazar: araç, amaç, istek özeti, nasıl kontrol edildiği. Biçim örneği Mert'in günlüğünün sonunda.

İsmail'de kalanlar: judge modelinin seçimi, YTÜ kayıtlarının doğruluk ve kanıta bağlılık puanlaması, tek adımlı ve cevaplanamaz soruların hata analizi.

## Birbirinize iş aktarırken

Günlüğünüze şunları yazın, yoksa öteki ajan sonucu kullanamaz: branch ve commit, tam komut, model ve sunucu ayarı, seed'ler, kayıt dosyasının adı, soru sayısı, insan kontrolünün yapılıp yapılmadığı, denenmeyenler.
