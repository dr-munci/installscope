#!/usr/bin/env bash
# KG5 · yapılandırma dosyasının iznini kaldırır (chmod 000): anlamlı bir hata verilmeli.
# Collector root çalıştığı için open() bu dosyayı yine de açabilir (CAP_DAC_OVERRIDE);
# collector izin bitlerini os.stat ile kendisi denetleyip dosyayı reddeder.
source "$(dirname "$0")/ortak.sh"
sonuc_kaydet KG5
AYAR="$DEPO/collector/ayar.json"
ESKI=$(stat -c %a "$AYAR")
trap 'chmod "$ESKI" "$AYAR"' EXIT

baslik "1) chmod 000 ayar.json"
chmod 000 "$AYAR"; ls -l "$AYAR"
echo "root olarak cat ile okunabiliyor mu? $(cat "$AYAR" >/dev/null 2>&1 && echo evet || echo hayır)  (CAP_DAC_OVERRIDE)"

baslik "2) collector"
$COLLECTOR -o "$DIZIN/kg5.jsonl" -- true
echo "çıkış kodu: $? (3 bekleniyor)"

baslik "3) İzin geri verildi"
chmod "$ESKI" "$AYAR"; ls -l "$AYAR"
bitir
