# K3 Video Senaryosu (en fazla 3 dakika)

**Amaç:** Seviye 1'in çalıştığını göstermek: bir kurulumu canlı izle, ağacını çiz, panoda incele.

## Hazırlık (kayıttan önce, videoya girmez)

```bash
cd ~/installscope && git pull
rm -rf ~/demo_venv && python3 -m venv ~/demo_venv      # temiz venv
sudo -v                                                # şifreyi önceden gir, videoda sorulmasın
```
- Terminal yazı boyutunu büyüt (Ctrl + Shift + +), iki pencere hazırla: solda terminal, sağda Firefox.
- Firefox'ta `dashboard/index.html`'i önceden açık tut (`firefox dashboard/index.html &`).
- **Kayıt aracı (sesli):** Ubuntu'nun kendi ekran kaydedicisi **ses almaz**. En kolayı kaydı Windows'tan almak: VirtualBox penceresini tam ekran yap, **Win + Alt + R** (Xbox Game Bar) ile kaydı başlat/durdur; mikrofonu açmak için **Win + Alt + M**. Video `Videolar\Yakalamalar` klasörüne kaydedilir.
- Sessiz kayıt yeterliyse Ubuntu içinden: **Ctrl + Shift + Alt + R** ile başlat/durdur (ya da Print Screen → kamera simgesi). Video `~/Videolar/Ekran Kayıtları` klasörüne kaydedilir; o zaman söyleyeceklerini kısa yazılar olarak terminalde `echo` ile gösterebilirsin.

## Senaryo

| Süre | Ekran | Söyleyeceğin (kısaca) |
|---|---|---|
| 0:00–0:15 | GitHub depo sayfası ya da README | "Projem bir paket kurulumunun sistemde ne yaptığını eBPF ile izliyor: hangi programlar çalıştı, hangi dosyalar açıldı, nereye bağlanıldı. Olayları process ağacıyla birleştiriyorum." |
| 0:15–0:50 | Terminal: **Komut 1** | "Collector kurulum komutunu kendisi başlatıyor ve yalnızca onun ağacını izliyor. eBPF programı çekirdekte derlenip yükleniyor." Sonda `bitti: çıkış kodu 0, kaybolan olay 0` satırını göster. |
| 0:50–1:20 | Terminal: **Komut 2** (ağaç) | "pip 12 başka program çalıştırıyor. `lsb_release` bir kabuk betiği, içindeki her komut ikamesi bir fork, alt kabuklar bu yüzden görünüyor. Orphan sayısı 0." |
| 1:20–2:20 | Firefox: panoda `demo_agac.json`'u seç | Kartları göster (process, dosya, bağlantı, **kaybolan olay 0**). Ağaçta `lsb_release`'e tıkla, çizelge daralır: "önce ◆ fork, sonra ▲ exec, sonra dosyalar." "tüm ağaç"a dön, pip şeridinde ● connect'in üstüne gel: "önce DNS, sonra PyPI'ye 443." Ayrıntıda üstü çizili bir dosyayı göster: "başarısız açma, ret -2, dosya yok." Filtreden `open`'ı kapat-aç. |
| 2:20–2:45 | Terminal: **Komut 3** (doğrulama ve ölçüm) | "Aracımı strace ile doğruladım: aynı komutta ikisi aynı sayıda openat sayıyor. İzlemenin maliyeti %8–12, 10 tekrarla p = 0,005." |
| 2:45–3:00 | Terminal ya da README | "Sırada npm/pip/apt karşılaştırması ve kırılma testleri var. Teşekkürler." |

## Komutlar (sırayla yapıştır)

**Komut 1: kurulumu izle**
```bash
sudo python3 collector/collector.py -o demo.jsonl -- ~/demo_venv/bin/pip install --no-cache-dir -q requests
```

**Komut 2: ağacı çiz**
```bash
python3 tree/agac.py demo.jsonl -o demo_agac.json
```

**Komut 3: doğrulama ve ölçüm özeti**
```bash
sudo python3 collector/collector.py -o t.jsonl -- python3 -c "import json, email.parser, http.client" 2>/dev/null; echo "collector: $(grep -c '"type": "open"' t.jsonl) openat"; strace -f -e trace=openat -o st.txt python3 -c "import json, email.parser, http.client"; echo "strace:    $(grep -c 'openat(' st.txt) openat"; tail -2 bench/sonuclar/m1_yerel_20261121_1927_ozet.txt
```

## İpuçları
- Önce kayıt almadan bir kez prova et. Komut 1 eBPF derlemesi yüzünden 5–10 saniye beklemeli; o sırada konuşmaya devam et.
- 3 dakikayı geçersen 0:50–1:20 ağaç bölümünü kısalt, ağaç panoda da görünüyor.
- Video dosyasını teslim etmeden önce bir kez izle: yazılar okunuyor mu, ses var mı?
