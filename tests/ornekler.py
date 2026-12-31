"""pactl JSON çıktısının biçimini taklit eden örnek veriler."""

URUN = "600/700 Series Chipset On-Package HD Audio"


def dugum(ad, aciklama, kart=None, port=None, ses=(50, 50), sessiz=False, **ozellikler):
    kanallar = ["front-left", "front-right"] if len(ses) == 2 else ["mono"]
    p = {k.replace("__", "."): v for k, v in ozellikler.items()}
    if kart is not None:
        p["device.id"] = str(kart)
    d = {
        "index": 1, "name": ad, "description": aciklama, "mute": sessiz,
        "volume": {k: {"value_percent": f"{v}%"} for k, v in zip(kanallar, ses)},
        "properties": p, "ports": [], "active_port": None,
    }
    if port:
        pad, tur, durum, grup = port
        d["ports"] = [{"name": pad, "description": pad, "type": tur,
                       "availability": durum, "availability_group": grup}]
        d["active_port"] = pad
    return d


def kart(no, profiller=None, etkin="", **ozellikler):
    return {"index": no, "name": f"kart{no}", "active_profile": etkin,
            "profiles": profiller or {},
            "properties": {k.replace("__", "."): v for k, v in ozellikler.items()}}


def profil(cikis, giris, oncelik=1, uygun=True):
    return {"description": "", "sinks": cikis, "sources": giris,
            "priority": oncelik, "available": uygun}


PCI = {"device__bus": "pci", "device__product__name": URUN}

HOPARLOR = dugum("hop", URUN + " Speaker", 44, ("[Out] Speaker", "Speaker", "availability unknown", ""), **PCI)
HDMI_BOS = dugum("hdmi", URUN + " HDMI", 44, ("[Out] HDMI1", "HDMI", "not available", "HDMI"), **PCI)
JAK_KULAKLIK = dugum("jak", URUN + " Headphones", 44, ("[Out] Headphones", "Headphones", "available", "Headphone"), **PCI)
DAHILI_MIK = dugum("mik1", URUN + " Digital Microphone", 44, ("[In] Mic1", "Mic", "availability unknown", ""), **PCI)
JAK_MIK = dugum("mik2", "Havit Headphone", 44, ("[In] Mic2", "Mic", "available", "Mic"), **PCI)
JAK_MIK_BOS = dugum("mik2", "Havit Headphone", 44, ("[In] Mic2", "Mic", "not available", "Mic"), **PCI)
MONITOR = dugum("hop.monitor", "Monitor of x", 44, device__class="monitor")

BT_PROFIL = {"off": profil(0, 0), "a2dp-sink": profil(1, 0, 16),
             "headset-head-unit-cvsd": profil(1, 1, 2), "headset-head-unit": profil(1, 1, 3)}
BT_KART = kart(90, BT_PROFIL, "a2dp-sink", device__api="bluez5", device__form_factor="headphone",
               api__bluez5__address="AA:BB:CC:DD:EE:01")
BT_CIKIS = dugum("bluez_output.AA_BB_CC_DD_EE_01.1", "JBL Tune 530BT", 90,
                 ("headphone-output", "Headphones", "available", ""), device__api="bluez5")
# WirePlumber'ın sanal mikrofonu: kart numarası yok, yalnızca adında adres var
BT_MIK = dugum("bluez_input.AA:BB:CC:DD:EE:01", "JBL Tune 530BT", ses=(80,))


def dokum(cikislar=(), girisler=(), kartlar=()):
    return {"sinks": list(cikislar), "sources": list(girisler), "cards": list(kartlar)}


def akis(no, uyg, hedef=1, cikis=True, ses=(100, 100), sessiz=False, **ozellikler):
    """Bir uygulamanın ses akışı (sink_input ya da source_output)."""
    d = dugum("", "", ses=ses, sessiz=sessiz, **ozellikler)
    return {"index": no, "sink" if cikis else "source": hedef, "mute": sessiz, "volume": d["volume"],
            "properties": {"application.name": uyg, **d["properties"]}}


def uygulama_dokumu(calan=(), dinleyen=(), cikislar=(), girisler=()):
    return {**dokum(cikislar, girisler), "sink_inputs": list(calan), "source_outputs": list(dinleyen)}
