# Savunma notları

Kısa, kendi cümlelerimle söyleyebileceğim cevaplar. Her cevabın arkasındaki kanıt parantez içinde.

## Proje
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

## YZ ve Git
**YZ'yi nasıl kullandın?** Kod ve belge taslakları için. Her parçayı VM'imde çalıştırdım, ölçümleri ben aldım, hataları sonuçları okuyarak buldum (openat tutarsızlığı, sessiz kayıp). README'de beyan ettim.

**Git geçmişi?** İlk 8 commit'in yazarı Claude (ilk hafta, README'de belirtildi). 13.11'den beri her değişikliği VM'imde çalıştırdıktan sonra kendi adımla commit'liyorum; YZ desteği Co-Authored-By satırında. Commit'ler 5 farklı haftaya (W45–W49) yayıldı.
