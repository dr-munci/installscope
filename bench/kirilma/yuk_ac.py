#!/usr/bin/env python3
"""Kırılma testleri için sabit ve bilinen bir olay yükü üretir.

Python kütüphane dizinindeki dosyaları sırayla açıp kapatır, tam N kez.
Neden: kaç openat olayı üretildiğini önceden bildiğimiz için collector'ın
kaçırdığı olayları kendi "kayıp" sayacından bağımsız olarak da hesaplayabiliriz
(beklenen N + Python'un kendi açılış dosyaları).

Kullanım:
    python3 yuk_ac.py 20000        # olabildiğince hızlı (yük testi: KG4, KG6)
    python3 yuk_ac.py 20000 20     # 20 saniyeye yayarak (KG1: ortasında öldürmek için)
"""
import glob
import sys
import time

n = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
sure = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
bekleme = sure / (n / 100) if sure else 0.0  # her 100 açmada bir bu kadar bekle
dosyalar = glob.glob("/usr/lib/python3*/*.py")[:200]  # açılabilir, gerçek dosyalar
acilan = 0
while acilan < n:
    for yol in dosyalar:
        if acilan >= n:
            break
        with open(yol, "rb"):
            pass
        acilan += 1
        if bekleme and acilan % 100 == 0:
            time.sleep(bekleme)
print(f"yuk_ac: {acilan} dosya açıldı")
