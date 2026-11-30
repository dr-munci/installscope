# K3: Ara Rapor (v0.5)

**Proje:** 010 · eBPF Gözlem Panosu: Bir Kurulum Sisteme Ne Yapar?
**Teslim:** 10.12 · **Sürüm:** `v0.5` · **Depo:** https://github.com/dr-munci/installscope
**Demo videosu:** https://youtu.be/0Bc8aOPbpl8

## 1. Özet

Çekirdek uçtan uca çalışıyor (Seviye 1):

```
pip install ──► collector (eBPF) ──► pip.jsonl ──► tree/agac.py ──► pip_agac.json ──► dashboard/index.html
```

- **collector** kurulum komutunu kendisi başlatır ve yalnızca onun process ağacındaki `execve`, `openat`, `connect` ve `fork` olaylarını yakalar. Olay sayıları strace ile doğrulandı (99 = 99).
- **tree** olaylardan kökü kurulum komutu olan **process ağacını** kurar (büküm). `exec` etmeyen alt kabukları, thread'leri, orphan'ları ve yeniden ebeveynlenmeyi ayırt eder. 9 test.
- **dashboard** solda ağaç, sağda zaman çizelgesi gösterir. Filtre, özet kartları ve process ayrıntısı içerir. Bir process seçilince çizelge onun alt ağacına daralır.
- **M1 (izleme maliyeti):** %8–12 (yerel, 10 + 10 tekrar, p = 0,005).

## 2. Bir kurulum sisteme ne yapar? İlk cevap

`pip install requests` (temiz venv, 30.11, VM'de):

```
pip [5622]  /home/vboxuser/agac_venv/bin/pip  (1024 open, 20 connect)
├─ lsb_release [5626]  /usr/bin/lsb_release  (4 open)
│  ├─ getopt [5627]  /usr/bin/getopt  (30 open)
│  ├─ lsb_release [5628]
│  │  ├─ cut [5630]  /usr/bin/cut  (12 open)
│  │  └─ tr [5631]  /usr/bin/tr  (12 open)
│  ├─ lsb_release [5632]
│  │  └─ cut [5634]  /usr/bin/cut  (12 open)
│  ├─ lsb_release [5636]
│  │  └─ tr [5638]  /usr/bin/tr  (12 open)
│  └─ lsb_release [5639]
│     └─ tr [5641]  /usr/bin/tr  (12 open)
└─ uname [5642]  /usr/bin/uname  (12 open)

Özet: 13 process, derinlik 4, 881 farklı dosya, 9 farklı bağlantı, 0 orphan, kayıp olay 0
```

Gözlemler:
- **Paket yüklemek 12 başka program çalıştırıyor.** pip, PyPI'ye gönderdiği User-Agent için işletim sistemi bilgisini `lsb_release` ve `uname` ile topluyor. `lsb_release` bir kabuk betiği. İçindeki her `$( ... | cut ...)` komut ikamesi bir `fork`, bu yüzden ağaçta 4 alt kabuk var. Alt kabuklar `exec` etmiyor ve dosya açmıyor. Ağaçta görünmelerinin tek sebebi `fork` olayı.
- **Ağ:** önce `127.0.0.53:53` (systemd-resolved, DNS), sonra PyPI CDN'ine 443 portundan. 20 bağlantı 9 farklı adrese gidiyor, çünkü her sunucuya hem IPv4 hem IPv6 deneniyor.
- **Dosyalar:** 1130 açma, 881 farklı dosya. Bir kısmı başarısız: örneğin `python3._pth`, `ret = -2` (ENOENT). Python, var olmayan yapılandırma dosyalarını sırayla deniyor.
- **Thread'ler:** ham kayıtta 16 `fork` olayı var, ağaçta 12 doğum. Kalan 4 olay pip'in thread'leri. Thread'lerin olayları process'in `tgid`'siyle geldiği için ağaç kurucu onları ayrı düğüm yapmıyor.

Ham kayıt: [`tree/ornekler/pip_gercek.jsonl`](../tree/ornekler/pip_gercek.jsonl)

## 3. Bileşenler ve tasarım kararları

| Bileşen | Karar | Neden |
|---|---|---|
| collector | Hedef komutu `fork` edip iki boruyla bekletir, kökü sonra izlemeye alır | kök PID baştan bilinsin, ilk olay kaçmasın; collector'ın kendi hazırlık işleri kayda girmesin |
| collector | Filtre çekirdekte (`izlenen` haritası, fork ile büyür, exit ile temizlenir) | ağaç dışındaki olaylar perf buffer'ı doldurmasın |
| collector | `openat`, `raw_syscalls` giriş + çıkışla yakalanır | çekirdek 7.0'da `sys_enter_openat` olay vermedi (bölüm 4) |
| collector | Her bcc programı `-fms-extensions` ile derlenir | çekirdek 7.0 başlıkları (bölüm 4) |
| collector | Her JSONL satırından sonra `flush` | KG1: `kill -9` sonrası en fazla son satır kaybolur |
| tree | Olaylar `ts_ns`'ye göre sıralanır | perf buffer CPU başına ayrı, olaylar karışık sırayla geliyor |
| tree | `fork` olayının adı çocuğa da yazılır | çocuk, `exec` edene kadar ebeveyninin kopyası |
| dashboard | Canvas ile çizim | pip'te 1000'den fazla `open` olayı var |
| dashboard | Tek HTML, sunucu yok, dosya yerelde okunur | basit, taşınabilir, veri dışarı çıkmaz |

## 4. Karşılaşılan sorunlar (işletim sistemi kanıtı)

1. **Hazır bcc araçları çekirdek 7.0'da derlenmiyor.** `struct filename` içindeki adsız gömülü yapı ancak `-fms-extensions` ile geçerli. Kontrol deneyi: aynı program bayrakla çalıştı, bayraksız `static_assert` hatası verdi.
2. **`sys_enter_openat` olayları gelmiyor.** strace 99 `openat` saydı, collector 0. Çekirdek 7.0'da bu tracepoint'e dosya adını olayın içine kopyalayan yeni bir alan eklenmiş (`__filename_val`). bpftrace aynı olayları görüyordu, demek ki sorun bizim programımızdaydı. `raw_syscalls` ile çözüldü, sonuç 99 = 99. Bu hatayı M1'de tekrardan tekrara değişen `open` sayıları (42–886) ele verdi. Perf buffer "0 kayıp" diyordu.
3. **eBPF doğrulayıcısı** ilk `raw_syscalls` sürümünü reddetti (`dereference of modified ctx ptr`). Derleyici iki dalı birleştirip olay verisini değişken konumdan okuyordu. Yalnızca `openat` izlenerek dallanma kaldırıldı.
4. **`exec` etmeyen alt kabuklar ağaçta boşluk bırakıyordu** (H2'de `cut` ve `tr` ebeveynsiz görünüyordu). `fork` olayları eklenerek çözüldü, orphan sayısı 0'a indi.

Ayrıntılar: [ortam.md](ortam.md), [K2-olcum.md](K2-olcum.md)

## 5. Ölçüm (M1, K2'den)

| Kaynak (10 + 10) | Maliyet (ortalama / medyan) | p |
|---|---|---|
| yerel (ağsız) | %11,5 / %8,3 | 0,005 |
| ağ | %−12,8 / %8,5 (bir 21 s aykırı değer) | 0,555; aykırı değer hariç 0,033 |

M1 ölçümleri `fork` olayı eklenmeden önce alındı. Fork olayı pip kurulumunda yalnızca 16 olay ekliyor (1175 olayın %1,4'ü). Final ölçümleri güncel collector ile tekrarlanacak.

## 6. Kırılma testleri

| Kart | Durum |
|---|---|
| KG1 `kill -9` | Kod hazır (satır başına `flush`; ağaç kurucu bozuk son satırı atlıyor ve `yarim_kayit` ile uyarıyor; testi var). VM'de canlı test W52'de. |
| KG2 disk dolu | Kod hazır (yazma hatası yakalanıyor, anlamlı mesaj veriliyor). Test W52'de. |
| KG3 `MemoryMax=64M` | W52 |
| KG4 `CPUQuota` / rakip yük | Kayıp olaylar sayılıyor, panoda kartta görünüyor. Ölçüm W52'de. |
| KG5 `chmod 000` ayar | ✅ Denendi: anlamlı hata, çıkış kodu 3 |
| KG6 `renice 19` + yük | W52 |
| Ctrl+C / SIGTERM | ✅ İzlenen komut da durduruluyor, kayıt `"durduruldu": true` ile kapanıyor |

## 7. Plan ve gerçekleşen

| Hafta | Plan | Gerçekleşen |
|---|---|---|
| W45–46 | K1, ortam | ✅ K1; çekirdek 7.0 / bcc sorunu çözüldü |
| W46–47 | Collector v0 | ✅ W46'da bitti (bir hafta erken); v1 (ayar, Ctrl+C) W47 |
| W48 | M1, K2 | ✅ M1 10 + 10; `openat` hatası bulundu ve düzeltildi |
| W49 | Process ağacı | ✅ ağaç + 9 test; **pano v0.5 öne çekildi** |
| W50 | Pano, video, ara rapor | ✅ pano hazır; video ve bu rapor |

Commit geçmişi 5 farklı haftaya yayıldı (W45–W49).

## 8. Kalan işler (final)

| Hafta | İş |
|---|---|
| W51 | **M2:** npm, pip ve apt karşılaştırması (process, dosya, bağlantı sayısı, ağaç derinliği; 5'er tekrar). **İS kanıtı:** strace sayımlarının sistematik karşılaştırması; `/proc/<pid>/status` PPid örneklemesiyle ağacın tutarlılığı. |
| W52 | **M3:** yük altında olay kaybı. Kırılma testleri KG1–KG6 betikleri ve sonuçları. M1'in güncel collector ile tekrarı. |
| W53 | Final rapor, savunma hazırlığı. Pano: klavyeyle gezinme, olay listesini dışa aktarma. |

Bilinen sınırlar: yalnızca x86_64 (`openat` çağrı numarası 257); aynı PID'in kısa sürede yeniden kullanılması ayırt edilmiyor; `openat2`, `creat` ve UNIX soketleri izlenmiyor.

## 9. Üretken YZ kullanımı
Kod ve belge taslakları YZ desteğiyle (Claude) hazırlandı. Her bileşeni kendi VM'imde çalıştırdım, ölçümleri ben aldım ve sonuçları okuyarak hataları buldum (ör. `openat` sayılarındaki tutarsızlık). 13.11'den beri her değişikliği kendi adımla commit'liyorum. Ayrıntılı beyan: [README](../README.md#üretken-yapay-zekâ-kullanım-beyanı).
