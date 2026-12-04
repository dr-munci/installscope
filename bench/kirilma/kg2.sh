#!/usr/bin/env bash
# KG2 · disk dolu: yazma hatası yakalanmalı, anlamlı bir mesaj verilmeli.
# Gerçek diski doldurmak VM'i bozabileceği için küçük (512 KB) bir tmpfs'e yazıyoruz;
# çekirdeğin döndürdüğü hata aynıdır: ENOSPC (No space left on device).
# Ders kartındaki hâli (fallocate -l 10G /var/tmp/dolu) collector'ın yazdığı dosya
# sistemini doldurur ve aynı ENOSPC yolunu tetikler.
source "$(dirname "$0")/ortak.sh"
sonuc_kaydet KG2
MNT=/mnt/installscope_kg2
mkdir -p "$MNT"
mount -t tmpfs -o size=512k tmpfs "$MNT"
trap 'umount "$MNT" 2>/dev/null; rmdir "$MNT" 2>/dev/null' EXIT

baslik "1) 512 KB'lık tmpfs'e kayıt yaz, yük büyük (100000 açma ≈ 15 MB kayıt)"
df -h "$MNT" | tail -1
$COLLECTOR -o "$MNT/kayit.jsonl" -- $YUK 100000
echo "collector çıkış kodu: $? (2 bekleniyor)"

baslik "2) Disk ve kayıt"
df -h "$MNT" | tail -1
$OZET "$MNT/kayit.jsonl"

baslik "3) İzlenen komut durduruldu mu?"
pgrep -f yuk_ac.py >/dev/null && echo "UYARI: yuk_ac.py hâlâ çalışıyor" || echo "yuk_ac.py çalışmıyor ✓"
bitir
