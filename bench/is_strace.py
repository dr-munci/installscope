#!/usr/bin/env python3
"""İS kanıtı 1: eBPF sayımlarını strace ile AYNI çalıştırmada karşılaştırır.

Kurulum komutu strace altında çalıştırılır ve strace'in kendisi collector
altında başlatılır:
    collector ──► strace -f ──► pip install ...
Böylece iki araç aynı process'lerin aynı sistem çağrılarını görür. Karşılaştırma
strace'in izlediği alt ağaç (strace'in çocuğu ve torunları) üzerinden yapılır;
strace process'inin kendi olayları sayılmaz.

Karşılaştırılan sayılar:
  execve  : başarılı execve (eBPF sched_process_exec yalnızca başarılıları görür)
  openat  : tüm openat çağrıları (başarısızlar dahil; ikisinde de)
  connect : AF_INET/AF_INET6 connect çağrıları (collector UNIX soketlerini almaz)

Kullanım (VM'de):
    sudo python3 bench/is_strace.py pip      # ya da npm, apt, python
"""
import argparse
import os
import re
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

PYTHON_KOMUTU = ["python3", "-c", "import json, email.parser, http.client"]


def strace_say(yol):
    """strace -f çıktısından execve/openat/connect sayılarını çıkarır.

    strace -f, aynı anda çalışan process'lerin çağrılarını bölebilir:
      123  openat(AT_FDCWD, "/etc/hosts", O_RDONLY <unfinished ...>
      123  <... openat resumed>) = 3
    Her çağrıyı bir kez saymak için:
      - openat ve connect: argümanların olduğu satırı sayıyoruz ("openat(" içerir;
        "resumed" satırında argüman yoktur),
      - execve: yalnızca sonucu 0 olanlar; sonuç ya tam satırda ya da
        "execve resumed" satırında görünür.
    """
    say = {"exec": 0, "open": 0, "connect": 0}
    sonuc_sifir = re.compile(r"= 0(\s|$)")
    with open(yol, encoding="utf-8", errors="replace") as f:
        for satir in f:
            if "execve(" in satir and "<unfinished" not in satir and sonuc_sifir.search(satir):
                say["exec"] += 1
            elif "execve resumed" in satir and sonuc_sifir.search(satir):
                say["exec"] += 1
            elif "openat(" in satir:
                say["open"] += 1
            elif "connect(" in satir and "AF_INET" in satir:
                say["connect"] += 1
    return say


def ebpf_say(jsonl):
    """Collector kaydında strace'in izlediği alt ağacın olaylarını sayar."""
    s = agac.kur(jsonl)
    dug = s["dugumler"]
    izlenen = set()
    def topla(pid):
        izlenen.add(pid)
        for c in dug[str(pid)]["cocuklar"]:
            topla(c)
    for c in dug[str(s["kok"])]["cocuklar"]:   # kök = strace; çocukları = izlenen komut
        topla(c)
    say = {"exec": 0, "open": 0, "connect": 0}
    for o in s["olaylar"]:
        if o["pid"] in izlenen and o["type"] in say:
            say[o["type"]] += 1
    return say, len(izlenen), s["kayip"]


def main():
    ap = argparse.ArgumentParser(description="strace ile eBPF'i aynı çalıştırmada karşılaştır")
    ap.add_argument("hedef", choices=["pip", "npm", "apt", "python"])
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("root gerekir: sudo ile çalıştırın.")
    if a.hedef != "python" and not mevcut_mu(a.hedef):
        sys.exit(f"{a.hedef} kurulu değil.")

    dizin = calisma_dizini()
    if a.hedef == "python":
        komut, root = PYTHON_KOMUTU, False
    else:
        komut, root = hazirla(a.hedef, dizin)
    st = os.path.join(dizin, f"strace_{a.hedef}.txt")
    jsonl = os.path.join(dizin, f"strace_{a.hedef}.jsonl")
    # -qq: "attached/exited" gibi bilgi satırlarını yazma
    sarili = ["strace", "-f", "-qq", "-e", "trace=execve,openat,connect", "-o", st, "--"] + komut
    arg = [sys.executable, COLLECTOR, "-o", jsonl] + (["--root"] if root else []) + ["--"] + sarili
    t = time.monotonic()
    subprocess.run(arg, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sure = time.monotonic() - t

    s_say = strace_say(st)
    e_say, n_process, kayip = ebpf_say(jsonl)
    print(f"Hedef: {' '.join(komut)}   ({sure:.1f} s, strace altında; {n_process} process; kayıp olay {kayip})\n")
    print(f"{'olay':8} {'strace':>8} {'eBPF':>8} {'fark':>6}")
    satirlar = []
    for tip, ad in (("exec", "execve"), ("open", "openat"), ("connect", "connect")):
        fark = e_say[tip] - s_say[tip]
        print(f"{ad:8} {s_say[tip]:>8} {e_say[tip]:>8} {fark:>+6}")
        satirlar.append(f"| {ad} | {s_say[tip]} | {e_say[tip]} | {fark:+d} |")

    cikti = os.path.join(DEPO, "bench", "sonuclar", f"is_strace_{a.hedef}_{time.strftime('%Y%m%d_%H%M')}.md")
    os.makedirs(os.path.dirname(cikti), exist_ok=True)
    with open(cikti, "w", encoding="utf-8") as f:
        f.write(f"Hedef: `{' '.join(komut)}` (strace altında, {n_process} process, kayıp {kayip})\n\n"
                "| olay | strace | eBPF | fark |\n|---|---|---|---|\n" + "\n".join(satirlar) + "\n")
    sahibi_yap(cikti)
    print(f"\nyazıldı: {cikti}")


if __name__ == "__main__":
    main()
