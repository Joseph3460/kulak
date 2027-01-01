"""Kullanıcı ayarlarını ~/.config/kulak/ayarlar.json içinde saklar."""

import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

from .ekolayzer import EkAyar
from .gurultu import GurultuAyar
from .profiller import Profil
from .ses_degistirici import KENDI


def varsayilan_yol():
    if sys.platform == "win32":
        return Path(os.environ["APPDATA"]) / "Kulak" / "ayarlar.json"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kulak" / "ayarlar.json"


def _ek(a):
    return EkAyar(bool(a["acik"]), str(a["hazir"]), a["kazanclar"], a.get("efektler", {})).dogrula()


def _gurultu(a):
    return GurultuAyar(bool(a["acik"]), a["seviye"], a.get("ses", KENDI), a.get("efektler", {})).dogrula()


def _profil(a):
    return Profil(a["cikis"], a["giris"], {c: [int(ses), int(denge)] for c, (ses, denge) in a["sesler"].items()},
                  _hepsi(a["ekolayzer"], _ek), _hepsi(a["gurultu"], _gurultu))


def _hepsi(kayit, cevir):
    sonuc = {}
    for ad, a in (kayit.items() if isinstance(kayit, dict) else ()):
        try:
            sonuc[ad] = cevir(a)
        except (KeyError, TypeError, ValueError, AttributeError):
            pass  # bozuk kaydı atla, kalanlar çalışsın
    return sonuc


class Ayarlar:
    def __init__(self, yol=None):
        self.yol = Path(yol or varsayilan_yol())
        try:
            self._veri = json.loads(self.yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._veri = {}
        if not isinstance(self._veri, dict):
            self._veri = {}

    def ekolayzer(self) -> dict[str, EkAyar]:
        return _hepsi(self._veri.get("ekolayzer"), _ek)

    def gurultu(self) -> dict[str, GurultuAyar]:
        return _hepsi(self._veri.get("gurultu"), _gurultu)

    def profiller(self) -> dict[str, Profil]:
        return _hepsi(self._veri.get("profiller"), _profil)

    def sohbet(self) -> dict[str, bool]:
        return _hepsi(self._veri.get("sohbet"), bool)

    def sohbet_kaydet(self, secim):
        self._veri["sohbet"] = dict(secim)
        self.kaydet()

    def tuslar(self) -> dict[str, str]:
        t = self._veri.get("tuslar")
        return dict(t) if isinstance(t, dict) else {}

    def panel(self) -> tuple[int, bool]:
        """Ses panelinin düzeyi ve sesi kulaklığa da verip vermediği."""
        try:
            guc, bana = self._veri["panel"]
            return max(1, min(100, int(guc))), bool(bana)
        except (KeyError, TypeError, ValueError):
            return 60, True

    def yaz(self, ad, deger):
        self._veri[ad] = deger
        self.kaydet()

    def bayrak(self, ad) -> bool:
        return self._veri.get(ad) is True

    def bayrak_koy(self, ad):
        self._veri[ad] = True
        self.kaydet()

    def kaydet(self, **bolumler):
        """Bölümler: ekolayzer, gurultu, profiller (ad -> ayar nesnesi)."""
        for bolum, icerik in bolumler.items():
            self._veri[bolum] = {ad: asdict(a) for ad, a in icerik.items()}
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        gecici = self.yol.with_suffix(".tmp")
        gecici.write_text(json.dumps(self._veri, ensure_ascii=False, indent=2), encoding="utf-8")
        gecici.replace(self.yol)  # yarım yazılmış dosya kalmasın
