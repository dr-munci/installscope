# installscope

**eBPF Gözlem Panosu: Bir Kurulum Sisteme Ne Yapar?**
BMU1301 İşletim Sistemleri dersinin bireysel dönem projesi (konu 010).

`npm install`, `pip install` ya da `apt install` çalışırken sistemde olanları eBPF ile yakalar:

| Olay | Sistem çağrısı | Ne gösterir |
|---|---|---|
| process doğumu | `execve` | kurulum hangi programları çalıştırdı |
| dosya erişimi | `openat` | hangi dosyalar okundu ya da yazıldı |
| ağ bağlantısı | `connect` | hangi adreslere (ip:port) bağlanıldı |

**Büküm:** Olaylar düz bir liste olarak kalmaz. Kökü kurulum komutu olan bir **process ağacına** bağlanır, böylece her olayın hangi process'ten geldiği görülür.

Esin kaynağı: bcc araçları `execsnoop`, `opensnoop`, `tcpconnect`.

## Mimari

```
kurulum komutu ──► collector/ (bcc, eBPF) ──► olaylar.jsonl ──► tree/ ──► ağaç.json ──► dashboard/index.html
```

| Klasör | Görev |
|---|---|
| `collector/` | eBPF ile 3 olay tipini yakalar, JSONL yazar. Hedef komutu kendisi başlatır. |
| `tree/` | pid/ppid ile ağacı kurar, olayları düğümlere bağlar, yetim (orphan) process'leri işaretler. |
| `dashboard/` | Solda ağaç, sağda zaman çizelgesi; filtre ve özet sayılar. |
| `bench/` | Ölçüm betikleri (5 tekrar) ve CSV sonuçları. |
| `docs/` | Öneri (K1), ara rapor (K3), final rapor, [ilerleme takibi](docs/ilerleme.md). |
| `tools/` | `takip.py` (commit takibi), `demo.sh` (K3 demosu, tek komut), `pano_gom.py` (veriyi panoya gömer). |
| `.claude/agents/` | Geliştirmede kullanılan YZ alt ajanlarının tanımları (bkz. YZ beyanı). |

## Ortam

Proje, kendi **Ubuntu 26.04.1 LTS** sanal makinemde (VirtualBox, 4 CPU, çekirdek 7.0.0-43; ayrıntı: [docs/ortam.md](docs/ortam.md)) çalıştırılır ve ölçülür. eBPF programı yüklemek root yetkisi istediği için collector `sudo` ile çalıştırılır; izlenen komut ise sudo'yu çağıran kullanıcıya geri dönülerek çalıştırılır. Yalnızca kendi VM'imi izlerim.

| Gereken | Sürüm (ölçümlerde) |
|---|---|
| Linux, x86_64 | çekirdek 7.0.0-43-generic (`openat` çağrı numarası 257, x86_64'e özgü) |
| bcc (`bpfcc-tools`, `python3-bpfcc`) | 0.35.0 |
| Python | 3.14.4 (yalnızca standart kütüphane ve bcc) |
| Tarayıcı | Firefox (pano için; sunucu gerekmez) |

## Adım adım çalıştırma (BENIOKU)

Temiz bir Ubuntu 26.04 VM'inde, depo kökünden:

**1. Kurulum (bir kez)**
```bash
sudo apt update
sudo apt install -y git bpfcc-tools python3-bpfcc python3-venv linux-headers-$(uname -r)
sudo apt install -y strace time nodejs npm     # İS kanıtı (strace), KG3 (/usr/bin/time), M2 (npm)
git clone https://github.com/dr-munci/installscope.git && cd installscope
```

**2. eBPF'in çalıştığını denetle (5 s)**
```bash
sudo timeout -s INT 5 python3 collector/deneme_exec.py   # başka terminalde 'ls' yazınca exec satırı görünmeli
```

**3. Bir kurulumu izle → ağaç → pano**
```bash
python3 -m venv ~/deneme_venv
sudo python3 collector/collector.py -o pip.jsonl -- ~/deneme_venv/bin/pip install requests
python3 tree/agac.py pip.jsonl -o pip_agac.json          # ağacı ekrana çizer, JSON yazar
firefox dashboard/index.html                              # açılan sayfada pip_agac.json'u seç
```
Tek komutla aynı akış (K3 videosundaki demo): `bash tools/demo.sh`

**4. eBPF gerektirmeyen denetimler**
```bash
python3 -m unittest tree/test_agac.py -v                 # ağaç kurucunun 9 testi
python3 tree/agac.py bench/sonuclar/m2_ornek_apt.jsonl   # depodaki gerçek apt kaydından ağaç
```

**5. Ölçümleri yeniden üretmek** (sonuçlar `bench/sonuclar/` altına CSV ve ortam bilgisiyle yazılır)

| Ölçüm | Komut | Süre |
|---|---|---|
| M1 izleme maliyeti (1 ısınma + 10 + 10) | `sudo python3 bench/m1_maliyet.py --kaynak yerel` | ~3 dk |
| M2 pip / npm / apt (5'er tekrar) | `sudo python3 bench/m2_karsilastir.py` | ~5 dk |
| İS kanıtı: strace ile karşılaştırma | `sudo python3 bench/is_strace.py apt` | ~30 s |
| İS kanıtı: /proc PPid ile ağaç | `sudo python3 bench/is_proc.py apt` | ~30 s |
| Kırılma testleri KG1–KG6, ağ kesintisi | `sudo bash bench/kirilma/kg1.sh` … `kg6.sh`, `kg_ag.sh` | kart başına 10 s – 4 dk |
| Kırılma testi, savunmadaki kısa sürüm | `sudo bash bench/kirilma/savunma.sh KG4` | < 1 dk |

Her betiğin ne yaptığı ve sonuçların yorumu: [bench/README.md](bench/README.md), [bench/kirilma/README.md](bench/kirilma/README.md), [docs/final-rapor.md](docs/final-rapor.md).

**Sık karşılaşılan hatalar**
- `static assertion failed … sizeof(struct filename) % 64 == 0`: çekirdek 7.0 başlıkları; bizim kodumuz `-fms-extensions` ile derler, hazır `execsnoop-bpfcc` derlenmez ([docs/ortam.md](docs/ortam.md)).
- `Ayar dosyası okunamıyor`: `collector/ayar.json` izinleri (`chmod 644`), çıkış kodu 3.
- `linux-headers-…` bulunamadı: çekirdek güncellendiyse VM'i yeniden başlatıp başlık paketini tekrar kurun.

## Kullanılan hazır kodlar ve kaynaklar

Projede başkasına ait kod kopyalanmadı; aşağıdakiler yöntem ve örnek olarak kullanıldı.

| Kaynak | Ne için |
|---|---|
| bcc araçları `execsnoop`, `opensnoop`, `tcpconnect` (iovisor/bcc, Apache 2.0) | olay seçimi ve tracepoint kullanımı için esin; kod kopyalanmadı |
| bcc Reference Guide ve Python API belgeleri | `BPF_PERF_OUTPUT`, `BPF_HASH`, `BPF_PERCPU_ARRAY`, `perf_buffer_poll` kullanımı |
| Linux çekirdek belgeleri: tracepoint format dosyaları (`/sys/kernel/tracing/events/…/format`), `Documentation/bpf/` | `sched_process_exec/fork`, `raw_syscalls` alanları; doğrulayıcı hataları |
| `man 2 openat`, `man 2 connect`, `man 7 cgroups`, `man 1 strace`, `man 5 proc` | çağrı imzaları, `memory.max`/`cpu.max`, `/proc/<pid>/status` |
| A. Silberschatz, P. B. Galvin, G. Gagne, *Operating System Concepts*, 10. baskı, Wiley, 2018 | process yaşam döngüsü, sistem çağrıları, zamanlama |
| B. Gregg, *BPF Performance Tools*, Addison-Wesley, 2019 | eBPF izleme yöntemi, perf buffer ve olay kaybı |
| Anthropic Claude (Claude Code) | kod ve belge taslakları; aşağıdaki beyan |

## Durum

| Aşama | Tarih | Durum |
|---|---|---|
| K1: Öneri | 12.11 | [docs/K1-oneri.md](docs/K1-oneri.md) |
| K2: Ortam ve ilk ölçüm | 26.11 | [docs/K2-olcum.md](docs/K2-olcum.md) |
| K3: Çalışan çekirdek (v0.5) | 10.12 | [docs/K3-ara-rapor.md](docs/K3-ara-rapor.md), **[demo videosu](https://youtu.be/0Bc8aOPbpl8)**, [video senaryosu](docs/K3-video.md) |
| K4–K5: Final teslim | 20.12 (Pazar 23:59) | kod + rapor (PDF) + sunum tek zip ([tools/paketle.sh](tools/paketle.sh)); [final rapor](docs/final-rapor.md), [savunma notları](docs/savunma-notlari.md), [kırılma testleri](bench/kirilma/README.md) |
| Sunum ve savunma | 24.12 (Perşembe 09:15) | 7 dakika: 4 dk anlatım ve canlı demo, 3 dk kırılma testi ve sorular |

## Üretken yapay zekâ kullanım beyanı

Bu projede üretken yapay zekâ (Anthropic Claude, Claude Code aracılığıyla) kullanılmaktadır. Ders kuralları gereği bu kullanımı açıkça beyan ediyorum.

- **Nerede kullanıldı:** repo iskeleti, belge taslakları ve kod taslakları. Her aşamada hangi dosyalarda kullanıldığı aşağıdaki tabloya eklenecek.
- **Nasıl kullanıldı:** YZ'nin ürettiği her parçayı okuyup anladım, kendi VM'imde çalıştırıp test ettim ve gerektiğinde değiştirdim. Kod, savunmada satır satır anlatılabilecek kadar küçük parçalar hâlinde ve Türkçe yorumlu tutuldu.
- **Git geçmişi:** 03.11–09.11 arasındaki ilk commit'lerin yazarı Claude olarak görünür. 13.11'den itibaren YZ'nin hazırladığı değişiklikleri VM'de okuyup çalıştırdıktan sonra kendi adımla commit'liyorum; bu commit'lerde Claude `Co-Authored-By` satırıyla belirtilir.
- **Neyi YZ yapmadı:** ölçümler, VM üzerindeki çalıştırmalar, video ve sonuçların yorumu bana aittir.

| Hafta | Dosya / iş | YZ'nin katkısı |
|---|---|---|
| H1 | README, klasör iskeleti, `docs/K1-oneri.md` | taslak metin; içerik ve plan tarafımdan gözden geçirildi |
| H1 | `.claude/agents/`, `tools/takip.py`, `docs/ilerleme.md` | alt ajan tanımları ve takip betiği taslağı; plan tarafımdan gözden geçirildi |
| H1 | `collector/deneme_exec.py`, `docs/ortam.md` | derleme hatasının nedenini (`-fms-extensions`) bulma ve deneme programı; VM'de çalıştırma ve doğrulama tarafımdan |
| H2 | `collector/izleyici.c`, `collector/collector.py` | collector v0 kodu ve yorumları; VM'de çalıştırma ve doğrulama tarafımdan |
| H2 | `CLAUDE.md` (ders tablosu kuralları, Git iş akışı), `tools/takip.py` | kuralların eklenmesi ve takip betiğinin yazar sayımı; Git iş akışı kararı tarafımdan |
| W47 | `collector/` v1 (ayar dosyası, durdurma), `bench/m1_maliyet.py` | kod taslağı ve yorumlar; VM'de çalıştırma, ölçüm ve doğrulama tarafımdan |
| W48 | `bench/istatistik.py`, `bench/m1_ozet.py`, M1 ısınma turu | istatistik kodu ve yorumları; p değeri tablo değerleriyle doğrulandı; ölçümler VM'de tarafımdan |
| W48 | `docs/K2-olcum.md` | belge taslağı; ölçümler, sayılar ve son metin tarafımdan kontrol edildi |
| W49 | `tree/agac.py`, `tree/test_agac.py`, örnek JSONL'ler, collector `fork` olayı | ağaç kurucu ve test taslağı; VM'de çalıştırma ve doğrulama tarafımdan |
| W49 | `dashboard/index.html` | pano kodu ve yorumları; gerçek kayıtla tarayıcıda denendi; VM'de kullanım ve video tarafımdan |
| W49 | `docs/K3-ara-rapor.md`, `docs/K3-video.md` | rapor ve video senaryosu taslağı; video kaydı, sayıların kontrolü ve son metin tarafımdan |
| W49 | `tools/demo.sh`, `tools/pano_gom.py` | demo betiği ve gömme aracı taslağı; video kaydı kendi VM'imde tarafımdan |
| W49 | `bench/m2_karsilastir.py`, `bench/is_strace.py`, `bench/is_proc.py`, `bench/yoneticiler.py` | ölçüm ve doğrulama betiklerinin taslağı; ayrıştırıcılar test edildi; VM'de çalıştırma ve sonuçların yorumu tarafımdan |
| W49 | `bench/kirilma/` (KG1–KG6 betikleri), collector KG2 düzeltmesi | betik taslakları ve ctypes geri çağırma hatasının bulunup düzeltilmesi; VM'de çalıştırma ve sonuçların yorumu tarafımdan |
| W49 | `docs/final-rapor.md`, `docs/savunma-notlari.md` | rapor ve savunma notları taslağı; sayıların kontrolü, M1 sonucunun yorumu ve son metin tarafımdan |
| W50 | `bench/kirilma/kg_ag.sh`, `savunma.sh`, kart betiklerinde hızlı mod | ağ kesintisi testi ve kısa savunma sürümleri; VM'de çalıştırma ve sonuçların yorumu tarafımdan |
| W50 | README (adım adım çalıştırma, kaynaklar), `tools/paketle.sh` | belge ve teslim paketi betiği taslağı; adımlar temiz VM'de tarafımdan denendi |
| W50 | final rapor (ders şablonu, PDF), sunum (13 slayt: sade bölüm + teknik bölüm) | rapor ve slayt taslağı; sayıların kontrolü, son metin, prova ve sunum tarafımdan |
| W50 | `docs/savunma-notlari.md` (eBPF, demo, ağ kesintisi, bu haftanın üç hatası) | soru-cevap taslağı; cevaplar kendi deneylerime dayanıyor ve tarafımdan gözden geçirildi |
