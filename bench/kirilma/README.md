# bench/kirilma/ — kırılma testleri (KG1–KG6)

Proje **Genel** grubunda; savunmada bu altı karttan biri uygulanır. Her kart için bir betik var. Hepsi depo kökünden ve root olarak çalışır, çıktısını ekrana ve `bench/sonuclar/kirilma_<kart>_<tarih>.txt` dosyasına yazar.

```bash
sudo apt install -y time          # bir kez (KG3 için /usr/bin/time)
sudo bash bench/kirilma/kg1.sh    # ... kg6.sh
```

| Kart | Kart ne yapar | Betik ne yapar | Beklenen davranış |
|---|---|---|---|
| **KG1** | `kill -9` | 20 s'ye yayılmış yükü izlerken 3 s sonra collector'a SIGKILL | Kayıttaki satırlar geçerli (en kötü son satır yarım); ağaç kurucu okuyor ve "yarım kayıt" diyor; izlenen komut yetim kalıp sürüyor |
| **KG2** | diski doldurur | 512 KB'lık tmpfs'e kayıt yazdırır | "çıktı dosyasına yazılamadı (No space left on device)…", çıkış kodu 2, izlenen komut durdurulur |
| **KG3** | `MemoryMax` | önce max RSS ölçer, sonra 64M / 128M / 256M ile çalıştırır | Ölçülür: hangi sınırda OOM killer devreye giriyor (çıkış 137), kayıt ne kadar dolu |
| **KG4** | `CPUQuota=20%` / rakip yük | referans, %20 CPU, %20 CPU + küçük tampon, rakip yük + küçük tampon | Kayıplar `lost` satırlarında sayılır, panoda kırmızı "kaybolan olay" kartı; beklenen yükle eksik ayrıca hesaplanır |
| **KG5** | `chmod 000` ayar dosyası | ayar.json'un iznini kaldırır, sonra geri verir | "Ayar dosyası okunamıyor … chmod 644 …", çıkış kodu 3 |
| **KG6** | `renice 19` + yük | referans ile nice 19 + 2×CPU meşgul döngü karşılaştırılır | Süre uzar; kayıp ölçülür |
| **AĞ** (`kg_ag.sh`) | ağ kesintisi (Seviye 3) | (1) boş ağ ad alanında (`unshare --net`) pip; (2) indirme başladıktan 1 s sonra nftables ile kullanıcının 443 trafiğine RST | pip hata verir; collector düzgün biter (çıkış 0), pip'in çıkış kodu `end` satırına ve ağaca yazılır; nftables kuralı test sonunda silinir |

## Savunmada hızlı mod

Sunumda kırılma testine 3 dakika ayrılıyor, KG4'ün tam sürümü ise 3 dakikadan uzun sürüyor. Bu yüzden her kart için kısa bir sürüm var. Kart betiklerinin kendisi aynı kalıyor; `HIZLI=1` yalnızca uzun koşuları atlıyor ve yükü küçültüyor:

```bash
sudo bash bench/kirilma/savunma.sh KG4   # KG1 … KG6 ya da AG
```

| Kart | Hızlı sürümde ne çalışır | Yaklaşık süre |
|---|---|---|
| KG1, KG2, KG5 | tam sürüm (zaten kısa) | 10–15 s |
| KG3 | yalnızca 64M ve 128M | ~20 s |
| KG4 | yalnızca rakip yük + küçük tampon, 20 000 olay | ~15 s |
| KG6 | yalnızca nice 19 + rakip yük, 20 000 olay | ~15 s |

**Not (08.12):** İlk VM denemesinde KG4 hızlı sürümü 3 dk 46 s, KG6 2 dk 30 s sürdü, oysa kayıtlar 3–9 s idi. Neden: rakip yük (`yes` döngüleri) collector'dan önce başlatılıyordu; eBPF programını derleyen LLVM bu yükle aynı CPU'ları paylaşıp 2 dakikadan uzun sürüyordu (`sys` süresi 10 dakikanın üstünde). Artık rakip yük collector'ın `start` satırından sonra başlıyor (`ortak.sh: rakip_baslat`): yük derlemeyi değil, ölçmek istediğimiz izlemeyi etkiliyor. İkinci denemede KG6 yine 2 dk sürdü (kayıt 6 s): nice 19'daki collector, yük bittikten sonraki kapanış işleri için `yes` döngüleri yüzünden CPU bulamıyordu. Rakip yük artık izlenen yük biter bitmez durduruluyor (`rakip_yuk_bitince_durdur`); kayıp yük sırasında oluştuğu ve çekirdekte sayıldığı için sonuç değişmiyor.
| AG | yalnızca "ağ yok" durumu | ~10 s |

## Yardımcılar
- `yuk_ac.py N [süre]`: tam N kez dosya açar (isteğe bağlı olarak süreye yayarak). Kaç `openat` üretildiği bilindiği için kayıp, collector'ın kendi sayacından bağımsız olarak da hesaplanır.
- `kayit_ozet.py kayit.jsonl [beklenen]`: satır/bozuk satır, son satırın tam olup olmadığı, `end` satırı, olay sayıları, raporlanan kayıp, beklenene göre eksik.
- `kucuk_tampon.json`: `perf_sayfa: 8` (CPU başına 32 KB); kaybı görünür kılmak için.
- `ortak.sh`: root denetimi, geçici dizin, sonuç dosyasına kaydetme.

## Bulunan hata (04.12): KG2'de collector durmuyordu
Yazma hatası `Yazici.yaz()` içinde `sys.exit(2)` ile ele alınıyordu. Ama `yaz()` çoğunlukla perf buffer'ın geri çağırma fonksiyonundan çağrılıyor; bu fonksiyonu C kodu (ctypes) çağırdığı için içindeki istisnalar (sys.exit dahil) yutulur ve program devam eder. Düzeltme: hata `Yazici.hata`'ya kaydediliyor, ana döngü her turda bakıp izlenen komutu durduruyor ve kod 2 ile çıkıyor. `/dev/full` ile denendi (her yazmada ENOSPC veren aygıt).

## Bulunan sorun (04.12): rakip yük altında kayıplar "0" raporlanıyordu
İlk koşularda KG4'ün "rakip yük + küçük tampon" koşusu 50 000 olaydan 104'ünü, KG6'nın "nice 19 + yük" koşusu 3 119'unu yakaladı; ikisi de **0 kayıp** raporladı. Yük üreticisi bilinen sayıda olay ürettiği için açık görüldü.

1. **İlk hipotez (yanlış çıktı):** çekirdek, aynı CPU'da başka bir eBPF programı çalışırken programımızı atlıyor (recursion koruması). collector'a her programın `recursion_misses` sayacını `/proc/self/fdinfo`'dan okuyan bir ölçüm eklendi. Sonuç: yük altında programlar 12,6 milyon kez çalıştı, **0 atlama**. Hipotez reddedildi; ölçüm kaldı (`end` satırında `bpf`, `atlanan`).
2. **Asıl neden:** yakalanan sayı (~3 500) bir CPU'nun perf buffer'ına sığan olay sayısına denk (256 sayfa = 1 MB, olay ~340 B). nice 19 ve meşgul CPU'lar yüzünden collector tamponu boşaltamadı; tampon doldu, çekirdek yeni olayları attı ve saydı. Ama çekirdek bu sayıyı kullanıcı alanına bir **LOST kaydıyla, ancak tamponda yer açılıp bir sonraki olay yazılırken** bildirir. İzlenen komut bittiği için yeni olay gelmedi, LOST kaydı hiç yazılmadı.
3. **Düzeltme:** eBPF programı `perf_submit`'in dönüş değerine bakıyor; başarısızsa çekirdek içindeki CPU başına bir sayacı (`dusen`) artırıyor. collector bitişte bu sayacı okuyor (`end` satırında `dusen`); ağaç kurucu ve pano kaybı bu kesin sayıdan alıyor. LOST bildirimleri karşılaştırma için tutuluyor.

## Sonuçlar (04.12, VM: Ubuntu 26.04.1, çekirdek 7.0.0-43, 4 CPU)

| Kart | Sonuç |
|---|---|
| **KG1** `kill -9` | Çıkış 137. 1554 satırın hepsi geçerli JSON, son satır tam; ağaç kurucu okudu ve "yarım kayıt" uyardı. İzlenen komut yetim kalıp sürdü. ✅ |
| **KG2** disk dolu | "çıktı dosyasına yazılamadı (No space left on device)…", çıkış 2, izlenen komut SIGINT ile durduruldu. Dolduğu andaki 3312 satır geçerli, yalnızca son satır yarım. ✅ |
| **KG3** bellek | Sınırsız max RSS 175 MB (çoğu eBPF'i derleyen LLVM). **64M: OOM killer** (çekirdek günlüğü: `Memory cgroup out of memory: Killed process … anon-rss:64928kB, file-rss:90048kB`), collector derleyemeden öldü. **128M ve 256M: sorunsuz**, kayıp 0. 175 MB'tan küçük sınırın yetmesinin nedeni: ~90 MB'ı diskten eşlenmiş dosya sayfaları; çekirdek bunları geri alabiliyor. |
| **KG4** CPU / rakip yük | Tablo aşağıda. Kayıplar `dusen` sayacıyla kesin sayılıyor ve panoda kırmızı kartta görünüyor. ✅ |
| **KG5** `chmod 000` | Root `cat` ile okuyabildi (CAP_DAC_OVERRIDE), collector izin bitini denetleyip reddetti, çıkış 3. ✅ |
| **KG6** nice 19 + yük | Tablo aşağıda: collector CPU bulamadı, tampon taştı, kayıplar kesin sayıldı. ✅ |
| **AĞ** kesintisi (08.12) | (1) Ağ yok: pip DNS'i çözemedi (8 deneme, hepsi `127.0.0.53:53`), 1,2 s'de çıkış 1. (2) İndirme sırasında 443'e RST: numpy'den sonra pandas alınamadı, 2,3 s'de çıkış 1 (37 connect). İki durumda collector 0 ile bitti, pip'in kodu `end` satırına ve ağaca yazıldı; test sonunda nftables kuralı silindi, ağ açık. İlk koşu betikteki bir izin hatasını buldu (venv klasörü root'a aitti → komut 127); düzeltildi. ✅ |

**Kayıp sayımı (KG4, KG6; yük: 50 000 dosya açma, referansta 50 052 `open` olayı):**

| Koşu | Süre | Yakalanan | Düşen (`dusen`, kesin) | Toplam | LOST bildirimi |
|---|---|---|---|---|---|
| referans | 15,1 s | 50 052 | 0 | 50 052 | 0 |
| CPU %20 | 134,7 s | 50 052 | 0 | 50 052 | 0 |
| CPU %20 + küçük tampon (8 sayfa) | 44,0 s | 10 951 | 39 101 | **50 052** | 33 898 |
| rakip yük (2×CPU `yes`) + küçük tampon | 1,7 s | 2 588 | 47 464 | **50 052** | 11 172 |
| nice 19 + rakip yük (normal tampon) | 22,0 s | 3 127 | 46 925 | **50 052** | 0 |

- Her koşuda **yakalanan + düşen = 50 052**: hiçbir olay hesap dışı kalmıyor.
- Çekirdeğin LOST bildirimi kaybı eksik ya da hiç göstermiyor; `dusen` sayacı bu yüzden eklendi.
- CPU %20 tek başına kayıp yaratmıyor: izlenen yük de aynı cgroup'ta olduğu için o da yavaşlıyor (15 s → 135 s). Kaybın nedeni okuyucunun (collector) tamponu boşaltamaması: küçük tampon ya da CPU bulamaması.
- `recursion_misses` bütün koşularda 0.

İlk koşuların (12:15 KG4, 12:23 ve 12:42 KG6) çıktıları da `bench/sonuclar/`'da duruyor: sorunun ilk görüldüğü hâl.
