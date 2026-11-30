#!/usr/bin/env bash
# K3 demo: bir pip kurulumunu izler, ağacını çizer, panoyu veriyle açar.
# Kayıt (Win + Alt + R) başladıktan sonra depo kökünden çalıştırın:
#     bash tools/demo.sh
# Her adımdan önce ekrana kısa bir açıklama yazar ve birkaç saniye bekler,
# böylece sesli anlatım olmadan da videoda ne olduğu okunur.
set -e
cd "$(dirname "$0")/.."

anlat() {   # kalın, renkli bir açıklama satırı yazar ve okunması için bekler
    printf '\n\033[1;36m▶ %s\033[0m\n' "$1"
    sleep "${2:-3}"
}

sudo -v   # şifreyi baştan sor, ortada beklemesin
rm -rf ~/demo_venv && python3 -m venv ~/demo_venv

clear
anlat "installscope: bir paket kurulumu sisteme ne yapar? (eBPF ile izleme)" 4
anlat "1/4  collector, 'pip install requests' komutunu kendisi başlatıp yalnızca onun process ağacını izliyor" 4
sudo python3 collector/collector.py -o demo.jsonl -- ~/demo_venv/bin/pip install --no-cache-dir -q requests

anlat "2/4  Olaylardan process ağacı: kök kurulum komutu, her olay kendi process'ine bağlı" 4
python3 tree/agac.py demo.jsonl -o demo_agac.json
sleep 6

anlat "3/4  Doğrulama: aynı komutta collector ve strace aynı sayıda openat görmeli" 3
sudo python3 collector/collector.py -o dogrula.jsonl -- python3 -c "import json, email.parser, http.client" 2>/dev/null
strace -f -e trace=openat -o st.txt python3 -c "import json, email.parser, http.client"
echo "collector: $(grep -c '"type": "open"' dogrula.jsonl) openat"
echo "strace:    $(grep -c 'openat(' st.txt) openat"
echo "İzleme maliyeti (M1, 10+10 tekrar):"
tail -2 bench/sonuclar/m1_yerel_20261121_1927_ozet.txt
sleep 6

anlat "4/4  Pano: solda ağaç, sağda zaman çizelgesi. Panoda → tuşuyla adım adım ilerleyin." 3
python3 tools/pano_gom.py --rehber demo_agac.json dashboard/demo.html
firefox dashboard/demo.html >/dev/null 2>&1 &
