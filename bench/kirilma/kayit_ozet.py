#!/usr/bin/env python3
"""Bir collector kaydının kırılma testleri açısından özetini yazar.

Kullanım:  python3 kayit_ozet.py kayit.jsonl [beklenen_open]
Yazdıkları: satır ve bozuk satır sayısı, son satırın durumu, 'end' satırı var mı,
olay sayıları, collector'ın raporladığı kayıp ve (verilirse) beklenen yükle fark.
"""
import json
import os
import sys

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BURASI, "..", "..", "tree"))
from agac import jsonl_oku  # noqa: E402


def main():
    yol = sys.argv[1]
    beklenen = int(sys.argv[2]) if len(sys.argv) > 2 else None
    kayitlar, bozuk = jsonl_oku(yol)
    with open(yol, "rb") as f:
        ham = f.read()
    son_satir_tam = ham.endswith(b"\n")
    son = next((k for k in kayitlar if k.get("type") == "end"), None)
    say = {t: sum(1 for k in kayitlar if k.get("type") == t) for t in ("exec", "open", "connect", "fork")}
    kayip = sum(k.get("detail", 0) for k in kayitlar if k.get("type") == "lost")
    print(f"satır: {ham.count(bytes([10]))}, "
          f"geçerli JSON: {len(kayitlar)}, bozuk: {bozuk}, "
          f"son satır {'tam' if son_satir_tam else 'YARIM'}")
    print(f"'end' satırı: {'var' if son else 'YOK (collector sonuna gelemedi)'}"
          + (f" · çıkış kodu {son.get('detail')} · süre {son.get('sure_s')} s"
             f" · durduruldu {son.get('durduruldu')}" if son else ""))
    print("olaylar: " + ", ".join(f"{t} {n}" for t, n in say.items()) + f" · collector'ın raporladığı kayıp: {kayip}")
    if son and "dusen" in son:
        print(f"tampona sığmayan olay (çekirdek sayacı, kesin): {son['dusen']}")
    if son and "bpf" in son:
        print(f"çekirdekte atlanan program çalıştırması (recursion_misses): {son.get('atlanan')} · "
              + ", ".join(f"{ad}: {v['atlanan']} atlandı / {v['calisma']} çalıştı" for ad, v in son["bpf"].items()))
    if beklenen is not None:
        print(f"beklenen en az {beklenen} open (yük) → yakalanan {say['open']}, "
              f"eksik {max(0, beklenen - say['open'])}")


if __name__ == "__main__":
    main()
