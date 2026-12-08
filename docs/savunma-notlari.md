# Savunma notları

Kısa, kendi cümlelerimle söyleyebileceğim cevaplar. Her cevabın arkasındaki kanıt parantez içinde.

## Proje
**eBPF nedir?** Çekirdeği değiştirmeden ve yeniden derlemeden çekirdeğin içinde küçük programlar çalıştırma mekanizması. Akış: C benzeri program → bcc/LLVM ile bayt koduna derleme → çekirdeğin doğrulayıcısı (sonsuz döngü, geçersiz bellek erişimi varsa ret) → kancaya (tracepoint) bağlama → haritalar ve perf buffer ile kullanıcı alanına aktarım. Çekirdek modülünden farkı: doğrulayıcı sayesinde sistemi çökertemez.

**Demoda ne gösteriyorsun?** `bash tools/demo.sh`: pip install requests (yeni venv, ~5 s, 13 process). Ağaçta pip → lsb_release → cut, tr ve uname; strace karşılaştırması hız için küçük bir Python komutuyla; panoda lsb_release seçilince çizelge daralıyor, yalnız connect bırakılınca önce yerel DNS sonra PyPI görünüyor. İnternet yoksa aynı kurulumun kayıtlı hâlini (`m2_ornek_pip.jsonl`) gösteriyorum.

**Ne yaptın?** Bir paket kurulumunun sistemde ne yaptığını eBPF ile çekirdekten izleyen bir araç: hangi programlar çalıştı (exec, fork), hangi dosyalar açıldı (openat), nereye bağlanıldı (connect). Olayları kökü kurulum komutu olan bir process ağacına bağlıyorum ve panoda gösteriyorum.

**Büküm nerede?** Ağaçta. Her olayın hangi process'ten ve hangi zincirden geldiği görünüyor. Örneğin apt'de `apt-get → dpkg → man-db.postinst → mandb`. Panoda bir process seçince çizelge onun alt ağacına daralıyor.

**Neden strace değil de eBPF?** strace her sistem çağrısında `ptrace` ile process'i durdurur; apt kurulumu strace altında 14 s yerine 67 s sürdü. eBPF programı çekirdekte çalışır, olayı bir halka tampona yazar ve devam eder.

## collector
**Kökün PID'ini nasıl biliyorsun?** collector komutu `fork` ediyor; çocuk kimliğini değiştirip bir borudan "başla" bekliyor. Bu arada kök PID'i eBPF haritasına yazıyorum. `exec` PID'i değiştirmediği için kök baştan belli, ilk olay da kaçmıyor.

**Neden iki boru?** İlk sürümde collector'ın çocukta `/etc/passwd` okuması (sudo kullanıcısına dönerken) kayda giriyordu. Kökü, çocuk hazırlığını bitirip "hazırım" dedikten sonra izlemeye alıyorum.

**Neden ppid'i çekirdekten okuyorsun?** Kısa ömürlü process bitince `/proc/<pid>` kaybolur. `task->real_parent->tgid` olay anında okunur. `/proc` taraması apt'de bir `dpkg`'yi kaçırdı.

**Filtreyi nerede yapıyorsun?** Çekirdekte: `izlenen` haritası `fork` ile büyüyor, `exit` ile temizleniyor. Ağaç dışındaki olaylar tampona hiç girmiyor.

**Neden `raw_syscalls`?** Çekirdek 7.0'da `sys_enter_openat` tracepoint'ine dosya adını kopyalayan yeni bir alan eklenmiş ve programımız oradan olay alamadı (strace 99, biz 0). bpftrace aynı olayları gördü, yani sorun bizdeydi. `raw_syscalls` ile girişte adresi saklıyorum, çıkışta okuyorum; çıkışta çekirdek adı okumuş olduğu için sayfa bellekte. Yan kazanç: dönüş değeri.

**`-fms-extensions` nedir?** Çekirdek 7.0'ın `fs.h` başlığında adsız gömülü bir yapı var; bu söz dizimi o bayrakla geçerli. Bayraksız yapı küçük çıkıyor ve `static_assert` patlıyor. Kontrol deneyi: bayrakla çalıştı, bayraksız aynı hata.

**Doğrulayıcı (verifier) neden reddetti?** Derleyici `open` ve `openat` dallarını birleştirip bağlam verisini değişken bir konumdan okuyordu; çekirdek bunu güvenlik nedeniyle kabul etmiyor. Yalnızca `openat` izleyerek dallanmayı kaldırdım; glibc'nin `open()`'ı da `openat` kullanıyor.

**Neden `BPF_PERCPU_ARRAY`?** eBPF yığını 512 bayt; olay kaydı ~330 bayt. Kaydı CPU başına ayrılmış bir dizide hazırlıyorum.

## Ağaç
**exec etmeyen process'i nasıl görüyorsun?** `fork` olayıyla. `lsb_release` kabuk betiğindeki her `$( … )` bir fork; alt kabuk exec etmiyor ama çocukları (`cut`, `tr`) ona bağlanıyor. fork olayı eklenmeden önce bunlar orphan görünüyordu.

**Thread'ler?** fork tracepoint'i thread oluşturmada da tetikleniyor; ama thread'in olayları process'in tgid'siyle geliyor. Yalnızca fork olayı olan, çocuğu olmayan düğümleri atıyorum (pip'te 16 fork olayı, 12 doğum).

**Orphan ile yeniden ebeveynlenme farkı?** Orphan: ebeveyni ağaçta hiç yok (olayı kaybolmuş olabilir); köke bağlayıp işaretliyorum. Yeniden ebeveynlenme: process çalışırken ebeveyni öldü ve çekirdek onu init'e ya da bir subreaper'a bağladı; yerini değiştirmiyorum, işaretliyorum.

**Neden zamana göre sıralıyorsun?** perf buffer CPU başına ayrı; olaylar kullanıcı alanına karışık sırayla geliyor (`cut` ve `tr` örneği).

## Ölçüm
**M1 sonucu ne?** pip kurulumunda maliyet küçük: bir seride %8–12 (p = 0,005), başka bir günde %1 (p = 0,91). İki seri uyuşmuyor; kapalı modun kendisi de günden güne değişti. Dürüst cevap: en fazla ~%10 ve VM gürültüsünün içinde.

**Kontrollü karşılaştırma nasıl?** Değişen tek şey izleme. Her ölçümden önce temiz venv, `drop_caches`; kapalı/açık sırası her tekrarda yer değiştiriyor; kaydedilmeyen ısınma turu; ağ gürültüsü için yerel paketler; süreye eBPF derlemesi katılmıyor.

**Neden Welch?** İki modun standart sapmaları farklı çıktı; Welch varyansların eşit olduğunu varsaymıyor. p değerini Simpson integraliyle hesapladım, tablo değerleriyle doğruladım.

**M2'de aynı paketi mi kurdun?** Hayır. Her yönetici yalnızca kendi deposunu tanıyor; bu yüzden her ekosistemde küçük ve yaygın bir paket seçtim (pip → requests, npm → express, apt → cowsay) ve koşulları sabit tuttum: temiz başlangıç, aynı VM, 5 tekrar. Farkların bir kısmı paketten gelebilir; process sayısı ve ağaç yapısı ise yöneticinin tasarımını yansıtıyor (npm her kurulumda tek process; apt her kurulumda dpkg ve tetikleyiciler).

**M2'de ne buldun?** npm tek process ama en çok yazan (830 dosya); apt 62 process, 6 kuşak, tetikleyiciler ve kurulum sonrası kancalar (gdbus, motd); pip User-Agent için `lsb_release` ve `uname` çalıştırıyor. Olay sayıları 5 tekrarda birebir aynı.

## İS kanıtı
**strace ile nasıl karşılaştırdın?** Aynı çalıştırmada: komut strace altında, strace collector altında. Fark: pip 0, apt 0 (6289 openat). strace'in bölünmüş satırlarını bir kez sayıyorum; başarısız execve ve UNIX soketlerini saymıyorum çünkü eBPF de görmüyor.

**/proc ile?** Kurulum sürerken /proc'u 2 ms aralıkla taradım, her yeni process'in ilk PPid'ini ağaçla karşılaştırdım: pip 12/12, apt 60/60.

## Kırılma testleri
**KG1 kill -9:** yakalanamaz; her satırdan sonra flush yaptığım için 1554 satırın hepsi sağlam. eBPF programları pinlenmediği için process ölünce çekirdek söküyor. İzlenen komut yetim kalıp sürüyor.

**KG2 disk dolu:** "No space left on device", çıkış 2, izlenen komut durduruluyor. Bulduğum hata: hata ilk sürümde perf buffer'ın geri çağırma fonksiyonunda `sys.exit` ile ele alınıyordu; ctypes oradaki istisnaları yutuyor, program devam ediyordu.

**KG3 MemoryMax:** max RSS 175 MB (LLVM ile derleme). 64M'de OOM killer derlemede öldürüyor; 128M yetiyor çünkü ~90 MB'ı diskten eşlenmiş dosya sayfaları, çekirdek onları geri alabiliyor.

**KG4 / KG6 kayıp:** rakip yükte olayların %94'ü düştü ve ilk sürüm "0 kayıp" dedi. İlk hipotezim (recursion koruması) `recursion_misses` ölçümüyle reddedildi. Asıl neden: çekirdek düşen olayları LOST kaydıyla ancak bir sonraki olay yazılırken bildiriyor. Düşenleri eBPF'te kendim sayınca her koşuda yakalanan + düşen = 50 052.

**KG5 chmod 000:** root dosyayı CAP_DAC_OVERRIDE ile yine de okuyabilir; collector izin bitine `os.stat` ile bakıp reddediyor, çıkış 3.

**Ağ kesintisi (Seviye 3):** `kg_ag.sh` iki durumu deniyor. (1) Ağ yok: collector ve pip, yalnızca geri döngü arayüzü olan boş bir ağ ad alanında (`unshare --net`) çalışıyor; VM'in ağına dokunulmuyor. pip DNS'i çözemiyor (8 deneme, hepsi `127.0.0.53:53`, systemd-resolved) ve 1,2 s'de 1 koduyla çıkıyor. (2) İndirme sırasında kesinti: pip bağlandıktan 1 s sonra nftables ile yalnızca benim kullanıcımın 443 trafiğine TCP RST gönderiliyor; pip pandas'ı alamayıp 2,3 s'de 1 ile çıkıyor. İki durumda collector düzgün bitiyor (0) ve pip'in kodunu `end` satırına, ağaca ve panoya yazıyor. Kural `trap` ile siliniyor; test bitince ağ açık.

**Neden eBPF ağ ad alanından etkilenmiyor?** Ad alanı yalnızca ağ yığınını ayırıyor; tracepoint'ler bütün çekirdekte geçerli.

**Savunmadaki kısa sürüm (`savunma.sh`):** Kart betikleri aynı; `HIZLI=1` yalnızca uzun koşuları atlıyor ve yükü 50 000'den 20 000 açmaya indiriyor. Her kart 1 dakikanın altında (08.12: KG3 13 s, KG4 33 s, KG6 22 s).

## Bu hafta (W50) bulunan üç hata
**1. venv izin hatası (kg_ag.sh):** `ortak.sh` geçici klasörü root olarak açıyordu; venv'i kullanıcı kuramadı, pip yoktu, komut 127 ile çıktı. Klasörü kullanıcıya verdim; venv kurulamazsa betik anlamlı hatayla duruyor. İyi yanı: o hatalı durumda bile collector 127'yi doğru kaydetti.

**2. Derleme rakip yükle yarıştı (KG4, KG6 kısa sürüm):** Kayıt 3–9 s iken toplam süre 2–4 dk'ydı; `time` çıktısında `sys` 10 dakikayı geçiyordu. Neden: `yes` döngüleri collector'dan önce başlıyordu ve eBPF'i derleyen LLVM aynı CPU'ları paylaşıyordu. Rakip yük artık `start` satırından sonra başlıyor; ölçmek istediğim derleme değil, izleme sırasındaki kayıp.

**3. nice 19'da kapanış gecikti (KG6):** Kayıt 6 s, toplam 2 dk. Yük bitince collector'ın kapanış işleri (son olayları okuma, sayaçlar, programları sökme) kalıyordu; CFS'te nice 19'un ağırlığı 15, nice 0'ınki 1024 olduğu için 8 `yes` döngüsü yanında neredeyse CPU alamıyordu. Rakip yük artık izlenen yük biter bitmez duruyor; kayıp yük sırasında oluştuğu ve çekirdekte sayıldığı için sonuç değişmiyor (22 s; 4 447 + 15 605 = 20 052).

## YZ ve Git
**YZ'yi nasıl kullandın?** Kod ve belge taslakları için. Her parçayı VM'imde çalıştırdım, ölçümleri ben aldım, hataları sonuçları okuyarak buldum (openat tutarsızlığı, sessiz kayıp). README'de beyan ettim.

**Git geçmişi?** İlk 8 commit'in yazarı Claude (ilk hafta, README'de belirtildi). 13.11'den beri her değişikliği VM'imde çalıştırdıktan sonra kendi adımla commit'liyorum; YZ desteği Co-Authored-By satırında. Commit'ler 6 farklı haftaya (W45–W50) yayıldı.
