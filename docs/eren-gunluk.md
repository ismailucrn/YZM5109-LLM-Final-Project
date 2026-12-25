# Eren'in çalışma günlüğü

WP3: Advanced RAG, HotpotQA, güvenlik ölçümü ve çok adımlı soruların hata analizi.

## Kayıtlar

### 25 Aralık 2026: Advanced RAG'in ilk sürümü

**Yapılan**
- `rag/advanced.py`: sorguyu yeniden yazma, BM25 + dense arama (RRF), cross-encoder ile 20 parçadan 3'e indirme, kaynaklı cevap. Soru başına iki model çağrısı.
- `rag/hybrid.py`: BM25, RRF ve cross-encoder. Ortak modüllere ve Naive RAG'e dokunulmadı.
- `tests/test_advanced.py`: model indirmeden çalışan 7 test.

**Kararlar** (dev sorularıyla yeniden bakılmalı)
- Arama yeniden yazılmış sorguyla, cross-encoder sıralaması asıl soruyla yapılır.
- Ortak cevap talimatı aynen kullanılır, sonuna yalnızca kaynak numarası isteyen bir cümle eklenir. Numaralar cevaptan ayrılıp `citations` alanına yazılır, `answer` temiz kalır. Kaynaklı cevap proje önerisinde var, cümlenin kendisini ekip onaylamalı, çünkü cevap talimatı "Sabitler" arasında.
- Cross-encoder: `BAAI/bge-reranker-v2-m3`, sabit sürüm. Çok dilli olduğu için iki veride de aynı.
- Türkçe BM25'te kelimelerin ilk 5 harfi kullanılır, rakam içeren kelimeler kesilmez.

**Ölçüm** (yalnızca BM25, asıl soruyla. Doğru parçanın ilk k'da bulunma oranı, %)

| Veri | @1 | @3 | @5 | @10 | @20 |
|---|---|---|---|---|---|
| YTÜ, 42 deneme sorusu | 40,5 | 64,3 | 71,4 | 81,0 | 88,1 |
| YTÜ, bağlamlı | 38,1 | 66,7 | 76,2 | 83,3 | 90,5 |
| HotpotQA, iki dayanağın ikisi de | 0 | 37,5 | 51,0 | 78,5 | 90,0 |

Kök uzunluğu 5, 6, 7 ve kapalı denendi: ilk 5'te %71,4, 76,2, 78,6 ve 73,8. 42 soruda bu farklar birkaç sorudur, seçim için yeterli değil.

**Denenmedi:** hibrit arama, cross-encoder ve model çağrıları gerçek modellerle henüz çalıştırılmadı.
