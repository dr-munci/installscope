# tree/

collector'ın JSONL çıktısından **process ağacını** kurar (projenin bükümü). Kök, kurulum komutudur; her olay onu üreten process'in düğümüne bağlanır.

```bash
python3 tree/agac.py pip.jsonl                    # ağacı ekrana çiz
python3 tree/agac.py pip.jsonl -o pip_agac.json   # panonun okuyacağı JSON
python3 -m unittest tree/test_agac.py -v          # testler (eBPF gerekmez)
```

Örnek çıktı (`tree/ornekler/ornek.jsonl`, H2'deki pip denemesinin düzeni):
```
pip [100]  /v/bin/pip  (2 open, 1 connect)
├─ lsb_release [101]  /usr/bin/lsb_release
│  ├─ getopt [102]  /usr/bin/getopt
│  └─ lsb_release [103]
│     ├─ cut [104]  /usr/bin/cut  (1 open)  ↻ yeniden ebeveynlendi
│     └─ tr [105]  /usr/bin/tr
└─ gizemli [200]  /usr/bin/gizemli  ⚠ ORPHAN
```

## Kurallar

| Durum | Ne yapılıyor | Neden |
|---|---|---|
| Olaylar karışık sırada | `ts_ns`'ye göre sıralanır | perf buffer CPU başına ayrı; H2'de `cut`/`tr` sırası ters gelmişti |
| exec etmeyen process (alt kabuk) | `fork` olayıyla ağaca girer; adı ebeveyninin adı | fork edilen çocuk, exec edene kadar ebeveyninin kopyası |
| Thread | Atılır (yalnızca `fork` olayı var, çocuğu yok) | thread'in olayları process'in pid'iyle (tgid) gelir |
| Ebeveyni ağaçta yok | `orphan: true`, köke bağlanır, gizlenmez | ebeveynin olayları kaybolmuş olabilir (perf buffer) |
| ppid sonradan değişti | `yeniden_ebeveyn: true`, yeri değişmez | ebeveyn ölünce çekirdek çocuğu init'e ya da bir subreaper'a bağlar |
| Bozuk/yarım son satır | Atlanır, sayılır, uyarı verilir (KG1) | collector `kill -9` ile ölmüş olabilir |
| `end` satırı yok | `yarim_kayit: true` | kayıt yarıda kesilmiş |

**Bilinen sınırlar:** aynı PID'in kısa sürede yeniden kullanılması ayırt edilmez; fork edilip hiçbir iz bırakmadan biten bir process, thread sanılıp atılır.

## JSON çıktısı (panoya giden)
- `kok`, `komut`, `cikis_kodu`, `sure_s`, `kayip`, `bozuk_satir`, `yarim_kayit`
- `ozet`: process sayısı, ağaç derinliği, farklı dosya ve bağlantı sayısı, orphan sayısı, tip başına olay sayısı
- `dugumler`: pid → ad, program, ebeveyn, çocuklar, işaretler, olay sayıları, ilk/son olay zamanı (ms)
- `olaylar`: zamana göre sıralı tüm olaylar (`ms` = ilk olaydan beri milisaniye)
