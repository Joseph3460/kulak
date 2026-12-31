"""pactl'in JSON çıktısını sade bir cihaz modeline çevirir."""

import re
from dataclasses import dataclass, field
from enum import Enum


class Tur(Enum):
    KULAKLIK = "Kulaklık"
    HOPARLOR = "Hoparlör"
    EKRAN = "Ekran sesi"
    DIGER_CIKIS = "Ses çıkışı"
    KULAKLIK_MIKROFONU = "Kulaklık mikrofonu"
    DAHILI_MIKROFON = "Dahili mikrofon"
    HARICI_MIKROFON = "Mikrofon"


SIRA = list(Tur)


@dataclass
class Cihaz:
    ad: str
    etiket: str
    tur: Tur
    cikis: bool
    baglanti: str
    ses: int
    denge: int | None  # -100 sol, 100 sağ; stereo değilse None
    kanal_sayisi: int
    sessiz: bool
    varsayilan: bool
    kart_no: str | None = None
    kart_adi: str | None = None
    es: str | None = None  # aynı kulaklığın diğer yarısının adı
    mikrofon_profili: str | None = None  # kapalı mikrofonu açacak kart profili
    muzik_profili: str | None = None  # arama modundan çıkaracak kart profili
    pil: int | None = None  # yüzde
    kap: str | None = None  # Windows: aygıtın bütün parçalarında ortak kimlik


@dataclass
class Uygulama:
    """Ses çalan ya da mikrofonu dinleyen bir program (birden çok akışı olabilir)."""

    anahtar: str
    etiket: str
    simge: str
    cikis: bool
    akislar: list[int]
    ses: int
    sessiz: bool
    hedef: str | None  # kullandığı cihazın adı


@dataclass
class Durum:
    cikislar: list[Cihaz] = field(default_factory=list)
    girisler: list[Cihaz] = field(default_factory=list)
    calanlar: list[Uygulama] = field(default_factory=list)
    dinleyenler: list[Uygulama] = field(default_factory=list)
    filtreler: dict[str, str] = field(default_factory=dict)  # cihaz adı -> ekolayzer düğüm numarası
    mikrofon_filtreleri: dict[str, str] = field(default_factory=dict)


def denge_uygula(ses, denge):
    """Toplam ses ve dengeden (sol, sağ) yüzdelerini hesaplar."""
    sol = ses * min(100, 100 - denge) / 100
    sag = ses * min(100, 100 + denge) / 100
    return round(sol), round(sag)


def _sesler(d):
    return [int(k["value_percent"].strip().rstrip("%")) for k in d.get("volume", {}).values()]


def _denge(sesler):
    if len(sesler) != 2:
        return None
    sol, sag = sesler
    if sol == sag:
        return 0
    return round((sag / sol - 1) * 100) if sol > sag else round((1 - sol / sag) * 100)


def _etkin_port(d):
    portlar = d.get("ports") or []
    return next((p for p in portlar if p["name"] == d.get("active_port")),
                portlar[0] if portlar else None)


_ADRES = re.compile(r"(?:[0-9A-F]{2}[:_]){5}[0-9A-F]{2}", re.I)


def _adres(metin):
    m = _ADRES.search(metin or "")
    return m.group().replace("_", ":").upper() if m else None


def _kart_bul(d, kartlar):
    no = d.get("properties", {}).get("device.id")
    for k in kartlar:
        if no is not None and str(k["index"]) == no:
            return k
    adres = _adres(d["name"])
    for k in kartlar:
        kart_adresi = k.get("properties", {}).get("api.bluez5.address") or k["name"]
        if adres and _adres(kart_adresi) == adres:
            return k
    return None


def _baglanti(d, kart, port_grubu):
    o = {**(kart or {}).get("properties", {}), **d.get("properties", {})}
    if o.get("device.api") == "bluez5" or d["name"].startswith("bluez_"):
        return "Bluetooth"
    if o.get("device.bus") == "usb":
        return "USB"
    if o.get("device.bus") == "pci":
        return "Kablolu" if port_grubu else "Dahili"
    return "Sanal"


_KULAKLIK_ADI = re.compile(r"head(set|phone)|earphone|earbud|kulakl[ıi]k", re.I)


def _kulaklik_mi(d, kart, port):
    o = {**(kart or {}).get("properties", {}), **d.get("properties", {})}
    if o.get("device.form_factor") in ("headset", "headphone", "hands-free", "earbud"):
        return True
    if port and port.get("type") in ("Headphones", "Headset", "Earpiece"):
        return True
    return bool(_KULAKLIK_ADI.search(o.get("device.product.name", "") + d["description"]))


def _cihaz(d, cikis, kart, varsayilan, usb_cift):
    port = _etkin_port(d)
    port_turu = port.get("type") if port else ""
    baglanti = _baglanti(d, kart, port.get("availability_group") if port else "")

    if cikis:
        if port_turu == "HDMI":
            tur, baglanti = Tur.EKRAN, "HDMI"
        elif port_turu == "Speaker":
            tur = Tur.HOPARLOR
        elif usb_cift or _kulaklik_mi(d, kart, port):
            tur = Tur.KULAKLIK
        else:
            tur = Tur.DIGER_CIKIS
    elif baglanti == "Dahili":
        tur = Tur.DAHILI_MIKROFON
    elif baglanti in ("Kablolu", "Bluetooth") or usb_cift or (baglanti == "USB" and _kulaklik_mi(d, kart, port)):
        tur = Tur.KULAKLIK_MIKROFONU
    else:
        tur = Tur.HARICI_MIKROFON

    etiket = d["description"]
    urun = d.get("properties", {}).get("device.product.name")
    if urun and etiket.startswith(urun):  # kullanıcı özel ad vermemiş
        if baglanti in ("Dahili", "Kablolu", "HDMI"):
            etiket = "Kablolu kulaklık" if tur is Tur.KULAKLIK else tur.value
        else:
            etiket = urun

    sesler = _sesler(d)
    return Cihaz(ad=d["name"], etiket=etiket, tur=tur, cikis=cikis, baglanti=baglanti,
                 ses=max(sesler, default=0), denge=_denge(sesler), kanal_sayisi=len(sesler),
                 sessiz=bool(d.get("mute")), varsayilan=d["name"] == varsayilan,
                 kart_no=str(kart["index"]) if kart else None,
                 kart_adi=kart["name"] if kart else None)


def _kullanilabilir(d):
    if d["name"].startswith((FILTRE, MIK_FILTRE, YANKI)) or d["name"].endswith(".monitor") or d.get("properties", {}).get("device.class") == "monitor":
        return False
    port = _etkin_port(d)
    return not port or port.get("availability") != "not available"


def _en_iyi_profil(kart, uygun_mu):
    adaylar = [(p.get("priority", 0), ad) for ad, p in kart.get("profiles", {}).items()
               if p.get("available") and ad not in ("off", "pro-audio") and uygun_mu(p)]
    return max(adaylar)[1] if adaylar else None


# Bu uygulamanın kendi test ve dinleme süreçleri
_KENDI = re.compile(r"^(parec|paplay|pw-loopback|(in|out)put\.pw-loopback.*|kulak_(eq|ge).*)$")
FILTRE = "kulak_eq."
MIK_FILTRE = "kulak_ge."
YANKI = "kulak_yanki."
_ALSA_ADI = re.compile(r"^ALSA plug-in \[(.+)\]$")


def _uygulamalar(akislar, cihazlar, cikis):
    adlar = {str(c["index"]): c["name"] for c in cihazlar}
    sonuc = {}
    for a in akislar:
        o = a.get("properties", {})
        ad = o.get("application.name") or ""
        ikili = o.get("application.process.binary") or ""
        if ad.startswith("WEBRTC") and ikili:  # Discord sesini bu adla açar
            ad = ikili
        hedef = adlar.get(str(a.get("sink" if cikis else "source")))
        if hedef:
            hedef = hedef.removeprefix(FILTRE) if cikis else hedef.removeprefix(MIK_FILTRE).removeprefix(YANKI)  # filtreden geçse de asıl cihazı göster
        if any(_KENDI.match(x) for x in (ad, ikili, o.get("node.name") or "")) or o.get("media.role") == "event":
            continue
        if not cikis and (hedef or "").endswith(".monitor"):  # mikrofonu değil, çalan sesi kaydediyor
            continue
        alsa = _ALSA_ADI.match(ad)
        etiket = (alsa.group(1) if alsa else ad) or ikili or "Bilinmeyen uygulama"
        if etiket.islower():
            etiket = etiket.capitalize()
        kimlik = o.get("pipewire.access.portal.app_id") or ""
        ses, sessiz = max(_sesler(a), default=0), bool(a.get("mute"))
        anahtar = f"{kimlik}|{etiket}"
        u = sonuc.get(anahtar)
        if u:
            u.akislar.append(a["index"])
            u.ses = max(u.ses, ses)
            u.sessiz = u.sessiz and sessiz
        else:
            sonuc[anahtar] = Uygulama(anahtar, etiket, o.get("application.icon_name") or kimlik or ikili,
                                      cikis, [a["index"]], ses, sessiz, hedef)
    return sorted(sonuc.values(), key=lambda u: u.etiket.casefold())


def _filtre_nolari(cihazlar, on_ek):
    return {d["name"].removeprefix(on_ek): d["properties"]["object.id"] for d in cihazlar
            if d["name"].startswith(on_ek) and not d["name"].endswith(".monitor")
            and "object.id" in d.get("properties", {})}


def coz(dokum, bilgi):
    kartlar = dokum.get("cards", [])
    cikis_d = [d for d in dokum.get("sinks", []) if _kullanilabilir(d)]
    giris_d = [d for d in dokum.get("sources", []) if _kullanilabilir(d)]

    def kart_no(d):
        k = _kart_bul(d, kartlar)
        return k["index"] if k else None

    ortak = ({kart_no(d) for d in cikis_d} & {kart_no(d) for d in giris_d}) - {None}

    def cevir(liste, cikis, varsayilan):
        sonuc = []
        for d in liste:
            kart = _kart_bul(d, kartlar)
            usb_cift = bool(kart and kart["index"] in ortak and _baglanti(d, kart, "") == "USB")
            sonuc.append(_cihaz(d, cikis, kart, varsayilan, usb_cift))
        return sorted(sonuc, key=lambda c: SIRA.index(c.tur))

    durum = Durum(cevir(cikis_d, True, bilgi.get("default_sink_name")),
                  cevir(giris_d, False, bilgi.get("default_source_name")),
                  _uygulamalar(dokum.get("sink_inputs", []), dokum.get("sinks", []), True),
                  _uygulamalar(dokum.get("source_outputs", []), dokum.get("sources", []), False),
                  _filtre_nolari(dokum.get("sinks", []), FILTRE),
                  _filtre_nolari(dokum.get("sources", []), MIK_FILTRE))

    for c in durum.cikislar:
        if c.tur is not Tur.KULAKLIK or c.kart_no is None:
            continue
        for g in durum.girisler:
            if g.tur is Tur.KULAKLIK_MIKROFONU and g.kart_no == c.kart_no and not g.es:
                c.es, g.es = g.ad, c.ad
                break
        if c.baglanti != "Bluetooth":
            continue
        kart = next(k for k in kartlar if str(k["index"]) == c.kart_no)
        etkin = kart.get("profiles", {}).get(kart.get("active_profile"), {})
        if etkin.get("sources"):
            c.muzik_profili = _en_iyi_profil(kart, lambda p: p["sinks"] and not p["sources"])
        elif not c.es:
            c.mikrofon_profili = _en_iyi_profil(kart, lambda p: p["sinks"] and p["sources"])
    return durum
