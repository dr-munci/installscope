# İlerleme ve commit takibi

Haftalar **ISO takvim haftasıdır** (Pazartesi–Pazar). Ders kuralı 5 gereği commit geçmişi en az 5 farklı haftaya yayılmalı.
Güncel durumu görmek için:

```bash
python3 tools/takip.py --ref origin/main
```

| ISO hafta | Tarih | Plan | İş | Teslim | Durum |
|---|---|---|---|---|---|
| W45 | 02.11 – 08.11 | H1 | Repo iskeleti, README (YZ beyanı), K1 önerisi | | tamam (+ VM ortamı, bcc sorunu çözüldü) |
| W46 | 09.11 – 15.11 | H1/H2 | VM'de bcc kurulumu, K1 son okuma; collector başlangıcı | **K1 · 12.11** | tamam: collector v0 VM'de çalıştı; Git iş akışı kuruldu |
| W47 | 16.11 – 22.11 | H2/H3 | Collector v1: ayar dosyası (KG5), Ctrl+C'de komutu durdurma; M1 betiğine başlangıç | | tamam: KG5 ve Ctrl+C denendi; openat hatası bulundu, düzeltildi (strace 99 = 99); M1 5+5 (yerel, ağ) |
| W48 | 23.11 – 29.11 | H3 | M1: ısınma turu, 10+10 tekrar, Welch t-testi; K2 belgesi | **K2 · 26.11** | tamam: M1 10+10 (yerel %8–12, p = 0,005); K2 teslim edildi (28.11) |
| W49 | 30.11 – 06.12 | H4 | Process ağacı (büküm), orphan işaretleme | | tamam: ağaç (13 process, 0 orphan); 5. hafta ✓; pano v0.5 öne çekildi |
| W50 | 07.12 – 13.12 | H5 | Pano v0.5, video, ara rapor, `v0.5` etiketi | **K3 · 10.12** | |
| W51 | 14.12 – 20.12 | H6 | M2 (npm/pip/apt), strace ve /proc kanıtı | | tamam (30.11, öne çekildi): M2 5'er tekrar; strace 0 fark; /proc 12/12 |
| W52 | 21.12 – 27.12 | H7 | M3, kırılma testleri (KG1, KG4, KG5) | | tamam (04.12, öne çekildi): KG1–KG6; sessiz kayıp bulundu ve düzeltildi |
| W53 | 28.12 – 03.01 | H8 | Final rapor, savunma hazırlığı | K4–K5 (tarih?) | final rapor ve savunma notları yazıldı (04.12) |

## Alt ajanlar (`.claude/agents/`)

| Ajan | Hafta | Görev |
|---|---|---|
| `collector-gelistirici` | W46–W47 | bcc collector, JSONL |
| `olcum-yurutucu` | W48, W51–W52 | M1–M3 betikleri, strace ve /proc kanıtı |
| `agac-kurucu` | W49 | Process ağacı (büküm) |
| `pano-gelistirici` | W50 | `dashboard/index.html` |
| `rapor-yazari` | W50, W53 (+ her hafta YZ beyanı) | Ara rapor, video senaryosu, final rapor |
| `kirilma-testcisi` | W52 | KG1–KG6 |
| `savunma-denetcisi` | her commit öncesi | Açıklanabilirlik denetimi, savunma soruları |
| `takvim-takipcisi` | her hafta | Commit ve teslim takibi |

Alt ajanlar ve Claude `main`'e commit atmaz. Claude çalışma dalına push eder; öğrenci VM'de okuyup çalıştırdıktan sonra kendi adıyla `main`'e commit'ler (bkz. CLAUDE.md "Git iş akışı").
