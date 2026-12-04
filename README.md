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

Proje, kendi **Ubuntu 26.04.1 LTS** sanal makinemde (VirtualBox, çekirdek 7.0; ayrıntı: [docs/ortam.md](docs/ortam.md)) çalıştırılır ve ölçülür.

```bash
sudo apt install bpfcc-tools python3-bpfcc linux-headers-$(uname -r)
```

eBPF programı yüklemek root yetkisi istediği için collector `sudo` ile çalıştırılır. Yalnızca kendi VM'imi izlerim.

## Durum

| Aşama | Tarih | Durum |
|---|---|---|
| K1: Öneri | 12.11 | [docs/K1-oneri.md](docs/K1-oneri.md) |
| K2: Ortam ve ilk ölçüm | 26.11 | [docs/K2-olcum.md](docs/K2-olcum.md) |
| K3: Çalışan çekirdek (v0.5) | 10.12 | [docs/K3-ara-rapor.md](docs/K3-ara-rapor.md), **[demo videosu](https://youtu.be/0Bc8aOPbpl8)**, [video senaryosu](docs/K3-video.md) |
| K4–K5: Final | — | [docs/final-rapor.md](docs/final-rapor.md), [savunma notları](docs/savunma-notlari.md), [kırılma testleri](bench/kirilma/README.md) |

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
