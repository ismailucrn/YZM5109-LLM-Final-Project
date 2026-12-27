"""SQL test sorularinin hata etiketleri. Claude, cevaplari ve sorgulari okuyarak verdi."""
CAUSES = {
    "C": "dogru",
    "W": "yanlis arac: SQL hic cagrilmadi",
    "V": "suzgec degeri veritabanindaki yazimla ayni degil",
    "K": "deger yanlis sutunda arandi",
    "E": "hata mesajindan sonra calisan sorguya ulasamadi",
    "L": "sorgu calisti ama baska bir sey sordu",
    "A": "dogru satirlar geldi, cevap yanlis veya eksik",
}
LABELS = {  # soru numarasi: seed 0, 1, 2
    "002": "WWC", "003": "CLL", "004": "ACC", "005": "CCV", "006": "VCC", "008": "LKL", "009": "CKV", "010": "VVV", "011": "VVV",
    "012": "KKK", "013": "CCC", "014": "CVC", "016": "CCC", "017": "WWC", "018": "WWW", "019": "ECE", "020": "KKK", "022": "VVV",
    "023": "CKC", "024": "CAV", "026": "VEC", "027": "CCC", "028": "VVV", "029": "ECC", "030": "WWW", "031": "CCW", "033": "AWC",
    "034": "VVV", "035": "CCC", "036": "WWV", "037": "EVE", "038": "KKK", "039": "CCV", "040": "WWW", "041": "VVV", "042": "ACA",
    "044": "WWW", "045": "WWW", "046": "VVV", "047": "EEE", "048": "LLL", "049": "VVV", "050": "EEV",
}
# Raporda kullanilan etiketler: dogru/yanlis karari judge'indir (Gemma 4 12B). Yukaridaki okumadan 8 cevapta ayrilir,
# bu cevaplarin nedenleri scripts/analiz_hata.py ile aynidir.
FINAL = {**LABELS, "002": "WWL", "009": "LKV", "014": "AVC", "017": "WWL", "029": "ELL", "033": "CWC", "042": "AAA"}
