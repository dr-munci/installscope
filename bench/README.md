# bench/

Ölçüm betikleri ve sonuçları (CSV). Her ölçüm en az 5 tekrar.

| Betik | Ölçüm |
|---|---|
| `m1_maliyet.py` | **M1** İzleme maliyeti: aynı kurulum, izleme kapalı / açık |
| `m1_ozet.py` | Var olan M1 CSV'lerini yeniden özetler (root gerekmez) |
| `istatistik.py` | Medyan, Welch t-testi, p değeri (yalnızca standart kütüphane) |
| `m2_karsilastir.py` | **M2** npm, pip, apt karşılaştırması: process, dosya, yazılan dosya, bağlantı, ağaç derinliği |
| `is_strace.py` | **İS kanıtı 1:** eBPF ve strace aynı çalıştırmada execve/openat/connect sayar |
| `is_proc.py` | **İS kanıtı 2:** ağaçtaki ebeveynler `/proc/<pid>/status` PPid ile karşılaştırılır |
| `yoneticiler.py` | Üç yönetici için temiz başlangıç ve kurulum komutu (ortak) |
| (H7) | **M3** (opsiyonel) yük altında olay kaybı |

## M1 – İzleme maliyeti

```bash
sudo python3 bench/m1_maliyet.py                 # PyPI'den indirerek, 1 ısınma + 10+10 tekrar
sudo python3 bench/m1_maliyet.py --kaynak yerel  # önceden indirilmiş wheel'lerden
```

**Kontrollü karşılaştırma:** iki mod arasında değişen tek şey izlemenin açık olması.
- Her ölçümden önce **temiz venv** (H2'de `.pyc` önbelleğinin open sayısını 657 → 466 değiştirdiğini gördük).
- Her ölçümden önce **sayfa önbelleği boşaltılır** (`sync; echo 3 > /proc/sys/vm/drop_caches`).
- pip'in önbelleği kapalı (`--no-cache-dir`), sürüm denetimi kapalı (`--disable-pip-version-check`; fazladan ağ isteği).
- Kapalı/açık **sırası her tekrarda yer değiştirir** (K-A, A-K, ...): sıra etkisi ortalamaya karışmasın.
- Ölçümden önce **kaydedilmeyen bir ısınma turu** (bir kapalı + bir açık). 16.11 ölçümlerinde ilk tekrar tutarlı biçimde yavaştı: yerel/kapalı ilk tekrar 4,0 s, sonrakiler ~2,9 s.
- Her iki modda da pip, sudo'yu çağıran kullanıcı olarak çalışır.
- Açık modda süre, collector'ın `end` satırındaki `sure_s` (komutun başla→bitir süresi). eBPF derleme süresi `derleme_s` sütununda ayrıca raporlanır, maliyete katılmaz.

**İki kaynak, iki soru:**
- `ag`: gerçekçi kurulum; süreye ağ gecikmesi de girer, değişkenlik yüksek olabilir.
- `yerel`: paketler önceden `~/.installscope_m1/wheelhouse`'a indirilir; ağ gürültüsü yok, izleme maliyeti daha net görünür (connect olayı olmaz).

**İstatistik (`istatistik.py`):** mod başına ortalama, medyan, std; maliyet hem ortalama hem medyan üzerinden; iki modun farkı için **Welch t-testi** (varyansların eşit olduğunu varsaymaz) ve iki yönlü **p değeri** (t dağılımının yoğunluğu Simpson kuralıyla integre edilir; tablo değerleriyle doğrulandı: t=2,101, df=18 → p=0,050).

**16.11 ölçümlerinin yeniden analizi** (`python3 bench/m1_ozet.py [--ilk-tekrari-at] ...`):

| Ölçüm | Maliyet (ort. / medyan) | p | İlk tekrar hariç: maliyet / p |
|---|---|---|---|
| yerel, 5+5 | %6,6 / %7,3 | 0,473 | %11,6 / 0,119 |
| ağ, 5+5 | %17,6 / %16,1 | 0,073 | %12,0 / 0,043 |

Isınma etkisi gerçek: ilk tekrar çıkarılınca iki kaynakta da maliyet ~%11–12'ye yaklaşıyor. 5 tekrar, farkı gürültüden ayırmaya yetmiyor; bu yüzden tekrar 10'a çıkarıldı ve ısınma turu eklendi.

**Bilinen geçerlilik tehditleri:** açık modda eBPF derlemesi ölçümden hemen önce çalışır ve bazı dosyaları önbelleğe alabilir; ağ modunda PyPI/CDN gecikmesi tekrarlar arasında değişir.

Çıktı: `sonuclar/m1_<kaynak>_<tarih>.csv` (ham), `_ozet.txt` (ortalama, std, maliyet %), `_ortam.txt` (çekirdek, bcc, Python, CPU, ayar).

## M2 – Kurulum karşılaştırması

```bash
sudo apt install -y npm                     # npm yoksa (bir kez)
sudo python3 bench/m2_karsilastir.py        # pip, npm, apt; 5'er tekrar, sırayla karışık
```

| Yönetici | Paket | Temiz başlangıç |
|---|---|---|
| pip | requests | yeni venv, `--no-cache-dir` |
| npm | express | boş proje dizini, `npm cache clean --force` |
| apt | cowsay | `apt-get remove --purge`, `autoremove`, `apt-get clean` (.deb önbelleği silinir) |

Ölçülenler (her kaydın ağacından): process sayısı, ağaç derinliği, farklı dosya, **yazılan** farklı dosya (yazma amaçlı ve başarılı açma), farklı bağlantı, exec/open/connect sayısı, süre, kayıp olay. Çıktı: `sonuclar/m2_<tarih>.csv`, `_ozet.md` (ortalama ± std) ve her yöneticinin bir örnek kaydı (`m2_ornek_<yönetici>.jsonl`, panoda açılabilir).

## İS kanıtı

**1. strace ile aynı çalıştırma** (`sudo python3 bench/is_strace.py pip|npm|apt|python`): komut `strace -f` altında, strace de collector altında çalışır; iki araç aynı process'lerin aynı çağrılarını görür. Karşılaştırma strace'in izlediği alt ağaç üzerinden yapılır: başarılı `execve`, tüm `openat`, AF_INET/AF_INET6 `connect`. strace'in bölünmüş satırları (`<unfinished ...>` / `resumed`) her çağrı bir kez sayılacak şekilde işlenir.

**2. /proc ile ağaç doğrulaması** (`sudo python3 bench/is_proc.py pip|npm|apt`): kurulum sürerken `/proc` ~2 ms aralıkla taranır, yeni her process'in ilk görüldüğü andaki `PPid` değeri kaydedilir ve ağaçtaki ebeveyniyle karşılaştırılır. Birkaç ms yaşayan process'ler taramalar arasında kaçabilir; bunlar ayrıca raporlanır (eBPF'in /proc taramasına üstünlüğü de budur).

### M2 sonuçları (30.11, 5'er tekrar)

| büyüklük | pip (requests) | npm (express) | apt (cowsay) |
|---|---|---|---|
| process | 13 | 1 | 62 |
| ağaç derinliği | 4 | 1 | 6 |
| farklı dosya | 881 | 1859 | 2757 |
| yazılan farklı dosya | 229 | 830 | 110 |
| farklı bağlantı | 9 | 26 | 5 |
| süre (s) | 5,2 ± 0,8 | 5,2 ± 0,2 | 14,2 ± 0,8 |

Olay sayıları 5 tekrarda birebir aynı (std 0); yalnızca apt'nin connect sayısı 7,4 ± 0,5. Ham veri: `sonuclar/m2_20261130_1906.csv`, örnek kayıtlar: `sonuclar/m2_ornek_*.jsonl`.

**Gözlemler:**
- **npm tek process:** indirme ve açma Node.js içinde; `express`'in kurulum betiği yok. 2 exec = `npm` betiği → `env` → `node` (aynı PID). En çok yazan (830 dosya, `node_modules`) ve en çok bağlanan (26) yönetici.
- **apt 62 process, derinlik 6:**
  - indirme ayrı `http` yöntem process'lerinde (apt bunları normalde yetkisiz `_apt` kullanıcısıyla çalıştırır; ayrıcalık ayrımı),
  - `dpkg-preconfigure → apt-extracttemplates` (debconf soruları kurulumdan önce),
  - asıl `dpkg` 4143 açma; `.deb` bir arşiv içinde arşiv olduğu için `dpkg-deb → tar`,
  - tetikleyici: `man-db.postinst → mandb` (kılavuz dizini yeniden kuruluyor),
  - kurulum sonrası kancalar: `gdbus` (masaüstüne bildirim), `update-motd-updates-available → apt-check` (giriş mesajındaki güncelleme sayısı).
  Küçük bir paket, kurulumla doğrudan ilgisi olmayan sistem betiklerini tetikliyor.
- **pip** arada: kendisi kuruyor, yalnızca `lsb_release` ve `uname` çalıştırıyor (User-Agent için).

### İS kanıtı sonuçları (30.11)

| | strace | eBPF | fark |
|---|---|---|---|
| python: execve / openat / connect | 1 / 87 / 0 | 1 / 87 / 0 | 0 |
| pip: execve / openat / connect | 9 / 1130 / 20 | 9 / 1130 / 20 | 0 |

`/proc` PPid doğrulaması (pip): ağaçtaki 12 process'in 12'si yakalandı, **12 / 12 eşleşti**.

### Ek ölçümler (04.12, güncel collector)
- **strace, apt (62 process):** execve 59 = 59, openat 6289 = 6289, connect 27 = 27 (`sonuclar/is_strace_apt_20261204_1309.md`).
- **/proc, apt:** 60 / 60 PPid eşleşmesi; çok kısa yaşayan bir `dpkg` taramaya yakalanamadı (`sonuclar/is_proc_apt_20261204_1310.md`).
- **M1, yerel, 1 ısınma + 10 + 10:** kapalı medyan 2,173 s, açık 2,202 s, maliyet %0,7 / %1,3, p = 0,905 (anlamsız). 21.11 serisiyle (p = 0,005, %8–12) uyuşmuyor; kapalı modun kendisi de 2,98 s'den 2,17 s'ye inmiş. Yorum: pip'te maliyet en fazla ~%10 ve VM'in günlük gürültüsünün içinde (`docs/final-rapor.md`, bölüm 6).

