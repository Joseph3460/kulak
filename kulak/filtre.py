"""PipeWire filtre süreçlerinin ortak kısmı (ekolayzer ve gürültü engelleme kullanır).

Her cihaz için ayrı bir `pipewire` süreci başlatılır. "Akıllı filtre" olduğu için uygulamalarla
cihaz arasına kendiliğinden girer; süreç durunca ses doğrudan cihaza döner.
"""

import copy
import json
import time


def tirnak(x):
    return json.dumps(x, ensure_ascii=False)


def yapilandirma(*moduller):
    ek = "\n".join(moduller)
    return f"""
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert  support.* = support/libspa-support }}
context.modules = [
  {{ name = libpipewire-module-rt args = {{ }} flags = [ ifexists nofail ] }}
  {{ name = libpipewire-module-protocol-native }}
  {{ name = libpipewire-module-client-node }}
  {{ name = libpipewire-module-adapter }}
{ek}
]
"""


def zincir(aciklama, graf, govde):
    """Bir filtre zinciri modülü."""
    return f"""  {{ name = libpipewire-module-filter-chain
    args = {{
      node.description = {tirnak(aciklama)}
      media.name = {tirnak(aciklama)}
      filter.graph = {{ {graf} }}
{govde}
    }}
  }}"""


def akilli(ad, cihaz):
    """Filtreyi verilen cihazın önüne yerleştiren düğüm özellikleri."""
    return (f"node.name = {tirnak(ad)} filter.smart = true filter.smart.name = {tirnak(ad)} "
            f"filter.smart.target = {{ node.name = {tirnak(cihaz)} }}")


def parametre_komutu(filtre_no, degerler):
    metin = " ".join(f"{tirnak(ad)} {float(d)}" for ad, d in degerler)
    return ["pw-cli", "set-param", str(filtre_no), "Props", f"{{ params = [ {metin} ] }}"]


class FiltreYonetici:
    """Açık filtrelerle çalışan süreçleri eşitler. Alt sınıflar cihazları ve metinleri verir."""

    def __init__(self, baslat):
        self._baslat = baslat  # (cihaz, yapılandırma metni) -> calisiyor/durdur() olan nesne
        self.ayarlar = {}
        self._surecler = {}
        self._gonderilen = {}
        self._yapilar = {}
        self._deneme = {}  # cihaz -> (art arda başlatma sayısı, son başlatma anı)

    def uygun_cihazlar(self, durum) -> set:
        raise NotImplementedError

    def filtre_nolari(self, durum) -> dict:
        raise NotImplementedError

    def metin(self, cihaz, ayar) -> str:
        raise NotImplementedError

    def komut(self, filtre_no, ayar) -> list:
        raise NotImplementedError

    def gerekli(self, ayar) -> bool:
        """Bu ayar için filtre süreci çalışmalı mı?"""
        return ayar.acik

    def yapi(self, ayar):
        """Değişince sürecin yeniden başlaması gereken kısım (filtre zinciri)."""
        return None

    def ayarla(self, cihaz, ayar):
        onceki = self.ayarlar.get(cihaz)
        if self.gerekli(ayar) and not (onceki and self.gerekli(onceki)):
            self._deneme.pop(cihaz, None)
        self.ayarlar[cihaz] = copy.deepcopy(ayar)

    def basarisiz(self):
        return any(self.gerekli(a) and self._deneme.get(c, (0, 0))[0] >= 2
                   and c in self._surecler and not self._surecler[c].calisiyor
                   for c, a in self.ayarlar.items())

    def denkle(self, durum):
        """Süreçleri başlatır ya da durdurur, gönderilmesi gereken canlı ayarları döndürür."""
        uygun, nolar = self.uygun_cihazlar(durum), self.filtre_nolari(durum)
        gereken = {c for c, a in self.ayarlar.items() if self.gerekli(a) and c in uygun}
        for c in list(self._surecler):
            if c not in gereken:
                self._surecler.pop(c).durdur()
            elif self._yapilar[c] != self.yapi(self.ayarlar[c]):
                self._surecler.pop(c).durdur()
                self._deneme.pop(c, None)
        komutlar = []
        for c in gereken:
            ayar, surec = self.ayarlar[c], self._surecler.get(c)
            if surec is None or not surec.calisiyor:
                sayi, an = self._deneme.get(c, (0, 0.0))
                if surec is not None and time.monotonic() - an > 10:
                    sayi = 0  # uzun süre çalışmıştı; ses sistemi yeniden başlamış olabilir
                if sayi < 2:
                    self._deneme[c] = (sayi + 1, time.monotonic())
                    self._surecler[c] = self._baslat(c, self.metin(c, ayar))
                    self._gonderilen[c] = self.komut(0, ayar)
                    self._yapilar[c] = self.yapi(ayar)
            elif c in nolar and self._gonderilen[c] != self.komut(0, ayar):
                self._gonderilen[c] = self.komut(0, ayar)
                komutlar.append(self.komut(nolar[c], ayar))
        return komutlar

    def kapat(self):
        for s in self._surecler.values():
            s.durdur()
        self._surecler.clear()
