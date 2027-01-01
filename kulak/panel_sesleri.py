"""Ses panelinin hazır ve kullanıcının eklediği sesleri.

Hazır seslerin üçü serbest lisanslı kayıttır (sesler/KAYNAKLAR.md), kalanlar burada üretilir.
"""

import array
import math
import random
import subprocess
import sys
import wave
from functools import cache
from pathlib import Path

from .eklenti import veri_klasoru
from .panel import EN_COK_SANIYE, ORNEKLEME


class SesDosyasiHatasi(Exception):
    pass


def _uret(sure, f, tepe=0.7):
    n = int(ORNEKLEME * sure)
    v = [f(i / ORNEKLEME) for i in range(n)]
    en = max(map(abs, v)) or 1
    son = ORNEKLEME // 100  # tık sesi olmasın diye son 10 ms kısılır
    return [x / en * tepe * min(1, (n - 1 - i) / son) for i, x in enumerate(v)]


def _sin(f, t):
    return math.sin(2 * math.pi * f * t)


def _davul():
    r = random.Random(1)

    def f(t):
        x = 0
        for an, frekans in ((0, 180), (0.18, 130)):
            if t > an:
                g = t - an
                x += _sin(frekans * (1 + 0.6 * math.exp(-g * 30)), g) * math.exp(-g * 14) + 0.3 * r.uniform(-1, 1) * math.exp(-g * 40)
        if t > 0.5:
            x += 0.6 * r.uniform(-1, 1) * math.exp(-(t - 0.5) * 4)
        return x
    return _uret(1.6, f)


def _cirlak():
    return _uret(2.4, lambda t: _sin(4300, t) * max(0, _sin(28, t)) * (1 if (t % 0.8) < 0.35 else 0), 0.4)


def _dogru():
    return _uret(0.9, lambda t: _sin(988, t) * math.exp(-t * 9) + (_sin(1319, t) * math.exp(-(t - 0.12) * 5) if t > 0.12 else 0))


def _kayit(dosya):
    with wave.open(str(Path(__file__).with_name("sesler") / f"{dosya}.wav")) as w:
        return [x / 32768 for x in array.array("h", w.readframes(w.getnframes()))]


HAZIR = {"Korna": ("📣", lambda: _kayit("korna")), "Ba dum tss": ("🥁", _davul), "Alkış": ("👏", lambda: _kayit("alkis")),
         "Cırcır böceği": ("🦗", _cirlak), "Doğru": ("✅", _dogru), "Yanlış": ("❌", lambda: _kayit("yanlis"))}


def _klasor(klasor):
    return Path(klasor) if klasor else veri_klasoru() / "sesler"


def kullanici_sesleri(klasor=None):
    return sorted(p.stem for p in _klasor(klasor).glob("*.f32"))


def var_mi(ad, klasor=None):
    return ad in HAZIR or ad in kullanici_sesleri(klasor)


@cache
def _hazir(ad):
    return array.array("f", HAZIR[ad][1]())


def yukle(ad, klasor=None):
    if ad in HAZIR:
        return _hazir(ad)
    v = array.array("f")
    v.frombytes((_klasor(klasor) / f"{ad}.f32").read_bytes())
    return v


def ekle(dosya, klasor=None):
    """Ses dosyasını panelin biçimine çevirip saklar, adını döndürür. Asıl dosyaya dokunmaz."""
    dosya = Path(dosya)
    if sys.platform == "win32":
        from .qt_ses import coz
        v = coz(dosya, EN_COK_SANIYE)
    else:
        v = _ffmpeg(dosya)
    tepe = max(map(abs, v), default=0)
    if not tepe or not math.isfinite(tepe):
        raise SesDosyasiHatasi(f"{dosya.name} bir ses dosyası değil ya da sessiz.")
    v = array.array("f", (x / tepe * 0.7 for x in v))
    hedef = _klasor(klasor)
    hedef.mkdir(parents=True, exist_ok=True)
    ad = kok = dosya.stem.strip() or "Ses"
    i = 2
    while ad in HAZIR or (hedef / f"{ad}.f32").exists():
        ad, i = f"{kok} {i}", i + 1
    (hedef / f"{ad}.f32").write_bytes(v.tobytes())
    return ad


def _ffmpeg(dosya):
    try:
        s = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", f"file:{dosya}", "-t", str(EN_COK_SANIYE),
                            "-vn", "-ac", "1", "-ar", str(ORNEKLEME), "-f", "f32le", "-"],
                           capture_output=True, timeout=30)
    except FileNotFoundError:
        raise SesDosyasiHatasi("Ses eklemek için ffmpeg paketini kur.") from None
    except subprocess.TimeoutExpired:
        raise SesDosyasiHatasi("Dosya okunamadı: çok uzun sürdü.") from None
    v = array.array("f")
    if not s.returncode:
        v.frombytes(s.stdout[:len(s.stdout) // 4 * 4])
    return v


def sil(ad, klasor=None):
    if ad in kullanici_sesleri(klasor):
        (_klasor(klasor) / f"{ad}.f32").unlink(missing_ok=True)
