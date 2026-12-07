#!/usr/bin/env bash
# KG3 · belleği kısar (systemd-run -p MemoryMax=...): collector'ın davranışı ölçülür.
# Önce sınırsız çalıştırıp en yüksek bellek kullanımını (max RSS) ölçüyoruz, sonra
# 64M, 128M, 256M sınırlarıyla deniyoruz. Sınır cgroup v2'nin memory.max ayarıdır;
# aşılırsa çekirdeğin OOM killer'ı cgroup içindeki process'i öldürür.
source "$(dirname "$0")/ortak.sh"
sonuc_kaydet KG3
command -v /usr/bin/time >/dev/null || { echo "önce: sudo apt install -y time"; exit 1; }

# HIZLI=1 (savunma.sh): sınırsız ölçümü ve 256M'yi atla; sonuç zaten bilinen 64M/128M sınırında.
SINIRLAR="64M 128M 256M"
if [ -n "${HIZLI:-}" ]; then
    SINIRLAR="64M 128M"
    echo "(hızlı mod: sınırsız ölçüm atlandı; tam sürümde max RSS 175 MB ölçülmüştü)"
else
    baslik "1) Sınırsız: collector'ın en yüksek bellek kullanımı"
    /usr/bin/time -f "max RSS: %M KB · süre: %e s · çıkış: %x" \
        $COLLECTOR -o "$DIZIN/kg3_sinirsiz.jsonl" -- $YUK 20000 2>&1 | grep -E "max RSS|bitti"
fi

for SINIR in $SINIRLAR; do
    baslik "2) MemoryMax=$SINIR"
    KAYIT="$DIZIN/kg3_$SINIR.jsonl"; rm -f "$KAYIT"
    systemd-run --scope --quiet -p MemoryMax=$SINIR -p MemorySwapMax=0 \
        $COLLECTOR -o "$KAYIT" -- $YUK 20000 >/dev/null 2>"$DIZIN/kg3_$SINIR.err"
    KOD=$?
    echo "çıkış kodu: $KOD $( [ $KOD -eq 137 ] && echo '(SIGKILL: OOM killer)')"
    tail -2 "$DIZIN/kg3_$SINIR.err"
    [ -s "$KAYIT" ] && $OZET "$KAYIT" || echo "kayıt boş (collector eBPF'i derleyemeden öldü)"
done

baslik "3) Çekirdek günlüğündeki OOM kayıtları (son 10 dk)"
journalctl -k --since "-10 min" --no-pager | grep -iE "oom|killed process" | tail -6 || echo "(yok)"
bitir
