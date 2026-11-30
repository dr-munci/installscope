#!/usr/bin/env python3
"""Ağaç JSON'unu panonun içine gömer: tek başına açılan bir HTML üretir.

Neden: tarayıcı, file:// ile açılan bir sayfanın yandaki dosyaları kendiliğinden
okumasına güvenlik gereği izin vermez. Bu yüzden normalde JSON'u "Dosya seç" ile
yüklüyoruz. Demo videosu ve paylaşım için veriyi sayfanın içine bir <script>
olarak koyuyoruz; sayfa açılınca doğrudan yüklenir.

Kullanım:
    python3 tools/pano_gom.py demo_agac.json dashboard/demo.html
    python3 tools/pano_gom.py --rehber demo_agac.json dashboard/demo.html   # açıklama şeridiyle (video)
"""
import json
import os
import sys


def main():
    argumanlar = sys.argv[1:]
    rehber = "--rehber" in argumanlar
    argumanlar = [a for a in argumanlar if a != "--rehber"]
    if len(argumanlar) != 2:
        sys.exit("kullanım: python3 tools/pano_gom.py [--rehber] <agac.json> <cikti.html>")
    json_yolu, cikti = argumanlar
    depo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(depo, "dashboard", "index.html"), encoding="utf-8") as f:
        sayfa = f.read()
    with open(json_yolu, encoding="utf-8") as f:
        veri = json.load(f)
    # "</" dizisi bir dosya adında geçerse <script> etiketini erkenden kapatmasın
    gomulu = json.dumps(veri, ensure_ascii=False).replace("</", "<\\/")
    etiket = f"<script>window.GOMULU_VERI = {gomulu};"
    etiket += " window.REHBER = true;" if rehber else ""
    etiket += "</script>\n"
    sayfa = sayfa.replace("<script>\n\"use strict\";", etiket + "<script>\n\"use strict\";", 1)
    with open(cikti, "w", encoding="utf-8") as f:
        f.write(sayfa)
    print(f"yazıldı: {cikti} ({len(sayfa) // 1024} KB)")


if __name__ == "__main__":
    main()
