#!/usr/bin/env bash
# AĞ · ağ kesintisi (Seviye 3): pip internete bağlanamadığında collector düzgün bitmeli
# ve izlenen komutun çıkış kodunu 'end' satırına yazmalı.
#
# 1) Ağ hiç yok: collector ve pip, yalnızca geri döngü (lo) arayüzü olan boş bir ağ ad
#    alanında (network namespace, unshare --net) çalışır. VM'in kendi ağına dokunulmaz.
#    eBPF ad alanından etkilenmez: tracepoint'ler bütün çekirdekte geçerlidir.
# 2) Kurulum sırasında kesinti: pip bağlandıktan 1 s sonra nftables ile bu kullanıcının
#    443 portuna giden TCP trafiği reddedilir (TCP RST). Kural testin sonunda silinir.
#
# Çalıştırma (depo kökünden):  sudo bash bench/kirilma/kg_ag.sh
# Daha büyük paket denemek için:  sudo PAKET="torch" bash bench/kirilma/kg_ag.sh
source "$(dirname "$0")/ortak.sh"
sonuc_kaydet AG
PAKET="${PAKET:-numpy pandas scipy}"
TABLO=installscope_ag
# Test nasıl biterse bitsin (Ctrl+C dahil) nftables tablosunu sil: ağ açık kalsın.
trap 'nft delete table inet $TABLO 2>/dev/null' EXIT

baslik "0) Temiz venv (pip, sudo'yu çağıran kullanıcı olarak çalışır)"
VENV="$DIZIN/ag_venv"
rm -rf "$VENV"
# ortak.sh klasörü root olarak açar; venv'i kullanıcı kuracağı için klasör onun olmalı.
# (İlk VM denemesinde bu satır yoktu: "Permission denied", pip yok, komut çıkışı 127.)
chown "$KULLANICI": "$DIZIN"
sudo -u "$KULLANICI" python3 -m venv "$VENV"
if [ ! -x "$VENV/bin/pip" ]; then
    echo "HATA: venv kurulamadı ($VENV). python3-venv kurulu mu? sudo apt install -y python3-venv"
    exit 1
fi
# --timeout 5 --retries 1: pip'in kendi bekleme süresini kısaltır, test dakikalarca sürmesin.
PIP="$VENV/bin/pip install --no-cache-dir --disable-pip-version-check --timeout 5 --retries 1"

baslik "1) Ağ yok: boş ağ ad alanında 'pip install requests'"
KAYIT="$DIZIN/ag_yok.jsonl"; rm -f "$KAYIT"
unshare --net -- $COLLECTOR -o "$KAYIT" -- $PIP requests >"$DIZIN/ag_yok.log" 2>&1
echo "collector çıkış kodu: $? (0 = collector düzgün bitti)"
grep -E "ERROR|bitti" "$DIZIN/ag_yok.log" | tail -3
$OZET "$KAYIT"
echo "denenen bağlantılar: $(grep '"type": "connect"' "$KAYIT" | grep -o '"detail": "[^"]*"' | sort -u | tr '\n' ' ')"

if [ -n "${HIZLI:-}" ]; then   # savunma.sh: yalnızca "ağ yok" durumu
    python3 tree/agac.py "$KAYIT" | tail -1
    bitir; exit 0
fi

baslik "2) Kurulum sırasında kesinti: '$PAKET' indirilirken 443 portu kapatılır"
KAYIT="$DIZIN/ag_kesinti.jsonl"; rm -f "$KAYIT"
nft add table inet $TABLO
nft add chain inet $TABLO cikis '{ type filter hook output priority 0 ; }'
$COLLECTOR -o "$KAYIT" -- $PIP $PAKET >"$DIZIN/ag_kesinti.log" 2>&1 &
CPID=$!
# İlk connect olayını bekle: pip sunucuya bağlandı, indirme başlıyor.
for _ in $(seq 1 300); do
    grep -q '"type": "connect"' "$KAYIT" 2>/dev/null && break
    sleep 0.1
done
sleep 1
if ! kill -0 "$CPID" 2>/dev/null; then   # pip hiç bağlanmadan bittiyse kesintinin anlamı yok
    echo "UYARI: pip, kesinti uygulanmadan bitti; aşağıdaki sonuç bir ağ kesintisi değildir."
fi
nft add rule inet $TABLO cikis meta skuid "$KULLANICI" tcp dport 443 reject with tcp reset
echo "$(date +%T.%N | cut -c1-12) ağ kesildi (kullanıcı $KULLANICI, tcp/443 → RST)"
wait "$CPID"
echo "collector çıkış kodu: $? (0 = collector düzgün bitti)"
nft delete table inet $TABLO
echo "$(date +%T.%N | cut -c1-12) ağ geri açıldı"
grep -E "ERROR|bitti" "$DIZIN/ag_kesinti.log" | tail -3
$OZET "$KAYIT"
if grep -q '"type": "end".*"detail": 0,' "$KAYIT"; then
    echo "UYARI: pip kesintiden önce bitirdi. Daha büyük bir paketle tekrar deneyin: PAKET=torch"
fi

baslik "3) Ağaç kurucu, çıkış kodunu özetine alıyor mu?"
python3 tree/agac.py "$KAYIT" -o "$DIZIN/ag_agac.json" | tail -1
python3 -c "import json,sys; print('ağaçtaki çıkış kodu:', json.load(open(sys.argv[1]))['cikis_kodu'])" "$DIZIN/ag_agac.json"
bitir
