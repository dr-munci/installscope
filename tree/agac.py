#!/usr/bin/env python3
"""installscope ağaç kurucu: collector'ın JSONL çıktısından process ağacı.

Kök, kurulum komutudur (JSONL'nin "start" satırındaki pid). Her olay, onu
üreten process'in düğümüne bağlanır. Çıktı:
  - ekrana ağaç (savunmada ve videoda göstermek için),
  - panonun okuyacağı tek bir JSON dosyası (-o).

Kullanım:
    python3 tree/agac.py pip.jsonl                 # yalnızca ekrana ağaç
    python3 tree/agac.py pip.jsonl -o pip_agac.json
"""
import argparse
import json
import sys

OLAY_TIPLERI = ("exec", "open", "connect", "fork")


def jsonl_oku(yol):
    """JSONL'yi satır satır okur; bozuk satırları atlar ve sayar (KG1).

    Neden: collector kill -9 ile öldürülürse son satır yarım kalabilir.
    Ağaç kurucu bu yüzden bütün dosyayı reddetmez; bozuk satırı atlar ve
    kaç satır atladığını söyler.
    """
    kayitlar, bozuk = [], 0
    with open(yol, encoding="utf-8") as f:
        for satir in f:
            satir = satir.strip()
            if not satir:
                continue
            try:
                kayitlar.append(json.loads(satir))
            except json.JSONDecodeError:
                bozuk += 1
    return kayitlar, bozuk


def yeni_dugum(pid, ppid):
    """Boş bir ağaç düğümü."""
    return {
        "pid": pid, "ppid": ppid, "ad": None, "program": None,
        "cocuklar": [], "orphan": False, "yeniden_ebeveyn": False,
        "sayilar": {t: 0 for t in OLAY_TIPLERI},
        "dosyalar": set(), "baglantilar": set(),
        "ilk_ts": None, "son_ts": None,
    }


def dugumlere_bagla(olaylar):
    """Her olayı pid'ine göre bir düğüme bağlar; düğümleri sözlük olarak döndürür.

    Ebeveyn bilgisini iki yerden alıyoruz:
      - fork olayı: "pid X, ppid Y tarafından doğdu" (exec etmeyenler için şart),
      - her olaydaki ppid: çekirdekten okunan real_parent.
    Bir düğümün ebeveyni ilk görülen ppid'dir. Sonradan farklı bir ppid gelirse
    process "yeniden ebeveynlenmiştir": ebeveyni ölünce çekirdek onu init'e ya
    da bir subreaper'a (ör. systemd --user) bağlar. Ağaçtaki yerini değiştirmiyor,
    yalnızca işaretliyoruz.
    Sınır: aynı PID'in kısa sürede yeniden kullanılması ayırt edilmez
    (bir kurulum birkaç saniye sürdüğü için pratikte görülmedi).
    """
    dugumler = {}
    for o in olaylar:
        pid, ppid = o["pid"], o["ppid"]
        d = dugumler.get(pid)
        if d is None:
            d = dugumler[pid] = yeni_dugum(pid, ppid)
        elif ppid != d["ppid"]:
            d["yeniden_ebeveyn"] = True

        tip = o["type"]
        d["sayilar"][tip] += 1
        if d["ilk_ts"] is None:
            d["ilk_ts"] = o["ts_ns"]
        d["son_ts"] = o["ts_ns"]
        # fork'ta comm ebeveynin adıdır; fork edilen çocuk, exec edene kadar
        # ebeveyninin kopyası olduğu için bu ad ona da aittir. exec sonrası
        # ad değişir; en son görüleni tutuyoruz.
        d["ad"] = o["comm"]
        if tip == "exec":
            d["program"] = o["detail"]
        elif tip == "open":
            d["dosyalar"].add(o["detail"])
        elif tip == "connect":
            d["baglantilar"].add(o["detail"])
    return dugumler


def agaci_kur(dugumler, kok):
    """Düğümleri ebeveyn-çocuk bağlarıyla birleştirir ve orphan'ları işaretler.

    Orphan: ebeveyni ağaçta olmayan, kök dışındaki düğüm. Bu, ebeveynin
    hiçbir olayının (fork dahil) gelmediği anlamına gelir; ör. perf buffer'da
    olay kaybı. Orphan'ları gizlemiyoruz: köke bağlayıp işaretliyoruz.
    Thread düğümleri: fork tracepoint'i thread oluşturmada da tetiklenir ama
    thread'in olayları process'in pid'iyle (tgid) gelir. Bu yüzden yalnızca
    fork olayı olan, çocuğu da olmayan düğümler thread'dir; onları atıyoruz.
    Bilinen sınır: fork edilip hiçbir şey yapmadan (exec, dosya, bağlantı,
    çocuk olmadan) biten gerçek bir process de atılır. Böyle bir process
    gözlemlediğimiz hiçbir iz bırakmadığı için bunu kabul ediyoruz.
    """
    for pid, d in dugumler.items():
        if pid != kok and d["ppid"] in dugumler:
            dugumler[d["ppid"]]["cocuklar"].append(pid)

    def bos_mu(d):
        return sum(d["sayilar"].values()) == d["sayilar"]["fork"] and not d["cocuklar"]

    for pid in [p for p, d in dugumler.items() if p != kok and bos_mu(d)]:
        ebeveyn = dugumler.get(dugumler[pid]["ppid"])
        if ebeveyn:
            ebeveyn["cocuklar"].remove(pid)
        del dugumler[pid]

    for pid, d in dugumler.items():
        if pid != kok and d["ppid"] not in dugumler:
            d["orphan"] = True
            dugumler[kok]["cocuklar"].append(pid)

    for d in dugumler.values():
        d["cocuklar"].sort(key=lambda p: dugumler[p]["ilk_ts"] or 0)


def derinlik(dugumler, pid, seviye=0):
    """Kökten en derin yaprağa kaç kuşak var (kök = 1)."""
    cocuklar = dugumler[pid]["cocuklar"]
    if not cocuklar:
        return seviye + 1
    return max(derinlik(dugumler, c, seviye + 1) for c in cocuklar)


def kur(yol):
    """JSONL dosyasından ağacı ve özeti kurar; panoya gidecek sözlüğü döndürür."""
    kayitlar, bozuk = jsonl_oku(yol)
    bas = next((k for k in kayitlar if k.get("type") == "start"), None)
    if bas is None:
        sys.exit(f"HATA: {yol} içinde 'start' satırı yok; collector çıktısı değil mi?")
    son = next((k for k in kayitlar if k.get("type") == "end"), {})
    kok = bas["pid"]

    # Olaylar per-CPU perf buffer'dan karışık sırayla gelir (H2: cut/tr);
    # ağaç ve zaman çizelgesi için çekirdek zaman damgasına göre sıralıyoruz.
    olaylar = sorted((k for k in kayitlar if k.get("type") in OLAY_TIPLERI),
                     key=lambda k: k["ts_ns"])
    dugumler = dugumlere_bagla(olaylar)
    if kok not in dugumler:  # kök hiçbir olay üretmeden bittiyse
        dugumler[kok] = yeni_dugum(kok, None)
    agaci_kur(dugumler, kok)

    t0 = olaylar[0]["ts_ns"] if olaylar else 0
    # Kayıp: collector'ın çekirdek sayacı ('end' satırındaki "dusen") kesindir;
    # eski kayıtlarda yoksa "lost" bildirimlerinin toplamını kullanırız.
    kayip_bildirim = sum(k.get("detail", 0) for k in kayitlar if k.get("type") == "lost")
    kayip = son.get("dusen", kayip_bildirim)
    tum_dosyalar = set().union(*(d["dosyalar"] for d in dugumler.values()))
    tum_baglantilar = set().union(*(d["baglantilar"] for d in dugumler.values()))

    sonuc = {
        "kok": kok,
        "komut": bas.get("detail"),
        "cikis_kodu": son.get("detail"),
        "sure_s": son.get("sure_s"),
        "kayip": kayip,
        "bozuk_satir": bozuk,
        "yarim_kayit": not son,  # 'end' yoksa collector yarıda kesilmiş (KG1)
        "ozet": {
            "process": len(dugumler),
            "derinlik": derinlik(dugumler, kok),
            "dosya": len(tum_dosyalar),
            "baglanti": len(tum_baglantilar),
            "orphan": sum(d["orphan"] for d in dugumler.values()),
            "olay": {t: sum(d["sayilar"][t] for d in dugumler.values()) for t in OLAY_TIPLERI},
        },
        "dugumler": {},
        "olaylar": [],
    }
    for pid, d in dugumler.items():
        sonuc["dugumler"][str(pid)] = {
            **{k: d[k] for k in ("pid", "ppid", "ad", "program", "cocuklar",
                                  "orphan", "yeniden_ebeveyn", "sayilar")},
            "dosya_sayisi": len(d["dosyalar"]),
            "baglantilar": sorted(d["baglantilar"]),
            "ilk_ms": round((d["ilk_ts"] - t0) / 1e6, 3) if d["ilk_ts"] else None,
            "son_ms": round((d["son_ts"] - t0) / 1e6, 3) if d["son_ts"] else None,
        }
    for o in olaylar:
        e = {"ms": round((o["ts_ns"] - t0) / 1e6, 3), "pid": o["pid"],
             "type": o["type"], "detail": o["detail"]}
        for alan in ("write", "ret"):
            if alan in o:
                e[alan] = o[alan]
        sonuc["olaylar"].append(e)
    return sonuc


def yazdir(sonuc):
    """Ağacı terminale çizer: her satır bir process ve onun olay sayıları."""
    dug = sonuc["dugumler"]

    def satir(d):
        s = d["sayilar"]
        etiket = d["ad"] or "?"
        parcalar = [f"{etiket} [{d['pid']}]"]
        if d["program"]:
            parcalar.append(d["program"])
        sayi = ", ".join(f"{s[t]} {t}" for t in ("open", "connect") if s[t])
        if sayi:
            parcalar.append(f"({sayi})")
        if d["orphan"]:
            parcalar.append("⚠ ORPHAN")
        if d["yeniden_ebeveyn"]:
            parcalar.append("↻ yeniden ebeveynlendi")
        return "  ".join(parcalar)

    def ciz(pid, onek, son_mu, kok_mu):
        d = dug[str(pid)]
        if kok_mu:
            print(satir(d))
            yeni_onek = ""
        else:
            print(onek + ("└─ " if son_mu else "├─ ") + satir(d))
            yeni_onek = onek + ("   " if son_mu else "│  ")
        for i, c in enumerate(d["cocuklar"]):
            ciz(c, yeni_onek, i == len(d["cocuklar"]) - 1, False)

    print(f"Komut: {sonuc['komut']}")
    ciz(sonuc["kok"], "", True, True)
    o = sonuc["ozet"]
    print(f"\nÖzet: {o['process']} process, derinlik {o['derinlik']}, "
          f"{o['dosya']} farklı dosya, {o['baglanti']} farklı bağlantı, "
          f"{o['orphan']} orphan, kayıp olay {sonuc['kayip']}")
    if sonuc["bozuk_satir"]:
        print(f"UYARI: {sonuc['bozuk_satir']} bozuk satır atlandı (collector yarıda kesilmiş olabilir).")
    if sonuc["yarim_kayit"]:
        print("UYARI: 'end' satırı yok; kayıt yarım (collector durdurulmuş olabilir).")


def main():
    ap = argparse.ArgumentParser(description="JSONL'den process ağacı")
    ap.add_argument("jsonl")
    ap.add_argument("-o", "--cikti", help="panonun okuyacağı JSON dosyası")
    a = ap.parse_args()
    sonuc = kur(a.jsonl)
    yazdir(sonuc)
    if a.cikti:
        with open(a.cikti, "w", encoding="utf-8") as f:
            json.dump(sonuc, f, ensure_ascii=False)
        print(f"\nJSON yazıldı: {a.cikti}")


if __name__ == "__main__":
    main()
