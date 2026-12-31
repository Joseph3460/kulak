"""Kablosuz kulaklıkların pil seviyesini UPower'dan okur."""

import re
from dataclasses import dataclass

_ADRES = re.compile(r"(?:[0-9A-F]{2}[:_]){5}[0-9A-F]{2}", re.I)
_KULAKLIK_TURLERI = (17, 19)  # UPower: headset, headphones


@dataclass
class Pil:
    adres: str
    model: str
    yuzde: int
    kap: str = ""  # Windows: aygıtın bütün parçalarında ortak kimlik


def pil_bul(cihaz, piller):
    m = _ADRES.search(cihaz.ad)
    adres = m.group().replace("_", ":").upper() if m else None
    for p in piller:
        if p.kap:
            if p.kap == cihaz.kap:
                return p.yuzde
        elif (adres and p.adres.upper() == adres) or (not p.adres and p.model and p.model == cihaz.etiket):
            return p.yuzde
    return None


def piller():
    """Bağlı kulaklıkların pilleri. UPower yoksa ya da yanıt vermiyorsa boş liste."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError):
        return []
    ad = "org.freedesktop.UPower"
    try:
        yol = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        aygitlar = yol.call_sync(ad, "/org/freedesktop/UPower", ad, "EnumerateDevices",
                                 None, None, 0, 2000, None).unpack()[0]
        sonuc = []
        for a in aygitlar:
            o = yol.call_sync(ad, a, "org.freedesktop.DBus.Properties", "GetAll",
                              GLib.Variant("(s)", (f"{ad}.Device",)), None, 0, 2000, None).unpack()[0]
            if o.get("Type") in _KULAKLIK_TURLERI and o.get("IsPresent", True):
                seri = o.get("Serial", "")
                sonuc.append(Pil(seri if _ADRES.fullmatch(seri) else "", o.get("Model", ""), round(o["Percentage"])))
        return sonuc
    except (GLib.Error, KeyError):
        return []
