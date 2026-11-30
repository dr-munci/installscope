# dashboard/

Tek dosyalık pano: `index.html`. Vanilla JS, dış kütüphane yok, sunucu gerekmez.

```bash
python3 tree/agac.py pip.jsonl -o pip_agac.json   # 1) ağacı kur
firefox dashboard/index.html                       # 2) panoyu aç, pip_agac.json'u seç ya da sürükle
```

## Ne gösterir
- **Üstte:** komut, çıkış kodu, süre; özet kartları: process sayısı, ağaç derinliği, farklı dosya, farklı bağlantı, **orphan** ve **kaybolan olay** (KG4). Sıfırdan büyükse kırmızı.
- **Solda process ağacı (büküm):** kök kurulum komutu. ▾/▸ ile aç/kapat. Bir process'e tıklayınca zaman çizelgesi **onun alt ağacına daralır**. ⚠ orphan, ↻ çalışırken ebeveyni değişmiş.
- **Sağda zaman çizelgesi:** her process bir şerit, gri çubuk ilk ve son olayı arası. Olaylar şekil ve renkle: ▲ exec, ◆ fork (çocuğun şeridinde, doğduğu an), | open (başarısız açma soluk), ● connect. Fareyle üstüne gelince ayrıntı, satıra tıklayınca seçim.
- **Filtre:** olay tipini aç/kapat; "tüm ağaç" seçimi köke döndürür.
- **Altta ayrıntı:** seçili process'in programı, ebeveyni, olay sayıları, bağlantıları ve açtığı ilk 40 dosya (R/W, dönüş değeri).

## Tasarım kararları
- **Canvas:** pip kurulumunda 1000'den fazla `open` olayı var; her birini ayrı HTML öğesi yapmak tarayıcıyı yavaşlatırdı.
- **Veri yerelde kalır:** dosya `FileReader` ile tarayıcıda okunur, hiçbir yere gönderilmez.
- **Kaçış:** dosya yolları HTML'e eklenmeden önce kaçırılır (`<` içeren bir dosya adı sayfayı bozmasın).
- Açık/koyu tema işletim sisteminin ayarını izler.

Durum: **v0.5 (W49).** Gerçek pip kaydıyla (`tree/ornekler/pip_gercek.jsonl`) tarayıcıda denendi.
