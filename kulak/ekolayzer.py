"""10 bantlı ekolayzer. Sesi PipeWire'ın kendi filtreleri işler."""

import cmath
import math
from dataclasses import dataclass, field

from . import efektler, eklenti
from .filtre import FiltreYonetici, akilli, parametre_komutu, tirnak, yapilandirma, zincir

BANTLAR = (31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
Q = 1.41
SINIR = 12  # dB
OZEL = "Özel"

HAZIR = {
    "Düz": [0] * 10,
    "Müzik": [4, 3, 1, 0, -1, -1, 0, 1, 3, 4],
    "Güçlü bas": [6, 5, 4, 2, 0, 0, 0, 0, 0, 0],
    "Oyun": [-3, -2, -1, 0, 0, 1, 3, 5, 3, 1],  # adım sesleri 2-8 kHz arasında öne çıkar
    "Konuşma": [-4, -3, -1, 0, 2, 3, 3, 2, 0, -1],
    "Yumuşak tiz": [0, 0, 0, 0, 0, 0, -1, -3, -4, -5],
}


@dataclass
class EkAyar:
    acik: bool = False
    hazir: str = "Düz"
    kazanclar: list = field(default_factory=lambda: [0] * 10)
    efektler: dict = field(default_factory=dict)  # ad -> [açık, güç]

    def dogrula(self):
        if len(self.kazanclar) != len(BANTLAR) or not all(
                isinstance(k, (int, float)) and abs(k) <= SINIR for k in self.kazanclar):
            raise ValueError("geçersiz ekolayzer ayarı")
        efektler.dogrula(self.efektler, efektler.KULAKLIK)
        return self


def _tepki(kazanclar, f, ornekleme=48000):
    """Bütün bantların f frekansındaki toplam etkisi (dB)."""
    z = cmath.exp(-2j * math.pi * f / ornekleme)
    toplam = 0.0
    for bant, kazanc in zip(BANTLAR, kazanclar):
        if kazanc:
            a = 10 ** (kazanc / 40)
            w = 2 * math.pi * bant / ornekleme
            alfa, c = math.sin(w) / (2 * Q), -2 * math.cos(w)
            pay = 1 + alfa * a + c * z + (1 - alfa * a) * z * z
            payda = 1 + alfa / a + c * z + (1 - alfa / a) * z * z
            toplam += 20 * math.log10(abs(pay / payda))
    return toplam


def on_kazanc(kazanclar):
    """Yükseltilen bantlar sesi çatlatmasın diye baştan yapılacak kısma (dB, 0 ya da eksi)."""
    if max(kazanclar) <= 0:
        return 0.0
    tepe = max(_tepki(kazanclar, f) for f in (*BANTLAR, *(20 * 2 ** (i / 8) for i in range(80))))
    return round(-max(0.0, tepe), 2) or 0.0


def _degerler(kazanclar):
    return [("on", 0.0, 1.0, on_kazanc(kazanclar)),
            *((f"b{i}", float(f), Q, float(k)) for i, (f, k) in enumerate(zip(BANTLAR, kazanclar)))]


_PORTLAR = (("dengele", "Dengele"), ("sinirla", "Sinirla"), ("bas", "Bas"), ("crossfeed", "Crossfeed"))


def _efektli(ayar):
    return efektler.acik_sayisi(ayar.efektler) > 0


def filtre_metni(cihaz, ayar: EkAyar):
    """Cihazın önüne giren ekolayzer ve efektler için PipeWire yapılandırması."""
    dugumler, baglar, uclar = [], [], {"L": [], "R": []}
    if ayar.acik:
        d = _degerler(ayar.kazanclar)
        for k in "LR":
            dugumler += [f'{{ type = builtin name = {ad}{k} label = {"bq_highshelf" if ad == "on" else "bq_peaking"} '
                         f'control = {{ "Freq" = {f} "Q" = {q} "Gain" = {g} }} }}' for ad, f, q, g in d]
            baglar += [f'{{ output = "{a[0]}{k}:Out" input = "{b[0]}{k}:In" }}' for a, b in zip(d, d[1:])]
            uclar[k] = [f"{d[0][0]}{k}:In", f"{d[-1][0]}{k}:Out"]
    if _efektli(ayar):
        kontrol = " ".join(f'"{port}" = {efektler.guc(ayar.efektler, ad)}' for ad, port in _PORTLAR)
        dugumler.append(f'{{ type = ladspa name = cikis plugin = {tirnak(str(eklenti.eklenti_yolu()))} '
                        f'label = kulak_cikis control = {{ {kontrol} }} }}')
        for k in "LR":
            if uclar[k]:
                baglar.append(f'{{ output = "{uclar[k][1]}" input = "cikis:In{k}" }}')
            uclar[k] = [uclar[k][0] if uclar[k] else f"cikis:In{k}", f"cikis:Out{k}"]
    satir = "\n".join
    graf = (f"nodes = [\n{satir(dugumler)}\n] links = [\n{satir(baglar)}\n] "
            f'inputs = [ "{uclar["L"][0]}" "{uclar["R"][0]}" ] outputs = [ "{uclar["L"][1]}" "{uclar["R"][1]}" ]')
    return yapilandirma(zincir("Kulak ekolayzer", graf, f"""
      audio.channels = 2
      audio.position = [ FL FR ]
      capture.props = {{ media.class = Audio/Sink {akilli("kulak_eq." + cihaz, cihaz)} }}
      playback.props = {{ node.name = {tirnak("kulak_eq_cikis." + cihaz)} node.passive = true }}"""))


def ayar_komutu(filtre_no, ayar: EkAyar):
    d = [(f"{ad}{k}:Gain", g) for k in "LR" for ad, _, _, g in _degerler(ayar.kazanclar)] if ayar.acik else []
    if _efektli(ayar):
        d += [(f"cikis:{port}", efektler.guc(ayar.efektler, ad)) for ad, port in _PORTLAR]
    return parametre_komutu(filtre_no, d)


class Ekolayzer(FiltreYonetici):
    def uygun_cihazlar(self, durum):
        return {c.ad for c in durum.cikislar if c.kanal_sayisi == 2}

    def filtre_nolari(self, durum):
        return durum.filtreler

    def gerekli(self, ayar):
        return ayar.acik or _efektli(ayar)

    def yapi(self, ayar):
        return ayar.acik, _efektli(ayar)

    def metin(self, cihaz, ayar):
        return filtre_metni(cihaz, ayar)

    def komut(self, filtre_no, ayar):
        return ayar_komutu(filtre_no, ayar)
