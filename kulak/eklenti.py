"""Kendi ses eklentimizi (eklenti.c) ilk kullanımda bilgisayarda derler."""

import hashlib
import os
import subprocess
from pathlib import Path

KAYNAK = Path(__file__).with_name("eklenti.c")
HAZIR = Path(__file__).with_name("kulak_eklenti.so")  # yalnızca tek dosyalık pakette bulunur


class DerlemeHatasi(Exception):
    pass


def veri_klasoru():
    if yerel := os.environ.get("LOCALAPPDATA"):  # Windows
        return Path(yerel) / "Kulak"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "kulak"


def eklenti_yolu(klasor=None):
    """Kaynak değişince ad da değişir, böylece eski derleme kullanılmaz."""
    ozet = hashlib.sha256(KAYNAK.read_bytes()).hexdigest()[:12]
    return (klasor or veri_klasoru()) / f"eklenti-{ozet}.so"


def hazir_mi():
    return eklenti_yolu().is_file()


def hazirla(klasor=None):
    """Eklenti yoksa derler (pakette hazır geleni kopyalar), yolunu döndürür."""
    yol = eklenti_yolu(klasor)
    if yol.is_file():
        return yol
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(f".{os.getpid()}.tmp")
    if HAZIR.is_file():
        gecici.write_bytes(HAZIR.read_bytes())
        gecici.replace(yol)
        return yol
    try:
        s = subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-fvisibility=hidden", "-Wall", "-Wextra",
                            "-o", str(gecici), str(KAYNAK), "-lrubberband", "-lm"],
                           capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise DerlemeHatasi("Efektler için gcc paketini kur.") from None
    except subprocess.TimeoutExpired:
        raise DerlemeHatasi("Efektler hazırlanamadı: derleme çok uzun sürdü.") from None
    if s.returncode:
        gecici.unlink(missing_ok=True)
        raise DerlemeHatasi("Efektler hazırlanamadı. rubberband paketi kurulu mu?")
    gecici.replace(yol)
    for desen in ("eklenti-*.so", "ses_degistirici-*.so"):  # eski sürümlerin derlemeleri
        for eski in yol.parent.glob(desen):
            if eski != yol:
                eski.unlink(missing_ok=True)
    return yol
