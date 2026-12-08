#!/usr/bin/env bash
# Teslim paketini hazırlar: BMU1301_<ÖğrenciNo>.zip
#   1-Kod/    depodaki commit'li dosyalar (kod, betikler, ölçüm verileri, README = BENIOKU)
#   2-Rapor/  BMU1301_<ÖğrenciNo>_<ProjeAdı>.pdf
#   3-Sunum/  sunum dosyası (.pptx ya da .pdf)
#
# Kullanım (depo kökünden, root gerekmez):
#   bash tools/paketle.sh 24080410XXX ~/BMU1301_24080410XXX_installscope.pdf ~/sunum.pptx
#
# Neden git archive: yalnızca commit'li dosyalar pakete girer. Böylece VM'de denerken
# oluşan geçici kayıtlar (demo.jsonl, *_agac.json) ya da yanlışlıkla duran büyük
# dosyalar zip'e karışmaz; hoca, GitHub'daki depo ile aynı içeriği görür.
# Öğrenci numarası komut satırından alınır, depoya yazılmaz.
set -euo pipefail

if [ $# -ne 3 ]; then
    echo "kullanım: bash $0 <ÖğrenciNo> <rapor.pdf> <sunum.pptx|sunum.pdf>"; exit 1
fi
NO="$1"; RAPOR="$2"; SUNUM="$3"
DEPO="$(cd "$(dirname "$0")/.." && pwd)"
SINIR_MB=240

hata() { echo "HATA: $1"; exit 1; }

# 1) Girdileri denetle: kuraldaki dosya adı ve biçimler
[[ "$NO" =~ ^[0-9]+$ ]] || hata "öğrenci numarası yalnızca rakam olmalı: $NO"
[ -f "$RAPOR" ] || hata "rapor bulunamadı: $RAPOR"
[ -f "$SUNUM" ] || hata "sunum bulunamadı: $SUNUM"
[[ "$(basename "$RAPOR")" == BMU1301_"$NO"_*.pdf ]] \
    || hata "rapor adı BMU1301_${NO}_<ProjeAdı>.pdf olmalı (şu an: $(basename "$RAPOR"))"
case "$SUNUM" in *.pptx|*.pdf) ;; *) hata "sunum .pptx ya da .pdf olmalı" ;; esac

cd "$DEPO"
if [ -n "$(git status --porcelain)" ]; then
    echo "UYARI: commit'lenmemiş değişiklikler var; pakete yalnızca son commit girer:"
    git status --short | head -10
fi

# 2) Klasörleri geçici bir dizinde kur
IS=$(mktemp -d); trap 'rm -rf "$IS"' EXIT
mkdir -p "$IS/1-Kod" "$IS/2-Rapor" "$IS/3-Sunum"
git archive --format=tar HEAD | tar -x -C "$IS/1-Kod"
cp "$RAPOR" "$IS/2-Rapor/"
cp "$SUNUM" "$IS/3-Sunum/"

# 3) Yasak dosyalar: sanal makine diski ve kalıpları (kural: "Koyma")
YASAK=$(find "$IS" -type f \( -iname '*.vdi' -o -iname '*.vmdk' -o -iname '*.qcow2' \
        -o -iname '*.ova' -o -iname '*.iso' \) | sed "s|$IS/||")
[ -z "$YASAK" ] || hata "pakette sanal makine diski/kalıbı var: $YASAK"

# 4) Zip'le (Python'un zipfile modülü: ek paket gerekmez), sonra aç-kontrol et
ZIP="$PWD/../BMU1301_${NO}.zip"
rm -f "$ZIP"
(cd "$IS" && python3 -m zipfile -c "$ZIP" 1-Kod 2-Rapor 3-Sunum)
python3 -m zipfile -t "$ZIP" >/dev/null || hata "zip bozuk çıktı"
BOYUT=$(( $(stat -c %s "$ZIP") / 1024 / 1024 ))
[ "$BOYUT" -lt "$SINIR_MB" ] || hata "zip ${BOYUT} MB; sınır ${SINIR_MB} MB"

# 5) Özet: yüklemeden önceki kontrol listesi için
ZIP="$(cd "$(dirname "$ZIP")" && pwd)/$(basename "$ZIP")"
echo "hazır: $ZIP (${BOYUT} MB)"
python3 - "$ZIP" <<'EOF'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
adlar = z.namelist()
for ust in ("1-Kod", "2-Rapor", "3-Sunum"):
    icinde = [a for a in adlar if a.startswith(ust + "/") and not a.endswith("/")]
    print(f"  {ust}/  {len(icinde)} dosya" + ("" if ust == "1-Kod" else "  → " + ", ".join(a.split('/', 1)[1] for a in icinde)))
print("  README (BENIOKU):", "var" if "1-Kod/README.md" in adlar else "YOK")
EOF
echo "Tek yükleme hakkı var: zip'i açıp rapor ve sunumun doğru sürüm olduğunu kontrol edin."
