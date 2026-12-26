# Veri

Ham veri 22 Aralık 2026'da indirildi ve aynı gün temizlenip parçalara bölündü ve veritabanına aktarıldı. İndeksleme için: `python scripts/build_index.py`.

**Veri dosyaları bu depoda yoktur**, çünkü depo herkese açık. Ekipte herkes `ytu-veri-paketi-v1.zip` dosyasını İsmail'den alıp depo kökünde açar. Veri aşağıdaki "Yeniden üretme" adımlarıyla baştan da üretilebilir, ama site içeriği değişmişse sayılar burada yazanlardan farklı çıkabilir.

## Kullanılacak dosyalar

| Dosya | İçerik |
|---|---|
| `processed/ytu_chunks.jsonl` | **İndekslenecek dosya.** Güncel belgelerin maddelere ve başlıklara göre bölünmüş parçaları |
| `processed/ytu_chunks_contextual.jsonl` | Aynı parçalar ve ek `baglam` alanı. Yalnızca contextual retrieval açıkken kullanılır |
| `processed/ytu.db` | **SQL aracının veritabanı** (SQLite): dersler, müfredat, ders programı, sınavlar, derslikler, akademik takvim |
| `processed/ytu_clean.jsonl` | Temizlenmiş tam belgeler. Eski dönem belgeleri de burada, `guncel: false` ile |
| `processed/kalite_raporu.md` | Denetim sonuçları, çıkarılan ve arşive alınan belgeler, nedenleri |
| `processed/ytu_kararlar.csv` | Her belge için karar ve neden |
| `processed/ytu_corpus.jsonl` | Temizlik öncesi ara çıktı. İndekslemeyin |
| `hotpotqa/questions.jsonl`, `hotpotqa/corpus.jsonl` | 200 soru ve 1.993 paragraf. YTÜ verisinden ayrı tutulur |

### `ytu_chunks.jsonl`

- `chunk_id`: altın kanıt olarak yazılacak kimlik. `yo-098#m12` 12. madde, `yo-098#m11-2` 11. maddenin ikinci parçası, `#gm1` geçici madde, `#ek` ekler, `ders-yzm5109-13138#hafta` haftalık konular
- `metin`: indekslenecek metin. İlk satırı belge ve bölüm adıdır. `[devam]` ile başlayan satır, bölünmüş bir maddenin tekrarlanan üst cümlesidir
- `belge`, `bolum`, `kategori`, `donem`, `tarih`, `ders_kodu`, `url`: süzme ve kaynak gösterme için
- `degisiklik`: maddenin değişiklik tarihleri ("Değişik: 21.07.2025/07-07 sayılı Senato" gibi). Metinden ayrılmıştır

Kimlikler belge ve madde numarasından türetilir, aynı girdiyle yeniden üretildiğinde değişmez. Soru yazımı başladıktan sonra bölme kuralları değiştirilirse kimlikler de değişebilir.

### `ytu.db`

| Tablo | Bir satır |
|---|---|
| `sinavlar` | Bir sınav: ders, tür, tarih, gün, başlangıç ve bitiş saati, derslik, dönem |
| `ders_programi` | Haftalık programda bir ders: ders, gün, başlangıç ve bitiş saati, derslik, öğretim üyesi, dönem ve derslerin ilk/son günü |
| `akademik_takvim` | Bir takvim olayı: etkinlik, başlangıç ve bitiş tarihi, gün adları, dönem, Lisans/Lisansüstü |
| `dersler` | Bologna'daki bir ders kaydı: kredi, AKTS, saatler, dil, yarıyıl |
| `mufredat` | Bir programın müfredatındaki bir ders |
| `derslikler` | Derslik ve kapasitesi |
| `derslik_kullanimi` | Bir dersliğin bir ders veya sınavdaki kullanımı. Birden çok derslikli sınavlar için |

Tarihler `YYYY-AA-GG`, saatler `SS:DD` biçimindedir. `guncel = 1`, 2026-2027 Güz demektir. Sütun açıklamaları `scripts/build_db.py` içindeki şemada.

```sql
-- YZM5109 finali ne zaman, nerede?
SELECT tarih, gun, baslangic, bitis, derslik FROM sinavlar
WHERE ders_kodu = 'YZM5109' AND sinav_turu = 'Final' AND guncel = 1;

-- Pazartesi A015'te hangi dersler var?
SELECT p.baslangic, p.bitis, p.ders_kodu, p.ders_adi FROM ders_programi p
JOIN derslik_kullanimi k ON k.ders_programi_id = p.id
WHERE k.derslik = 'A015' AND p.gun = 'Pazartesi' AND p.guncel = 1 ORDER BY p.baslangic;
```

## Bilinmesi gerekenler

- **Derslik kapasiteleri gerçek değildir.** Kaynaklarda kapasite yok. Değerler uydurmadır, `kapasite_sentetik = 1` ile işaretlidir ve `scripts/sentetik_derslikler.csv` dosyasından değiştirilir. Veritabanındaki diğer her şey resmî belgelerden gelir.
- **Ders ve sınav saatleri yalnızca veritabanındadır**, metin parçalarında yoktur. İçeriği yazılmamış dersler de öyle. Akademik takvim ikisinde de vardır. Ders kredileri de müfredat metinlerinde geçer.
- **Servis dersleri** (MAT, FIZ, MDB, ATA, TDB): bölümün sınav programında derslik yazmaz. Bu sınavlarda `derslik` boş, `notlar` doludur.
- **Bir kod, iki ders:** YZM2041, YZM3012, YZM4012 ve YZM4240 Bologna'da ikişer farklı derse verilmiş. `dersler.mufredatta = 1` olan güncel müfredattakidir. Birleştirmelerde koda değil `ders_id` alanına bakın.
- **Eski dönemler** metin aramasında yoktur. Veritabanında `guncel = 0` ile durur.
- **Kaynaktaki numara hataları:** YÖ-098'de 14. maddeden sonraki madde de "13" diye numaralanmıştır, kimliği `yo-098#m13b`. YÖ-014'te 14. madde yoktur.
- **Alınmayanlar:** Aday adlarını içeren iki yüksek lisans sınıf listesi (birinde T.C. kimlik no sütunu var), yürürlükten kaldırılmış yönergeler ve öğrenci affı esasları.

## Kaynaklar

| Klasör | Kaynak |
|---|---|
| `raw/ytu/mevzuat/` | `scripts/ytu_sources.csv` (belge başına adres) |
| `raw/ytu/yzvm-web/` | ai.yildiz.edu.tr, Türkçe sayfalar ve ekler (`manifest.csv`) |
| `raw/ytu/bologna-yzvm/` | bologna.yildiz.edu.tr, birim 181 |
| `hotpotqa/` | Hugging Face `hotpotqa/hotpot_qa`, distractor/validation, CC BY-SA 4.0. 7.405 sorudan tohum 0 ile, soru türü oranı korunarak seçildi (160 bridge, 40 comparison) |

## Yeniden üretme

Python paketleri: `pip install -r scripts/requirements.txt`. Ayrıca `pandoc` ve LibreOffice (`soffice`) gerekir. Komutlar depo kökünden çalıştırılır.

```bash
bash scripts/download_ytu.sh
python scripts/crawl_site.py https://ai.yildiz.edu.tr data/raw/ytu/yzvm-web
python scripts/build_corpus.py   # ham dosyalar -> ytu_corpus.jsonl
python scripts/clean_corpus.py   # temizlik ve parçalama
python scripts/build_db.py       # ytu.db

curl -L -o data/hotpot_validation.parquet https://huggingface.co/datasets/hotpotqa/hotpot_qa/resolve/main/distractor/validation-00000-of-00001.parquet
python scripts/prepare_hotpotqa.py data/hotpot_validation.parquet data/hotpotqa

python scripts/check_data.py      # denetimler ve kalite_raporu.md
```

- `download_ytu.sh` için Türkiye'den bir bağlantı gerekebilir.
- Lisans yönetmeliği betikle inmezse [bu bağlantıyı](https://www.mevzuat.gov.tr/MevzuatMetin/yonetmelik/8.5.15812.doc) tarayıcıda açıp dosyayı `data/raw/ytu/mevzuat/yonetmelik-lisans.doc` adıyla kaydedin, sonra `build_corpus.py` ve ardındaki betikleri yeniden çalıştırın.
