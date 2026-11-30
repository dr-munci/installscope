"""M2 ve İS kanıtı betiklerinin ortak parçası: üç paket yöneticisi için
"temiz başlangıç durumunu hazırla, kurulum komutunu ver" işi.

Her yönetici benzer büyüklükte, yaygın bir paket kurar:
  pip  → requests  (Python HTTP kütüphanesi, 4 bağımlılık)
  npm  → express   (Node.js web çatısı, ~60 bağımlılık)
  apt  → cowsay    (sistem paketi; dpkg, bakımcı betikleri ve tetikleyiciler)
Neden bu üçü: CLAUDE.md'deki M2 sorusu "npm, pip ve apt bir kurulumda sisteme
ne kadar dokunuyor?" Üçü de ağdan indirir ve dosya yazar; farkları process
ağacının şeklinde ve dokundukları dosya sayısında görünür.
"""
import os
import shutil
import subprocess

from m1_maliyet import kullanici_olarak, temiz_venv

PAKET = {"pip": "requests", "npm": "express", "apt": "cowsay"}


def mevcut_mu(yonetici):
    """Yönetici VM'de kurulu mu? (npm varsayılan olarak kurulu gelmez.)"""
    if yonetici == "pip":
        return True  # venv ile her seferinde yeniden kuruluyor
    return shutil.which({"npm": "npm", "apt": "apt-get"}[yonetici]) is not None


def hazirla(yonetici, dizin):
    """Temiz başlangıç durumunu kurar; (komut, root_mu) döndürür.

    Her tekrarda aynı başlangıç: paket kurulu değil, yöneticinin önbelleği boş.
    Böylece her kurulum indirme dahil işin tamamını yapar ve tekrarlar
    birbiriyle karşılaştırılabilir.
    """
    if yonetici == "pip":
        pip = temiz_venv(dizin)
        return [pip, "install", "--no-cache-dir", "--disable-pip-version-check", "-q", PAKET["pip"]], False

    if yonetici == "npm":
        proje = os.path.join(dizin, "npm_proje")
        shutil.rmtree(proje, ignore_errors=True)
        kullanici_olarak(["mkdir", "-p", proje], check=True)
        kullanici_olarak(["npm", "cache", "clean", "--force"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return ["npm", "install", "--prefix", proje, "--no-audit", "--no-fund",
                "--loglevel=error", PAKET["npm"]], False

    if yonetici == "apt":
        # Paketi ve artık bağımlılıklarını kaldır, indirilmiş .deb önbelleğini sil
        sessiz = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        os.environ["DEBIAN_FRONTEND"] = "noninteractive"  # soru sormasın
        subprocess.run(["apt-get", "remove", "--purge", "-y", PAKET["apt"]], **sessiz)
        subprocess.run(["apt-get", "autoremove", "--purge", "-y"], **sessiz)
        subprocess.run(["apt-get", "clean"], **sessiz)
        return ["apt-get", "install", "-y", "-q", PAKET["apt"]], True

    raise ValueError(f"bilinmeyen yönetici: {yonetici}")
