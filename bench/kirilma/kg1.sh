#!/usr/bin/env bash
# KG1 · collector'a kill -9: veri yarım kalmamalı.
# Beklenen: JSONL'deki satırların hepsi (en kötü ihtimalle son satır hariç) geçerli;
# ağaç kurucu kaydı okuyabiliyor ve 'yarım kayıt' uyarısı veriyor.
source "$(dirname "$0")/ortak.sh"
sonuc_kaydet KG1
KAYIT="$DIZIN/kg1.jsonl"; rm -f "$KAYIT"

baslik "1) Uzun bir yükü izlemeye başla (20 saniyeye yayılmış 20000 dosya açma)"
$COLLECTOR -o "$KAYIT" -- $YUK 20000 20 >/dev/null 2>&1 &
CPID=$!
start_bekle "$KAYIT"
sleep 3
echo "collector PID $CPID, şu ana kadar $(wc -l < "$KAYIT") satır"

baslik "2) kill -9 (SIGKILL: yakalanamaz, temizlik kodu çalışamaz)"
kill -9 "$CPID"; wait "$CPID" 2>/dev/null
echo "collector çıkış durumu: $? (137 = 128 + 9, SIGKILL ile öldü)"
sleep 0.5

baslik "3) Kayıt sağlam mı?"
$OZET "$KAYIT"
echo "son satır: $(tail -c 160 "$KAYIT")"

baslik "4) Ağaç kurucu kaydı okuyabiliyor mu?"
python3 tree/agac.py "$KAYIT" | tail -4

baslik "5) İzlenen komut ne oldu?"
if pgrep -f yuk_ac.py >/dev/null; then
    echo "yuk_ac.py hâlâ çalışıyor: collector öldü ama izlenen komut yetim kalıp devam etti (beklenen)."
    pkill -f yuk_ac.py && echo "temizlendi."
else
    echo "yuk_ac.py çoktan bitmiş."
fi
echo "Not: collector ölünce eBPF programlarına ait dosya tanımlayıcıları kapanır; çekirdek programları"
echo "kendisi söker (pinlenmedikleri için). Bu yüzden kill -9 çekirdekte artık bir şey bırakmaz."
bitir
