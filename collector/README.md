# collector/

bcc ile `execve`, `openat` ve `connect` olaylarını yakalayıp tek bir JSONL akışına yazar.

| Dosya | Ne |
|---|---|
| `izleyici.c` | Çekirdekte çalışan eBPF programı. Yalnızca kurulum ağacındaki process'lerin olaylarını gönderir. |
| `collector.py` | eBPF'i yükler, komutu başlatır, olayları JSONL'ye yazar. |
| `ayar.json` | Hangi olay tiplerinin izleneceği ve perf buffer boyutu. |
| `deneme_exec.py` | H1 ortam denemesi (bkz. [docs/ortam.md](../docs/ortam.md)). |

## Kullanım (VM'de, depo kökünden)

```bash
sudo python3 collector/collector.py -o pip.jsonl -- ~/deneme/bin/pip install requests
sudo python3 collector/collector.py --root -o apt.jsonl -- apt-get install -y cowsay
```

- Komut, `sudo`'yu çağıran kullanıcı olarak çalışır. `--root` verilirse root kalır (apt için).
- `head -3 pip.jsonl` ile ilk satırlara bakılabilir.

## Ayar dosyası (`ayar.json`)

```json
{"olaylar": ["exec", "open", "connect"], "perf_sayfa": 256}
```
- `olaylar`: izlenecek tipler (exec, open, connect). Listede olmayan tipin probe'u `#ifdef` ile derlenmez, çekirdeğe hiç bağlanmaz.
- `fork` olayları her zaman yazılır (W49): ağacın iskeleti, exec etmeyen process'leri (alt kabuklar) ağaca bağlar. `pid` doğan process, `ppid` onu doğuran.
- `perf_sayfa`: CPU başına perf buffer boyutu (sayfa, 2'nin kuvveti). Büyüdükçe kayıp azalır, bellek artar.
- Başka dosya: `--ayar yol.json`.
- Yazma hatası (disk dolu, KG2): hata kaydedilir, ana döngü izlenen komutu durdurup kod 2 ile çıkar (perf buffer geri çağırmasındaki istisnalar ctypes tarafından yutulduğu için orada `sys.exit` kullanılamaz).
- Dosya yoksa, bozuksa, bilinmeyen tip ya da geçersiz sayfa sayısı varsa anlamlı bir mesajla çıkış kodu 3.
- **KG5 (`chmod 000`):** collector root çalıştığı için `open()` izin hatası vermez (root `CAP_DAC_OVERRIDE` ile izinleri atlar). Bu yüzden sahibin okuma bitini kendimiz denetleyip dosyayı reddediyoruz.

## Kayıp sayımı
- `dusen` (`end` satırında): tampon dolu olduğu için `perf_submit`'i başarısız olan olay sayısı; eBPF programı çekirdekte CPU başına sayar. **Kesin sayı budur.**
- `lost` satırları: çekirdeğin aynı kayıpları sonradan bildirmesi. Bildirim ancak bir sonraki olay yazılırken eklendiği için iz bitince eksik kalabilir (KG6: 46 000 kayıp, 0 bildirim).
- `atlanan` / `bpf`: her eBPF programının çekirdekteki `run_cnt` ve `recursion_misses` sayaçları (`/proc/self/fdinfo`).

## Durdurma

Ctrl+C ya da `kill <collector pid>` (SIGTERM) gelirse collector izlenen komuta önce SIGINT gönderir, 5 saniyede bitmezse SIGKILL. `end` satırı yine yazılır ve `"durduruldu": true` olur. (`kill -9` yakalanamaz; o durumda KG1 geçerli: dosyada son satıra kadar her şey vardır, `end` satırı olmaz.)

## Nasıl çalışır

1. `izleyici.c` derlenip çekirdeğe yüklenir (`cflags=["-fms-extensions"]`, çekirdek 7.0 için).
2. Komut `fork` edilir. Çocuk önce kullanıcı kimliğine döner, "hazırım" der ve `exec` etmeden bir boruyu (pipe) okuyarak bekler. Böylece kökün PID'i komut başlamadan bilinir, hiçbir olay kaçmaz ve collector'ın kendi hazırlık işleri (ör. `/etc/passwd` okuması) kayda girmez.
3. Kök PID `izlenen` eBPF haritasına yazılır. `sched_process_fork` her yeni çocuğu bu haritaya ekler, `sched_process_exit` çıkanı siler. Ağaç dışındaki olaylar çekirdekte elenir.
4. Çocuğa "başla" denir. Olaylar perf buffer üzerinden gelir ve her satır yazıldıktan sonra `flush` edilir (KG1).

## Çıktı biçimi (JSONL)

```json
{"type": "start", "pid": 4501, "detail": "/home/u/deneme/bin/pip install requests"}
{"ts_ns": 123, "pid": 4501, "ppid": 4500, "comm": "pip", "type": "exec", "detail": "/home/u/deneme/bin/pip"}
{"ts_ns": 456, "pid": 4501, "ppid": 4500, "comm": "pip", "type": "open", "detail": "/etc/hosts", "write": false, "ret": 3}
{"ts_ns": 789, "pid": 4501, "ppid": 4500, "comm": "pip", "type": "connect", "detail": "151.101.0.223:443"}
{"ts_ns": 800, "pid": 4530, "ppid": 4501, "comm": "pip", "type": "fork", "detail": ""}
{"type": "lost", "detail": 12}
{"type": "end", "pid": 4501, "detail": 0, "lost": 12, "sure_s": 4.21, "durduruldu": false, "dusen": 12, "atlanan": 0, "bpf": {...}}
```

## Sınırlar (bilerek)

- `openat` `raw_syscalls` ile yakalanır (çekirdek 7.0'daki `sys_enter_openat` sorunu için bkz. [docs/ortam.md](../docs/ortam.md)); `ret` alanı dönüş değeridir (<0 ise açma başarısız). Çağrı numaraları x86_64'e göredir.
- `openat2`, `creat` gibi diğer dosya çağrıları ve UNIX soketleri yok.
- Durdurmada yalnızca kök komuta sinyal gönderilir; onun çocuklarını kök kendisi sonlandırır (pip böyle yapar).

## İlk deneme (09.11, VM)

`sudo python3 collector/collector.py -o pip.jsonl -- ~/deneme/bin/pip install --no-cache-dir requests`

| exec | open | connect | kayıp | çıkış kodu |
|---|---|---|---|---|
| 9 | 657 | 20 | 0 | 0 |

Bulunan hata: ilk `open` satırları (`/etc/nsswitch.conf`, `/etc/passwd`, `/proc/sys/kernel/ngroups_max`) pip'e değil, çocuğun `exec` öncesi kimlik değiştirmesine aitti. Kök çok erken izlemeye alınıyordu. Düzeltme: iki borulu el sıkışma (yukarıda 2. adım).

## İkinci deneme (09.11, düzeltmeden sonra)

| exec | open | connect | kayıp | çıkış kodu |
|---|---|---|---|---|
| 9 | 466 | 20 | 0 | 0 |

İlk olay artık `exec /home/vboxuser/deneme/bin/pip`. Gözlemler:

1. **pip başka programlar çalıştırıyor:** `pip → lsb_release → getopt, cut, tr`. pip, PyPI'ye gönderdiği User-Agent için işletim sistemi bilgisini `lsb_release` ile topluyor.
2. **Bağlantılar:** önce `127.0.0.53:53` (systemd-resolved, DNS), sonra `151.101.x.x:443` (PyPI'nin CDN'i, HTTPS).
3. **Olaylar dosyaya zaman sırasıyla gelmiyor:** `cut` (pid 12768) dosyada `tr`'den (12769) önce, ama `ts_ns`'si daha büyük. Perf buffer her CPU için ayrı; farklı CPU'lardaki olaylar karışık sırayla okunur. → Ağaç ve pano olayları `ts_ns`'ye göre sıralamalı.
4. **exec etmeyen process'ler var:** `cut` ve `tr`'nin ebeveyni 12766 için exec satırı yok; `lsb_release` kabuk betiğinin fork ettiği bir alt kabuk. → Ağaç düğümleri yalnızca exec'ten değil, her olayın pid/ppid'inden oluşturulmalı (H4).
5. **open sayısı 657 → 466:** farkın yalnızca 3'ü düzeltmeden. Geri kalanı büyük ihtimalle ilk çalıştırmada oluşan `.pyc` önbelleği. → M1/M2'de her tekrar temiz bir venv ile yapılmalı.

Durum: **v1 (W47):** ayar dosyası, Ctrl+C/SIGTERM'de komutu durdurma, `end` satırında süre. VM'de deneme bekleniyor.
