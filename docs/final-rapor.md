# Final Rapor: installscope

**Proje:** 010 · eBPF Gözlem Panosu: Bir Kurulum Sisteme Ne Yapar?
**Ders:** BMU1301 İşletim Sistemleri · **Depo:** https://github.com/dr-munci/installscope · **Demo videosu (K3):** https://youtu.be/0Bc8aOPbpl8

## 1. Özet

Bir paket kurulumu (`pip`, `npm`, `apt`) sırasında sistemde olanları eBPF ile çekirdekten yakalayan, olayları **kökü kurulum komutu olan bir process ağacına** bağlayan (büküm) ve bir panoda gösteren bir araç geliştirdim.

```
kurulum komutu ──► collector (eBPF: exec, fork, openat, connect) ──► JSONL ──► tree/agac.py ──► JSON ──► dashboard/index.html
```

Başlıca sonuçlar:
- **Ne yapıyor?** `apt install cowsay` 62 process, 6 kuşak derinlik ve 2757 farklı dosya üretiyor. `npm install express` her şeyi tek bir process'te yapıyor ama 830 dosya yazıyor. `pip install requests` User-Agent için `lsb_release` ve `uname` çalıştırıyor (bölüm 4).
- **Doğruluk:** strace ile **aynı çalıştırmada** fark 0 (pip 1159 çağrı, apt 6375 çağrı / 62 process). `/proc` PPid ile ağaç pip 12/12, apt 60/60 eşleşti. Kırılma testlerinde **yakalanan + düşen = üretilen** (50 052).
- **Maliyet (M1):** pip kurulumunda izlemenin maliyeti küçük: bir seride %8–12 (p = 0,005), diğerinde %1 (p = 0,91, anlamsız). En fazla ~%10 ve günden güne VM gürültüsünün içinde.
- **Çekirdek 7.0'da** dört sorunla karşılaştım ve her birinin nedenini ölçüm ya da kontrol deneyiyle gösterdim (bölüm 5).

## 2. Ortam

| | |
|---|---|
| VM | VirtualBox, 4 CPU, Ubuntu 26.04.1 LTS |
| Çekirdek | 7.0.0-43-generic |
| bcc / LLVM / Python | 0.35.0 / 21.1.8 / 3.14.4 |

Ayrıntılar ve kurulum: [ortam.md](ortam.md). Her ölçüm ortamı `bench/sonuclar/*_ortam.txt` dosyalarına kendisi yazar.

## 3. Tasarım (F1: çalışırlık ve büküm)

### 3.1 collector ([`collector/`](../collector/README.md))
| Olay | Kanca | Neden |
|---|---|---|
| exec | `sched:sched_process_exec` tracepoint | yalnızca başarılı exec'ler; program yolu olayın içinde |
| fork | `sched:sched_process_fork` tracepoint | exec etmeyen alt kabukları ağaca bağlar; izlenen kümeyi büyütür |
| openat | `raw_syscalls:sys_enter` + `sys_exit` (çağrı 257) | çekirdek 7.0'da `syscalls:sys_enter_openat` olay vermedi (5.2); çıkışta dosya adı ve dönüş değeri |
| connect | `syscalls:sys_enter_connect` | IPv4/IPv6 adres ve port |

- **Kök PID baştan biliniyor:** collector komutu `fork` ediyor, çocuk kimliğini değiştirip iki boruyla bekliyor, kök eBPF haritasına yazılınca `exec` ediyor. İlk olay kaçmıyor, collector'ın kendi hazırlık işleri de kayda girmiyor.
- **Filtre çekirdekte:** `izlenen` haritası `fork` ile büyüyor, `exit` ile temizleniyor. Ağaç dışındaki olaylar kullanıcı alanına hiç gelmiyor.
- **Sağlamlık:** her JSONL satırından sonra `flush` (KG1); yazma hatası ana döngüde ele alınıyor (KG2); ayar dosyası izin denetimi (KG5); Ctrl+C/SIGTERM'de izlenen komut da durduruluyor.
- **Kayıp sayımı:** `perf_submit` başarısız olursa eBPF programı çekirdekte bir sayaç (`dusen`) artırıyor; ayrıca her programın `recursion_misses` sayacı okunuyor (5.4).

### 3.2 Ağaç ([`tree/`](../tree/README.md))
- Olaylar `ts_ns`'ye göre sıralanıyor (perf buffer CPU başına ayrı, olaylar karışık geliyor).
- Ebeveyn: `fork` olayı ve her olayın `ppid`'i (çekirdekten `real_parent->tgid`).
- `exec` etmeyen alt kabuk ağaçta kalıyor; adı ebeveyninin adı (fork edilen çocuk, exec edene kadar onun kopyası).
- Thread'ler atılıyor (yalnızca fork olayı, çocuğu yok; olayları tgid ile geliyor).
- Orphan (ebeveyni ağaçta yok) köke bağlanıp işaretleniyor; yeniden ebeveynlenme (ppid sonradan değişti) işaretleniyor.
- Bozuk son satır atlanıyor, `end` yoksa "yarım kayıt" uyarısı veriliyor. **9 birim testi.**

### 3.3 Pano ([`dashboard/`](../dashboard/README.md))
Tek HTML dosyası, dış kütüphane yok, veri tarayıcıda yerel olarak okunuyor. Solda ağaç (bir process seçilince çizelge onun alt ağacına daralır), sağda zaman çizelgesi (▲ exec ◆ fork | open ● connect, canvas). Filtre, özet kartları (kaybolan olay kırmızı), process ayrıntısı (başarısız açmalar üstü çizili). Demo modu: açıklama şeridi (`tools/demo.sh`).

## 4. Bir kurulum sisteme ne yapar? (M2)

5'er tekrar, her tekrar temiz başlangıçla (yeni venv / boş proje ve `npm cache clean` / `apt-get remove --purge`, `autoremove`, `clean`), ağdan indirerek. Ham veri: `bench/sonuclar/m2_20261130_1906.csv`.

| büyüklük | pip (requests) | npm (express) | apt (cowsay) |
|---|---|---|---|
| process | 13 | 1 | 62 |
| ağaç derinliği | 4 | 1 | 6 |
| farklı dosya | 881 | 1859 | 2757 |
| yazılan farklı dosya | 229 | 830 | 110 |
| farklı bağlantı | 9 | 26 | 5 |
| exec / open / connect | 9 / 1130 / 20 | 2 / 2139 / 40 | 59 / 6290 / 7,4 ± 0,5 |
| süre (s) | 5,2 ± 0,8 | 5,2 ± 0,2 | 14,2 ± 0,8 |

Olay sayıları 5 tekrarda birebir aynı (std 0); yalnızca süreler (ağ) ve apt'nin bağlantı sayısı (ayna sunucusu seçimi) değişiyor.

**pip:** kurulumu kendi process'inde yapıyor; PyPI'ye gönderdiği User-Agent için `lsb_release` (kabuk betiği; her `$( … )` komut ikamesi bir fork → 4 alt kabuk, `cut`, `tr`, `getopt`) ve `uname` çalıştırıyor. Bağlantılar: önce `127.0.0.53:53` (systemd-resolved), sonra PyPI CDN'ine 443 portundan, her sunucuya hem IPv4 hem IPv6.

**npm:** tek process; `npm` betiği → `env` → `node` (iki exec, aynı PID). express'in kurulum betiği yok; indirme ve açma Node.js içinde. En çok yazan (830 dosya, `node_modules`) ve en çok bağlanan yönetici.

**apt:** en zengin ağaç:
- indirme ayrı `http` yöntem process'lerinde (apt bunları yetkisiz `_apt` kullanıcısıyla çalıştırır),
- `dpkg-preconfigure → apt-extracttemplates` (debconf soruları kurulumdan önce),
- asıl `dpkg` 4143 açma; `.deb` arşiv içinde arşiv olduğu için `dpkg-deb → tar`,
- tetikleyici: `man-db.postinst → mandb` (kılavuz dizini yeniden kuruluyor),
- kurulum sonrası kancalar: `gdbus` (masaüstüne bildirim), `update-motd-updates-available → apt-check` (giriş mesajındaki güncelleme sayısı).

**Sonuç:** "Bir kurulum ne yapar?" sorusunun cevabı yöneticiye göre çok değişiyor. Küçük bir apt paketi, kurulumla doğrudan ilgisi olmayan sistem betiklerini tetikliyor. Bu ilişkiler ancak olaylar process ağacına bağlanınca görünüyor.

## 5. İşletim sistemi derinliği (F2)

### 5.1 Doğrulama: strace ve /proc
**strace ile aynı çalıştırma** (`bench/is_strace.py`): komut `strace -f` altında, strace de collector altında çalışıyor; iki araç aynı process'lerin aynı çağrılarını görüyor. strace'in bölünmüş satırları (`unfinished`/`resumed`) her çağrı bir kez sayılacak şekilde işleniyor.

| Hedef | execve | openat | connect (AF_INET/6) |
|---|---|---|---|
| python3 -c import … | 1 = 1 | 87 = 87 | 0 = 0 |
| pip install requests (13 process) | 9 = 9 | 1130 = 1130 | 20 = 20 |
| apt-get install cowsay (62 process) | 59 = 59 | **6289 = 6289** | 27 = 27 |

**/proc ile ağaç** (`bench/is_proc.py`): kurulum sürerken `/proc` ~2 ms aralıkla taranıyor; her yeni process'in ilk görüldüğü andaki `PPid` değeri ağaçtaki ebeveyniyle karşılaştırılıyor. pip: **12 / 12**, apt: **60 / 60** eşleşti (apt'de çok kısa yaşayan bir `dpkg` taramaya yakalanamadı). Birkaç ms yaşayan process'ler taramalar arasında kaçabilir; eBPF'in /proc taramasına üstünlüğü de budur.

### 5.2 Çekirdek 7.0'da karşılaşılan sorunlar
1. **Hazır bcc araçları derlenmiyor:** `struct filename` içindeki adsız gömülü yapı (`struct __filename_head;`) ancak `-fms-extensions` ile geçerli; yoksa `static_assert(sizeof(struct filename) % 64 == 0)` patlıyor. **Kontrol deneyi:** aynı program bayrakla çalıştı, bayraksız aynı hatayı verdi.
2. **`syscalls:sys_enter_openat` olay vermiyor:** format dosyasında yeni `__data_loc char[] __filename_val` alanı (çekirdek dosya adını olaya kendisi kopyalıyor). strace 99, collector 0 saydı; bağımsız araç bpftrace aynı olayları gördü (sorun bizim programda). Çözüm `raw_syscalls`; sonuç 99 = 99. Bu hatayı M1'de tekrardan tekrara değişen `open` sayıları (42–886) ele verdi.
3. **eBPF doğrulayıcısı** ilk `raw_syscalls` sürümünü reddetti (`dereference of modified ctx ptr`): derleyici iki dalı birleştirip bağlam verisini değişken konumdan okuyordu. Yalnızca `openat` izlenerek dallanma kaldırıldı (glibc `open()` da `openat` kullanıyor).
4. **perf buffer'ın kayıp bildirimi gecikmeli** (5.4).

### 5.3 İşletim sistemi kavramları projede nerede
| Kavram | Nerede |
|---|---|
| fork / exec / exit, process ağacı, `real_parent`, tgid–tid | ağaç; thread'ler ve alt kabuklar; yeniden ebeveynlenme (init / subreaper) |
| Sistem çağrısı giriş/çıkış, dönüş değerleri (`-ENOENT`) | `raw_syscalls`; başarısız açmalar |
| Kullanıcı/çekirdek sınırı, kopyalama (`bpf_probe_read_user_str`), sayfa hatası | çıkışta dosya adını okuma; 7.0'daki faultable tracepoint değişikliği |
| Halka tampon, üretici–tüketici, CPU başına veri | perf buffer, `BPF_PERCPU_ARRAY`, kayıp sayımı |
| Yetki: root, `CAP_DAC_OVERRIDE`, setuid/setgid sırası | KG5; collector'ın sudo kullanıcısına dönmesi |
| Sinyaller: SIGINT, SIGTERM, SIGKILL (137) | durdurma; KG1 |
| cgroup v2: `memory.max`, `cpu.max`, OOM killer | KG3, KG4 |
| Zamanlayıcı: nice, CFS ağırlığı | KG6 |
| Sayfa önbelleği, `drop_caches` | M1 yöntemi |
| Dosya sistemi dolu (ENOSPC), tmpfs | KG2 |

### 5.4 Kayıp sayımı: kırılma testinin bulduğu sorun
KG4 ve KG6'nın ilk koşularında, rakip yük altında 50 000 olayın %94–99'u kayboldu ve collector **"0 kayıp"** dedi. Yük üreticisi bilinen sayıda olay ürettiği için fark edildi.
- **Hipotez 1 (reddedildi):** çekirdek, aynı CPU'da başka bir eBPF programı çalışırken programımızı atlıyor. Her programın `recursion_misses` sayacı `/proc/self/fdinfo`'dan okundu: 12,6 milyon çalıştırmada **0 atlama**.
- **Asıl neden:** yakalanan sayı bir CPU'nun tamponuna sığan olaya denk (~3 500). Okuyucu (collector) CPU bulamayınca tampon doldu; çekirdek düşen olayları saydı ama bunu kullanıcı alanına bir LOST kaydıyla, **ancak bir sonraki olay yazılırken** bildiriyor. İz bitince bildirim hiç gelmedi.
- **Düzeltme:** eBPF programı `perf_submit`'in dönüş değerine bakıp düşen olayları CPU başına bir sayaçta (`dusen`) kendisi sayıyor. Sonuç: her koşuda **yakalanan + düşen = 50 052**.

## 6. Ölçüm (F3)

### M1 – İzleme maliyeti
Aynı kurulum, izleme kapalı ve açık. Her ölçümden önce temiz venv ve `drop_caches`; kapalı/açık sırası her tekrarda yer değiştiriyor; kaydedilmeyen bir ısınma turu; süreye eBPF derlemesi katılmıyor. İstatistik: medyan ve Welch t-testi (p değeri, Simpson integrali; tablo değerleriyle doğrulandı).

| Kaynak (1 ısınma + 10 + 10) | Kapalı medyan | Açık medyan | Maliyet (ortalama / medyan) | p |
|---|---|---|---|---|
| yerel (ağsız), 21.11 | 2,982 s | 3,229 s | %11,5 / %8,3 | **0,005** |
| ağ, 21.11 | 5,784 s | 6,272 s | %−12,8 / %8,5 (bir 21 s aykırı değer) | 0,555 (aykırı hariç 0,033) |
| yerel, güncel collector, 04.12 | 2,173 s | 2,202 s | %0,7 / %1,3 | 0,905 |

**Yorum:** iki yerel seri uyuşmuyor: 21.11'de fark anlamlı (%8–12), 04.12'de anlamsız (%1). Kapalı modun kendisi de değişti (medyan 2,98 s → 2,17 s): VM'in o günkü durumu (arka plandaki otomatik güncellemeler, host yükü, CPU frekansı) ölçümü izlemenin etkisinden daha çok etkiliyor. Bu yüzden "maliyet %X'tir" demek yerine: pip gibi saniyede birkaç yüz sistem çağrısı yapan bir kurulumda izlemenin maliyeti **en fazla ~%10 ve tutarlı biçimde ölçülemeyecek kadar küçük**. Sistem çağrısı yoğun bir yükte (kırılma testlerindeki 50 000 açma) ise kayıt süresi belirgin biçimde uzuyor; bunun bir kısmı collector'ın olayları işleme süresi (aşağıdaki not).

**Ölçüm notu:** açık modda süre, collector'ın `waitpid` ile çocuğun bittiğini gördüğü ana kadar ölçülüyor; bu kontrol perf buffer okumaları arasında yapıldığı için, çok olay üreten yüklerde süre olayların işlenme süresi kadar şişebilir. pip (~1 100 olay) için etkisi küçük; kırılma testlerindeki süreler bu yüzden "kayıt süresi" olarak okunmalı.

Yöntemin gelişimi: ilk 5 + 5 ölçümde `open` sayıları tutarsızdı (5.2-2 hatası); düzeltmeden sonra fark gürültüden ayırt edilemedi (p = 0,47) ve ilk tekrarlar hep yavaştı. Isınma turu ve 10 tekrar eklenince p = 0,005.

### M2 – Kurulum karşılaştırması
Bölüm 4.

### M3 – Olay kaybı (kırılma testleriyle)
| Koşu | Yakalanan | Düşen | LOST bildirimi |
|---|---|---|---|
| referans (kayıt 15,1 s) | 50 052 | 0 | 0 |
| CPU %20 (kayıt 134,7 s) | 50 052 | 0 | 0 |
| CPU %20 + küçük tampon (8 sayfa) | 10 951 | 39 101 | 33 898 |
| rakip yük + küçük tampon | 2 588 | 47 464 | 11 172 |
| nice 19 + rakip yük | 3 127 | 46 925 | 0 |

CPU %20 tek başına kayıp yaratmıyor: izlenen yük de collector ile aynı cgroup'ta olduğu için olay üretimi de yavaşlıyor (kayıt 15 s → 135 s). Kaybı yaratan, okuyucunun tamponu boşaltamaması.

## 7. Tekrar üretilebilirlik (F4)
- Her ölçüm betiği ortamı (çekirdek, işletim sistemi, Python, bcc, CPU, ayar) sonuç dosyasının yanına yazıyor.
- Ham veri (`bench/sonuclar/*.csv`, örnek JSONL kayıtları) depoda; ağaç ve pano ham kayıttan tek komutla üretiliyor.
- `tree/test_agac.py`: 9 test (eBPF gerekmez). `bench/istatistik.py`: p değeri tablo değerleriyle doğrulandı.
- Kurulum ve çalıştırma: README, `docs/ortam.md`, her klasörün README'si.
- Olay sayıları tekrarlar arasında sabit (M2'de std 0).

## 8. Demo ve kırılma testleri (F5)
Demo: `bash tools/demo.sh` (K3 videosu). Kırılma testleri: [`bench/kirilma/`](../bench/kirilma/README.md), her kart için bir betik.

| Kart | Sonuç |
|---|---|
| KG1 `kill -9` | çıkış 137; 1554 satırın hepsi geçerli; ağaç "yarım kayıt" uyarısıyla kuruldu; izlenen komut yetim kaldı |
| KG2 disk dolu | "No space left on device" mesajı, çıkış 2, izlenen komut durduruldu (bulunan hata: ctypes geri çağırması `sys.exit`'i yutuyordu) |
| KG3 `MemoryMax` | max RSS 175 MB; 64M'de OOM killer, 128M yeterli (dosya sayfaları geri alınabiliyor) |
| KG4 CPU %20 / rakip yük | kayıp kesin sayılıyor, panoda kırmızı kart (6. bölüm, M3) |
| KG5 `chmod 000` | root okuyabildiği hâlde izin bitleri denetlenip reddedildi, çıkış 3 |
| KG6 nice 19 + yük | collector CPU bulamadı, 46 925 olay düştü ve kesin sayıldı |
| Ağ kesintisi (`kg_ag.sh`, 08.12) | ağ yok: pip 1,2 s'de çıkış 1 (8 DNS denemesi, `127.0.0.53:53`); indirme sırasında 443'e RST: pip 2,3 s'de çıkış 1 (37 connect). İki durumda collector düzgün bitti (0), pip'in kodu `end` satırına ve ağaca yazıldı |

## 9. Sınırlar
- Yalnızca x86_64 (`openat` çağrı numarası 257).
- `openat2`, `creat`, UNIX soketleri izlenmiyor.
- Aynı PID'in kısa sürede yeniden kullanılması ayırt edilmiyor; iz bırakmadan biten fork'lar thread sanılıp atılıyor.
- Yoğun yükte olaylar düşebiliyor; düşen olaylar kesin sayılıyor ama geri getirilemiyor. Daha büyük tampon (`perf_sayfa`) kaybı azaltır, belleği artırır.
- `raw_syscalls` her sistem çağrısında çalışıyor; maliyetin bir kısmı buradan (M1).
- Açık modda süre ölçümü olay işleme gecikmesiyle şişebilir (6. bölüm, ölçüm notu).

## 10. Üretken YZ kullanımı
Kod ve belge taslakları YZ desteğiyle (Claude) hazırlandı. Her bileşeni kendi VM'imde çalıştırdım, bütün ölçümleri ben aldım ve sonuçları okuyarak hataları buldum: `openat` sayılarındaki tutarsızlık, kırılma testlerindeki sessiz kayıp. 13.11'den beri her değişikliği kendi adımla commit'liyorum. Ayrıntılı beyan: [README](../README.md#üretken-yapay-zekâ-kullanım-beyanı).
