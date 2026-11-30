#!/usr/bin/env python3
"""İS kanıtı 2: ağaçtaki ebeveynleri /proc/<pid>/status'taki PPid ile doğrular.

Collector bir kurulumu izlerken bu betik /proc'u sık aralıklarla tarar ve yeni
gördüğü her process için /proc/<pid>/status dosyasından PPid ve Name alanlarını
okur. Kurulum bitince ağaç kurulur ve her düğümün ebeveyni, /proc'un o process
için söylediği PPid ile karşılaştırılır.

Neden bağımsız bir kanıt: eBPF ebeveyni çekirdek içinden (task->real_parent)
okuyor; /proc ise çekirdeğin aynı bilgiyi kullanıcı alanına sunduğu dosya
sistemi. İki farklı yoldan aynı cevap gelmeli.

Sınır: /proc yalnızca o anda yaşayan process'leri gösterir. Birkaç milisaniye
yaşayan process'ler (ör. cut, tr) taramalar arasında doğup ölebilir; bunlar
"görülmedi" sayılır. Tam kapsam zaten eBPF'in /proc taramasına üstünlüğüdür.

Kullanım (VM'de):
    sudo python3 bench/is_proc.py pip      # ya da npm, apt
"""
import argparse
import os
import subprocess
import sys
import time

BURASI = os.path.dirname(os.path.abspath(__file__))
DEPO = os.path.dirname(BURASI)
sys.path.insert(0, BURASI)
sys.path.insert(0, os.path.join(DEPO, "collector"))
sys.path.insert(0, os.path.join(DEPO, "tree"))
import agac  # noqa: E402
from m1_maliyet import COLLECTOR, calisma_dizini, sahibi_yap  # noqa: E402
from yoneticiler import hazirla, mevcut_mu  # noqa: E402


def status_oku(pid):
    """/proc/<pid>/status'tan (PPid, Name) okur; process bittiyse None."""
    try:
        with open(f"/proc/{pid}/status", encoding="utf-8", errors="replace") as f:
            alanlar = dict(satir.split(":", 1) for satir in f if ":" in satir)
        return int(alanlar["PPid"].strip()), alanlar["Name"].strip()
    except (FileNotFoundError, ProcessLookupError, KeyError, ValueError):
        return None


def proc_tara(gorulen, onceden):
    """/proc'taki yeni pid'lerin PPid'ini ilk görüldükleri anda kaydeder.

    Neden yalnızca ilk görüş: ebeveyn ölünce çekirdek çocuğu init'e ya da bir
    subreaper'a bağlar; sonraki okumalarda PPid değişebilir. Ağaç kurucu da
    ilk görülen ebeveyni esas alıyor, karşılaştırma tutarlı olsun.
    """
    for ad in os.listdir("/proc"):
        if not ad.isdigit():
            continue
        pid = int(ad)
        if pid in gorulen or pid in onceden:
            continue
        bilgi = status_oku(pid)
        if bilgi:
            gorulen[pid] = bilgi


def main():
    ap = argparse.ArgumentParser(description="Ağacı /proc PPid ile doğrula")
    ap.add_argument("hedef", choices=["pip", "npm", "apt"])
    ap.add_argument("--aralik-ms", type=float, default=2.0, help="/proc tarama aralığı")
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("root gerekir: sudo ile çalıştırın.")
    if not mevcut_mu(a.hedef):
        sys.exit(f"{a.hedef} kurulu değil.")

    dizin = calisma_dizini()
    komut, root = hazirla(a.hedef, dizin)
    jsonl = os.path.join(dizin, f"proc_{a.hedef}.jsonl")
    onceden = {int(p) for p in os.listdir("/proc") if p.isdigit()}  # kurulumdan önce var olanlar
    gorulen = {}
    arg = [sys.executable, COLLECTOR, "-o", jsonl] + (["--root"] if root else []) + ["--"] + komut
    collector = subprocess.Popen(arg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tarama = 0
    while collector.poll() is None:
        proc_tara(gorulen, onceden)
        tarama += 1
        time.sleep(a.aralik_ms / 1000)

    s = agac.kur(jsonl)
    dug = s["dugumler"]
    eslesen, farkli, gorulmeyen = [], [], []
    for p, d in dug.items():
        pid = int(p)
        if pid == s["kok"]:
            continue  # kökün ebeveyni collector'dır, ağaçta yok
        if pid not in gorulen:
            gorulmeyen.append(d)
            continue
        ppid_proc, ad = gorulen[pid]
        (eslesen if ppid_proc == d["ppid"] else farkli).append((d, ppid_proc, ad))

    toplam = len(dug) - 1
    gorulen_sayi = len(eslesen) + len(farkli)
    rapor = [f"Hedef: `{' '.join(komut)}`",
             f"/proc taraması: {tarama} tur, ~{a.aralik_ms} ms aralıkla",
             f"Ağaçta kök dışında {toplam} process; /proc'ta yakalanan {gorulen_sayi}, "
             f"kısa ömürlü olduğu için yakalanamayan {len(gorulmeyen)}",
             f"**PPid eşleşmesi: {len(eslesen)} / {gorulen_sayi}**"]
    if farkli:
        rapor.append("\nEşleşmeyenler (ağaçtaki ebeveyn → /proc PPid):")
        rapor += [f"- {d['ad']} [{d['pid']}]: {d['ppid']} → {pp}" for d, pp, _ in farkli]
    if gorulmeyen:
        adlar = sorted({d["ad"] or "?" for d in gorulmeyen})
        rapor.append(f"\nYakalanamayan kısa ömürlü process'ler: {', '.join(adlar)}")
    metin = "\n".join(rapor)
    print(metin)

    cikti = os.path.join(DEPO, "bench", "sonuclar", f"is_proc_{a.hedef}_{time.strftime('%Y%m%d_%H%M')}.md")
    os.makedirs(os.path.dirname(cikti), exist_ok=True)
    with open(cikti, "w", encoding="utf-8") as f:
        f.write(metin + "\n")
    sahibi_yap(cikti)
    print(f"\nyazıldı: {cikti}")


if __name__ == "__main__":
    main()
