# Veri

Ham veri 22 Aralık 2026'da indirildi ve aynı gün temiz metne çevrildi. Parçalama (chunking) ve indeksleme yapılmadı.

**Veri dosyaları bu depoda yoktur**, çünkü depo herkese açık. Aşağıdaki "Yeniden üretme" adımlarıyla indirilir. Site içeriği değişmişse sayılar burada yazanlardan farklı çıkabilir.

## Kullanılacak dosyalar

| Dosya | İçerik |
|---|---|
| `processed/ytu_corpus.jsonl` | 201 YTÜ belgesi, satır başına bir belge |
| `processed/ytu_corpus_atlananlar.csv` | Dışarıda bırakılan dosyalar ve nedenleri |
| `hotpotqa/questions.jsonl`, `hotpotqa/corpus.jsonl` | 200 soru ve bu soruların 1.993 paragrafı. YTÜ verisinden ayrı tutulur |

`ytu_corpus.jsonl` alanları:

- `id`, `baslik`, `metin`
- `kategori`: yonetmelik, yonerge, esas, takvim, ders, program, ders-programi, sinav-programi, duyuru, haber, bolum-sayfasi, bolum-belgesi
- `donem`: öğretim yılı ve varsa yarıyıl (`2026-2027 Güz`). Mevzuat, ders ve bölüm sayfalarında boştur
- `donem_kaynagi`: `belge` ise dönem belgede yazıyor, `yayin-tarihi` ise yayın tarihinden türetildi
- `tarih`: yayın veya son revizyon tarihi
- `url`, `dosya`: kaynak adresi ve `raw/ytu` altındaki ham dosya

## Bilinmesi gerekenler

- **Ders izlenceleri:** 98 dersin 29'unda Bologna'da amaç ve içerik yazılı. Kalan 69'unda yalnızca kredi, AKTS, dil gibi temel bilgiler var. Dolu olanlar `metin` içinde `Dersin İçeriği:` geçen kayıtlardır.
- **Çift ders kodları:** YZM2041, YZM3012, YZM4012 ve YZM4240 Bologna'da ikişer kez, farklı kayıtlar olarak yer alıyor.
- **Eski dönemler:** 2024-2025 ve 2025-2026 programları da duruyor. Güncel programlar için `donem` alanı `2026-2027` ile başlayanları alın.
- **Yayın tarihinden türetilen dönem:** Belgenin artık geçersiz olduğu anlamına gelmez. Örneğin Ekim 2025'te duyurulan sınav barajı kararı hâlâ geçerli olabilir.
- **Ders ve sınav programları:** Tablolar "gün saat, sınıf: ders / öğretim üyesi / derslik" satırlarına çevrildi.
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
python scripts/build_corpus.py

curl -L -o data/hotpot_validation.parquet https://huggingface.co/datasets/hotpotqa/hotpot_qa/resolve/main/distractor/validation-00000-of-00001.parquet
python scripts/prepare_hotpotqa.py data/hotpot_validation.parquet data/hotpotqa
```

- `download_ytu.sh` için Türkiye'den bir bağlantı gerekebilir.
- Lisans yönetmeliği betikle inmezse [bu bağlantıyı](https://www.mevzuat.gov.tr/MevzuatMetin/yonetmelik/8.5.15812.doc) tarayıcıda açıp dosyayı `data/raw/ytu/mevzuat/yonetmelik-lisans.doc` adıyla kaydedin, sonra `build_corpus.py` betiğini yeniden çalıştırın.
