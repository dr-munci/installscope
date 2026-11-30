# K3 Video Senaryosu (en fazla 3 dakika)

**Çekilen video:** https://youtu.be/0Bc8aOPbpl8

**Amaç:** Seviye 1'in çalıştığını göstermek: bir kurulumu canlı izle, ağacını çiz, panoda incele.

## Kolay yol: tek komutluk demo (`tools/demo.sh`)

Betik her adımdan önce ekrana kısa bir açıklama yazar ve bekler. Sesli anlatım yapmasan da videoda ne olduğu okunur.

1. **Hazırlık** (kayda girmez): terminali aç, yazı boyutunu büyüt (Ctrl + Shift + +), `cd ~/installscope && git pull`.
2. **Kaydı başlat:** VirtualBox penceresini tam ekran yap, Windows'ta **Win + Alt + R**. Sesli anlatım istersen mikrofon için **Win + Alt + M**.
3. **Tek komut:**
   ```bash
   bash tools/demo.sh
   ```
   Şifre sorarsa gir. Betik sırayla şunları yapar:
   - **1/4** pip kurulumunu izler (~15 s, eBPF derlemesi dahil),
   - **2/4** ağacı çizer,
   - **3/4** strace doğrulamasını ve M1 sonucunu gösterir,
   - **4/4** panoyu veriyle birlikte Firefox'ta açar.
4. **Panoda (~60–80 s):** pano altta bir açıklama şeridiyle açılır. Her 6–8 saniyede bir **→ (sağ ok)** tuşuna bas (8 adım). Şerit açıklamayı yazar ve gerekeni kendisi yapar: alt ağacı seçer, ayrıntıya kaydırır, filtreyi kapatıp açar. İstersen 3. adımda fareyle pip satırındaki yeşil ● noktanın üstüne gel (DNS ve PyPI bağlantısı). Yanlışlıkla ilerlersen **←** ile geri dön.

   | Adım | Şeritte yazan | Pano ne yapar |
   |---|---|---|
   | 1 | komut ve özet sayılar (kaybolan olay 0) | kartları vurgular |
   | 2 | solda ağaç, sağda zaman çizelgesi | ağacı vurgular |
   | 3 | mavi = dosya açma, yeşil = bağlantı | çizelgeyi vurgular (fareyle gezinebilirsin) |
   | 4 | lsb_release seçildi: ◆ fork → ▲ exec → dosyalar | alt ağaca yakınlaşır |
   | 5 | alt kabuklar exec etmiyor, fork sayesinde görünüyor | ağacı vurgular |
   | 6 | üstü çizili = başarısız açma (ret -2) | ayrıntı listesine kayar |
   | 7 | open filtresi kapandı | mavi çizgiler kaybolur |
   | 8 | sonuç: kaç program, kaç dosya, kaç adres (kayıttan) | filtreyi geri açar |
5. **Kaydı durdur:** **Win + Alt + R**. Video `Videolar\Yakalamalar` klasöründe.

Toplam yaklaşık 2–2,5 dakika.

## Sesli anlatım yaparsan söyleyebileceklerin

| Bölüm | Söyle |
|---|---|
| Başlangıç | "Projem bir paket kurulumunun sistemde ne yaptığını eBPF ile izliyor ve olayları process ağacıyla birleştiriyor." |
| 1/4 | "Collector komutu kendisi başlatıyor; eBPF programı çekirdekte derlenip yalnızca bu kurulumun ağacını izliyor." |
| 2/4 | "pip 12 başka program çalıştırıyor. `lsb_release` bir kabuk betiği; her komut ikamesi bir fork, alt kabuklar bu yüzden görünüyor. Orphan 0." |
| 3/4 | "Aracımı strace ile doğruladım, aynı sayıyı veriyorlar. İzleme kurulumu %8–12 yavaşlatıyor, p = 0,005." |
| Pano | "Bir process seçince çizelge onun alt ağacına daralıyor. Önce DNS sonra PyPI. Üstü çizili olanlar başarısız açmalar." |
| Kapanış | "Sırada npm/pip/apt karşılaştırması ve kırılma testleri var." |

## Elle yol (betik yerine)
Aynı adımlar tek tek: `sudo python3 collector/collector.py -o demo.jsonl -- ~/demo_venv/bin/pip install --no-cache-dir -q requests`, ardından `python3 tree/agac.py demo.jsonl -o demo_agac.json`, ardından `python3 tools/pano_gom.py demo_agac.json dashboard/demo.html && firefox dashboard/demo.html`.

## İpuçları
- Önce kayıt almadan `bash tools/demo.sh` ile bir kez prova et.
- 3 dakikayı geçersen panoda daha az şey göster; ağaç terminalde de görünüyor.
- Video dosyasını teslim etmeden önce bir kez izle: yazılar okunuyor mu, ses var mı?
