#!/usr/bin/env bash
# KG6 · process'i en düşük önceliğe iter (renice 19) ve yük ekler: gecikme ve kayıp ölçülür.
# Nice 19, CFS zamanlayıcısında en küçük ağırlık demek: meşgul CPU'larda collector çok az
# çalışma süresi alır, perf buffer'ı geç boşaltır.
source "$(dirname "$0")/ortak.sh"
sonuc_kaydet KG6
bpf_stats_ac
if [ -n "${HIZLI:-}" ]; then N=${N:-20000}; else N=${N:-50000}; fi   # HIZLI=1: savunma.sh
olc() {   # $1 = ad, $2 = renice uygulansın mı (evet/hayır)
    baslik "$1"
    KAYIT="$DIZIN/kg6_$1.jsonl"; rm -f "$KAYIT"
    $COLLECTOR -o "$KAYIT" -- $YUK $N >/dev/null 2>"$DIZIN/kg6_$1.err" &
    CPID=$!
    start_bekle "$KAYIT"
    [ "$2" = evet ] && renice -n 19 -p "$CPID" | sed 's/^/renice: /'
    wait "$CPID"
    grep bitti "$DIZIN/kg6_$1.err"
    $OZET "$KAYIT" $N
}
[ -z "${HIZLI:-}" ] && olc referans hayır   # hızlı modda referans koşusu atlanır
for _ in $(seq 1 $(( $(nproc) * 2 ))); do yes > /dev/null & done
olc nice19_yuk evet
pkill -x yes
bitir
