#!/bin/bash
# kalite.yildiz.edu.tr, bologna.yildiz.edu.tr ve mevzuat.gov.tr bulut sunucularindan
# gelen baglantilari kesiyor; bu betik kendi bilgisayarinizdan calistirilir.
# Kullanim (depo kokunden): bash scripts/download_ytu.sh
# Var olan dosyalari yeniden indirmez.
set -u
MEV=data/raw/ytu/mevzuat
BOL=data/raw/ytu/bologna-yzvm
BASE="https://bologna.yildiz.edu.tr/index.php"
mkdir -p "$MEV" "$BOL/programs" "$BOL/courses"
fail=0

get() { # url hedef
  [ -s "$2" ] && return 0
  if curl -fsSLg -A "Mozilla/5.0" --retry 2 -m 60 -o "$2.part" "$1"; then mv "$2.part" "$2"
  else rm -f "$2.part"; echo "HATA: $1"; fail=$((fail + 1)); fi
  sleep 0.3
}

while IFS=, read -r id tur baslik url; do
  url="${url%$'\r'}"
  case "$url" in
    *.pdf) ext=pdf ;; *.htm) ext=htm ;; *.xlsx) ext=xlsx ;; *.docx) ext=docx ;; *.doc) ext=doc ;; *) continue ;;
  esac
  get "$url" "$MEV/$id.$ext"
done < <(tail -n +2 scripts/ytu_sources.csv)

get "$BASE?r=academicunit/view&id=181" "$BOL/birim.html"
get "$BASE?r=user/stafflist&aid=181" "$BOL/personel.html"
get "$BASE?r=course/courselist&aid=181" "$BOL/ders-listesi.html"
for pid in 557 562 567; do get "$BASE?r=program/view&id=$pid&aid=181" "$BOL/programs/$pid.html"; done

grep -oE 'course/view&(amp;)?id=[0-9]+&(amp;)?aid=181&(amp;)?pid=[0-9]+' "$BOL/ders-listesi.html" \
  | sed 's/&amp;/\&/g' | sort -u | while read -r q; do
  id=$(echo "$q" | sed -E 's/.*[&]id=([0-9]+).*/\1/')
  get "$BASE?r=$q" "$BOL/courses/$id.html"
done

echo "mevzuat: $(ls "$MEV" | wc -l) dosya, ders: $(ls "$BOL/courses" | wc -l) sayfa, hata: $fail (dersler haric)"
