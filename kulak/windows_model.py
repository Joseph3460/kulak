"""Windows'un verdiği ham cihaz ve oturum bilgisini ortak modele çevirir."""

import re
from dataclasses import dataclass
from pathlib import PureWindowsPath

from .cozumleyici import SIRA, Cihaz, Durum, Tur, Uygulama, _denge

# Windows'taki EndpointFormFactor değerleri
HOPARLOR, KULAKLIK, KULAKLIK_MIK, AHIZE, EKRAN = 1, 3, 5, 6, 9


@dataclass
class HamCihaz:
    kimlik: str
    ad: str  # "Kulaklık (JBL Tune 530BT)"
    aciklama: str  # "Kulaklık"
    urun: str  # "JBL Tune 530BT"
    bicim: int
    veriyolu: str
    kap: str | None  # aynı fiziksel aygıtın uçlarında ortak kimlik
    sesler: list[int]
    sessiz: bool
    varsayilan: bool
    cikis: bool


@dataclass
class HamOturum:
    no: int
    yol: str
    ad: str
    ses: int
    sessiz: bool
    cihaz: str
    cikis: bool
    aktif: bool = True
    pid: int = 0


_KULAKLIK_ADI = re.compile(r"head(set|phone)|earphone|earbud|kulakl[ıi]k", re.I)
_DAHILI_MIK = re.compile(r"array|dizi|internal|dahili", re.I)
_BT_EKI = re.compile(r" (Stereo|Hands-Free( AG)?( Audio)?)$")
_DAHILI_YOL = ("HDAUDIO", "INTELAUDIO", "SOUNDWIRE", "SWD", "PCI", "ACP", "AMDAUDIO")


def _kap(h):
    """Anakarta gömülü aygıtların hepsi aynı boş kimliği taşır, eşleştirmede işe yaramaz."""
    return None if not h.kap or h.kap.startswith("{00000000-0000-0000-") else h.kap.upper()


def _yol(h):
    y = h.veriyolu.upper()
    return ("Bluetooth" if y.startswith("BTH") else "USB" if y.startswith("USB")
            else "Dahili" if y.startswith(_DAHILI_YOL) else "Sanal")


def _cihaz(h, kulaklik_kaplari):
    yol, ortak = _yol(h), _kap(h) in kulaklik_kaplari
    if h.cikis:
        if h.bicim == EKRAN:
            tur, yol = Tur.EKRAN, "HDMI"
        elif ortak or h.bicim in (KULAKLIK, KULAKLIK_MIK, AHIZE) or _KULAKLIK_ADI.search(h.ad):
            tur = Tur.KULAKLIK
        else:
            tur = Tur.HOPARLOR if h.bicim == HOPARLOR else Tur.DIGER_CIKIS
    elif ortak or h.bicim in (KULAKLIK_MIK, AHIZE):
        tur = Tur.KULAKLIK_MIKROFONU
    elif _DAHILI_MIK.search(h.aciklama):
        tur = Tur.DAHILI_MIKROFON
    else:
        tur = Tur.HARICI_MIKROFON
    if yol == "Dahili" and tur not in (Tur.HOPARLOR, Tur.DAHILI_MIKROFON):
        yol = "Kablolu"

    if yol in ("Bluetooth", "USB"):
        etiket = _BT_EKI.sub("", re.sub(r"^\d+- ", "", h.urun)) or h.ad
    elif yol == "Sanal":
        etiket = h.ad
    else:
        etiket = "Kablolu kulaklık" if tur is Tur.KULAKLIK else tur.value
    return Cihaz(ad=h.kimlik, etiket=etiket, tur=tur, cikis=h.cikis, baglanti=yol, ses=max(h.sesler, default=0),
                 denge=_denge(h.sesler), kanal_sayisi=len(h.sesler), sessiz=h.sessiz, varsayilan=h.varsayilan, kap=_kap(h))


def kanal_degerleri(n, degerler):
    """Tek ses ya da (sol, sağ) çiftini cihazın bütün kanallarına dağıtır."""
    sol, sag = degerler[0], degerler[-1]
    # 5.1 ve 7.1'de üçüncü ve dördüncü kanal orta ve bastır, dengeye katılmaz
    return [max(sol, sag) if n >= 6 and i in (2, 3) else (sol, sag)[i % 2] for i in range(n)]


def _uygulamalar(oturumlar):
    sonuc = {}
    # Uygulama taşınınca eski cihazda susmuş oturumu kalır; o an çalanın cihazı gösterilir
    for o in sorted(oturumlar, key=lambda o: not o.aktif):
        etiket = o.ad or PureWindowsPath(o.yol).stem or "Bilinmeyen uygulama"
        if etiket.islower():
            etiket = etiket.capitalize()
        anahtar = f"{o.yol.lower()}|{etiket}"
        u = sonuc.get(anahtar)
        if u:
            u.akislar = sorted([*u.akislar, o.no])
            u.ses = max(u.ses, o.ses)
            u.sessiz = u.sessiz and o.sessiz
        else:
            sonuc[anahtar] = Uygulama(anahtar, etiket, o.yol, o.cikis, [o.no], o.ses, o.sessiz, o.cihaz)
    return sorted(sonuc.values(), key=lambda u: u.etiket.casefold())


def durum_kur(cihazlar, oturumlar):
    # Hem çıkışı hem mikrofonu olan USB ya da Bluetooth aygıt mikrofonlu kulaklıktır
    kaplar = [{_kap(h) for h in cihazlar if h.cikis is yon and _yol(h) in ("USB", "Bluetooth")} for yon in (True, False)]
    ortak = (kaplar[0] & kaplar[1]) - {None}
    ham = {h.kimlik: h for h in cihazlar}
    hepsi = sorted((_cihaz(h, ortak) for h in cihazlar), key=lambda c: SIRA.index(c.tur))
    durum = Durum([c for c in hepsi if c.cikis], [c for c in hepsi if not c.cikis],
                  _uygulamalar([o for o in oturumlar if o.cikis]), _uygulamalar([o for o in oturumlar if not o.cikis]))
    for liste in (durum.cikislar, durum.girisler):
        etiketler = [c.etiket for c in liste]
        for c in liste:
            if etiketler.count(c.etiket) > 1:
                c.etiket = ham[c.ad].ad
    # Eski Windows'ta aynı kulaklığın müzik ve arama çıkışı ayrıdır; mikrofon müzik çıkışına bağlanır
    for c in sorted(durum.cikislar, key=lambda c: ham[c.ad].bicim != KULAKLIK):
        g = next((g for g in durum.girisler if not g.es and _kap(ham[g.ad]) in ortak
                  and _kap(ham[g.ad]) == _kap(ham[c.ad])), None)
        if g:
            c.es, g.es = g.ad, c.ad
    return durum
