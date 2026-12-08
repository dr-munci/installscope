# Kırılma testlerinin ortak parçaları (kg*.sh dosyaları bunu "source" eder).
# Tüm testler depo kökünden ve root olarak çalışır:  sudo bash bench/kirilma/kg1.sh

set -u
DEPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$DEPO"
if [ "$(id -u)" -ne 0 ]; then echo "root gerekir: sudo bash $0"; exit 1; fi

KULLANICI="${SUDO_USER:-root}"
DIZIN="$(getent passwd "$KULLANICI" | cut -d: -f6)/.installscope_kirilma"   # geçici kayıtlar
mkdir -p "$DIZIN" bench/sonuclar
YUK="python3 $DEPO/bench/kirilma/yuk_ac.py"
COLLECTOR="python3 $DEPO/collector/collector.py"
OZET="python3 $DEPO/bench/kirilma/kayit_ozet.py"

# Testin çıktısını hem ekrana hem bench/sonuclar/kirilma_<kart>_<tarih>.txt'ye yazar.
sonuc_kaydet() {
    SONUC="bench/sonuclar/kirilma_$1_$(date +%Y%m%d_%H%M).txt"
    exec > >(tee "$SONUC") 2>&1
    echo "== $1 · $(date '+%d.%m.%Y %H:%M') · çekirdek $(uname -r)"
}

# Kayıt dosyasında 'start' satırı görünene kadar bekler (eBPF derlemesi birkaç saniye sürer).
start_bekle() {
    for _ in $(seq 1 150); do
        grep -q '"type": "start"' "$1" 2>/dev/null && return 0
        sleep 0.1
    done
    echo "UYARI: 15 s içinde 'start' satırı gelmedi"
}

# Rakip yük: her CPU için 2 meşgul döngü. Collector'ın 'start' satırından SONRA çağrılır:
# önce çağrılınca eBPF derlemesi (LLVM) bu yükle yarışıp 2 dakikadan uzun sürüyordu (08.12).
# Ölçmek istediğimiz şey derleme değil, izleme sırasındaki kayıp.
rakip_baslat() {
    for _ in $(seq 1 $(( $(nproc) * 2 ))); do yes > /dev/null & done
}

# İzlenen yük (yuk_ac.py) bitince rakip yükü durdurur; arka planda (&) çağrılır.
# Neden: nice 19'daki collector yük bittikten sonra da kapanış işleri (son olayları okuma,
# sayaçlar, programları sökme) için CPU bekler; yes döngüleri sürdükçe bu 2 dakika sürdü (08.12).
# Kayıp yük sırasında oluşur ve çekirdekte (dusen) kesin sayılır; durdurmak sonucu değiştirmez.
# Desen '^python3 …yuk_ac.py': collector'ın kendi komut satırında da 'yuk_ac.py' geçiyor, onu eşlememeli.
rakip_yuk_bitince_durdur() {
    local DESEN='^python3 [^ ]*yuk_ac\.py'
    for _ in $(seq 1 50); do pgrep -f "$DESEN" >/dev/null && break; sleep 0.1; done
    while pgrep -f "$DESEN" >/dev/null; do sleep 0.2; done
    pkill -x yes
}

baslik() { printf '\n\033[1;36m--- %s\033[0m\n' "$1"; }

bitir() {
    chown "$KULLANICI": "$SONUC" 2>/dev/null
    echo; echo "sonuç dosyası: $SONUC"
}

# Çekirdeğin eBPF istatistiklerini (run_cnt) test süresince aç, sonunda eski hâline getir.
# recursion_misses bu ayardan bağımsız sayılır; run_cnt "kaç kez çalıştı" sorusunu da cevaplar.
bpf_stats_ac() {
    BPF_STATS_ESKI=$(sysctl -n kernel.bpf_stats_enabled 2>/dev/null || echo 0)
    sysctl -qw kernel.bpf_stats_enabled=1
    trap 'sysctl -qw kernel.bpf_stats_enabled=$BPF_STATS_ESKI; pkill -x yes 2>/dev/null' EXIT
}
