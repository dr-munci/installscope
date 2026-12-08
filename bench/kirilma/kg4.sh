#!/usr/bin/env bash
# KG4 · CPU'yu kısar (CPUQuota=20%) ya da rakip yük: kaybolan olaylar sayılmalı ve panoda görünmeli.
# Perf buffer CPU başına bir halka tampon: collector (okuyucu) yetişemezse çekirdek yeni
# olayları atar ve "lost" sayacını artırır. Kaybı görünür kılmak için bir koşuyu da küçük
# tamponla (8 sayfa) yapıyoruz.
source "$(dirname "$0")/ortak.sh"
sonuc_kaydet KG4
bpf_stats_ac
# HIZLI=1 (savunma.sh): daha küçük yük ve yalnızca kayıp gösteren iki koşu.
if [ -n "${HIZLI:-}" ]; then N=${N:-20000}; else N=${N:-50000}; fi
kos() {   # $1 = ad, $2 = ayar dosyası, geri kalanı = önek komut (systemd-run ...)
    local AD=$1 AYAR=$2; shift 2
    baslik "$AD"
    KAYIT="$DIZIN/kg4_$AD.jsonl"; rm -f "$KAYIT"
    "$@" $COLLECTOR --ayar "$AYAR" -o "$KAYIT" -- $YUK $N 2>&1 | grep bitti
    $OZET "$KAYIT" $N
}
NORMAL="$DEPO/collector/ayar.json"; KUCUK="$DEPO/bench/kirilma/kucuk_tampon.json"
if [ -z "${HIZLI:-}" ]; then   # bu üç koşu yavaş (CPU %20); hızlı modda kaybı rakip yük koşusu gösterir
    kos referans           "$NORMAL"
    kos cpu20              "$NORMAL" systemd-run --scope --quiet -p CPUQuota=20%
    kos cpu20_kucuk_tampon "$KUCUK"  systemd-run --scope --quiet -p CPUQuota=20%
fi

baslik "rakip_kucuk_tampon: her CPU için 2 meşgul döngü + küçük tampon"
KAYIT="$DIZIN/kg4_rakip_kucuk_tampon.jsonl"; rm -f "$KAYIT"
$COLLECTOR --ayar "$KUCUK" -o "$KAYIT" -- $YUK $N >/dev/null 2>"$DIZIN/kg4_rakip.err" &
CPID=$!
start_bekle "$KAYIT"   # eBPF derlemesi bitti, izleme başladı
rakip_baslat           # rakip yük ancak şimdi: derlemeyi değil izlemeyi etkilesin
rakip_yuk_bitince_durdur &
wait "$CPID"
pkill -x yes
grep bitti "$DIZIN/kg4_rakip.err"
$OZET "$KAYIT" $N

baslik "Panoda görmek için"
echo "python3 tree/agac.py $DIZIN/kg4_rakip_kucuk_tampon.jsonl -o $DIZIN/kg4_agac.json"
echo "python3 tools/pano_gom.py $DIZIN/kg4_agac.json dashboard/demo.html && firefox dashboard/demo.html"
bitir
