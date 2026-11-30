#!/usr/bin/env python3
"""M2 – Kurulum karşılaştırması: npm, pip ve apt sisteme ne kadar dokunuyor?

Her yönetici için 5 kurulum (temiz başlangıçla) collector altında yapılır;
her kaydın ağacı kurulur ve şu büyüklükler ölçülür:
  process sayısı, ağaç derinliği, farklı dosya, yazılan farklı dosya,
  farklı bağlantı, exec/open/connect olay sayıları, süre, kayıp olay.
Yöneticiler tekrarlar içinde sırayla çalışır (pip, npm, apt, pip, ...) ki
zamana bağlı bir etki (ağ yoğunluğu gibi) tek bir yöneticiye yüklenmesin.

Kullanım (VM'de, depo kökünden):
    sudo python3 bench/m2_karsilastir.py                  # pip, npm, apt; 5'er tekrar
    sudo python3 bench/m2_karsilastir.py --yoneticiler pip,apt
"""
import argparse
import csv
import json
import os
import statistics
import subprocess
import sys
import time

BURASI = os.path.dirname(os.path.abspath(__file__))
DEPO = os.path.dirname(BURASI)
sys.path.insert(0, BURASI)
sys.path.insert(0, os.path.join(DEPO, "collector"))
sys.path.insert(0, os.path.join(DEPO, "tree"))
import agac  # noqa: E402
from m1_maliyet import COLLECTOR, calisma_dizini, sahibi_yap, ortam_yaz  # noqa: E402
from yoneticiler import PAKET, hazirla, mevcut_mu  # noqa: E402

ALANLAR = ["process", "derinlik", "dosya", "yazilan_dosya", "baglanti",
           "exec", "open", "connect", "sure_s", "kayip"]


def kayittan_olcumler(jsonl):
    """Bir collector kaydından M2 büyüklüklerini çıkarır (ağaç kurucuyu kullanarak)."""
    s = agac.kur(jsonl)
    o = s["ozet"]
    # Yazma amaçlı açılıp başarılı olan farklı dosyalar: kurulumun diske bıraktığı iz
    yazilan = {e["detail"] for e in s["olaylar"]
               if e["type"] == "open" and e.get("write") and e.get("ret", 0) >= 0}
    return {"process": o["process"], "derinlik": o["derinlik"], "dosya": o["dosya"],
            "yazilan_dosya": len(yazilan), "baglanti": o["baglanti"],
            "exec": o["olay"]["exec"], "open": o["olay"]["open"],
            "connect": o["olay"]["connect"], "sure_s": s["sure_s"], "kayip": s["kayip"],
            "cikis_kodu": s["cikis_kodu"]}


def ozet_tablosu(satirlar, yoneticiler):
    """Yönetici başına ortalama ± std tablosu (Markdown)."""
    basarili = [r for r in satirlar if r["cikis_kodu"] == 0]
    bas = "| büyüklük | " + " | ".join(f"{y} ({PAKET[y]})" for y in yoneticiler) + " |"
    cizgi = "|---|" + "---|" * len(yoneticiler)
    tablo = [bas, cizgi]
    for alan in ALANLAR:
        hucre = []
        for y in yoneticiler:
            x = [float(r[alan]) for r in basarili if r["yonetici"] == y and r[alan] is not None]
            if len(x) >= 2:
                hucre.append(f"{statistics.mean(x):.1f} ± {statistics.stdev(x):.1f}")
            elif x:
                hucre.append(f"{x[0]:.1f}")
            else:
                hucre.append("-")
        tablo.append(f"| {alan} | " + " | ".join(hucre) + " |")
    n = {y: sum(1 for r in basarili if r["yonetici"] == y) for y in yoneticiler}
    tablo.append("\nBaşarılı tekrar sayısı: " + ", ".join(f"{y} {n[y]}" for y in yoneticiler))
    return "\n".join(tablo)


def main():
    ap = argparse.ArgumentParser(description="M2: pip, npm, apt karşılaştırması")
    ap.add_argument("--tekrar", type=int, default=5)
    ap.add_argument("--yoneticiler", default="pip,npm,apt")
    ap.add_argument("--cikti-dizin", default=os.path.join(DEPO, "bench", "sonuclar"))
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("M2 root ister (eBPF ve apt): sudo ile çalıştırın.")

    yoneticiler = [y.strip() for y in a.yoneticiler.split(",")]
    eksik = [y for y in yoneticiler if not mevcut_mu(y)]
    if eksik:
        sys.exit(f"Kurulu değil: {', '.join(eksik)}. npm için: sudo apt install -y npm")

    dizin = calisma_dizini()
    os.makedirs(a.cikti_dizin, exist_ok=True)
    sahibi_yap(a.cikti_dizin)
    kok = os.path.join(a.cikti_dizin, f"m2_{time.strftime('%Y%m%d_%H%M')}")
    a.paket, a.kaynak, a.isinma = ",".join(PAKET[y] for y in yoneticiler), "ag", 0
    a.ayar = os.path.join(DEPO, "collector", "ayar.json")
    ortam_yaz(kok + "_ortam.txt", a)

    satirlar = []
    for i in range(1, a.tekrar + 1):
        for y in yoneticiler:
            komut, root = hazirla(y, dizin)
            jsonl = os.path.join(dizin, f"m2_{y}_{i}.jsonl")
            arg = [sys.executable, COLLECTOR, "-o", jsonl] + (["--root"] if root else []) + ["--"] + komut
            s = subprocess.run(arg, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            try:
                r = kayittan_olcumler(jsonl)
            except (OSError, SystemExit, KeyError) as e:
                print(f"[{y} {i}] kayıt okunamadı: {e}\n{s.stderr[-400:]}")
                continue
            r.update({"yonetici": y, "paket": PAKET[y], "tekrar": i})
            satirlar.append(r)
            print(f"[{y:3} {i}/{a.tekrar}] {r['sure_s']} s  process={r['process']} derinlik={r['derinlik']} "
                  f"dosya={r['dosya']} yazılan={r['yazilan_dosya']} bağlantı={r['baglanti']} "
                  f"kayıp={r['kayip']}" + (f"  ÇIKIŞ KODU {r['cikis_kodu']}" if r["cikis_kodu"] else ""))
            # Her yöneticinin bir örnek kaydını sakla (pano ve rapor için)
            if i == 1:
                ornek = os.path.join(a.cikti_dizin, f"m2_ornek_{y}.jsonl")
                with open(jsonl, encoding="utf-8") as kaynak, open(ornek, "w", encoding="utf-8") as hedef:
                    hedef.write(kaynak.read())
                sahibi_yap(ornek)

    with open(kok + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["yonetici", "paket", "tekrar", "cikis_kodu"] + ALANLAR)
        w.writeheader()
        w.writerows(satirlar)
    sahibi_yap(kok + ".csv")
    tablo = ozet_tablosu(satirlar, yoneticiler)
    with open(kok + "_ozet.md", "w", encoding="utf-8") as f:
        f.write(tablo + "\n")
    sahibi_yap(kok + "_ozet.md")
    print("\n" + tablo + f"\n\nsonuçlar: {kok}.csv")


if __name__ == "__main__":
    main()
