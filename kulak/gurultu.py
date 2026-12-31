"""Mikrofon filtresi: gürültü engelleme (RNNoise) ve ardından ses değiştirici."""

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import efektler, eklenti
from .filtre import FiltreYonetici, akilli, parametre_komutu, tirnak, yapilandirma, zincir
from .ses_degistirici import KENDI, SESLER

PAKET = "noise-suppression-for-voice"
EKLENTI = "librnnoise_ladspa"
PAKETTEKI = Path(__file__).with_name(f"{EKLENTI}.so")  # yalnızca tek dosyalık pakette bulunur

# Konuşma sayılma eşiği (%). Yükseldikçe konuşma dışındaki sesler daha sert kesilir.
SEVIYELER = {"Hafif": 0.0, "Normal": 40.0, "Güçlü": 80.0}


def eklenti_adi():
    """PipeWire'a verilecek ad: sistemdeki eklenti, yoksa paketle gelenin yolu, o da yoksa None."""
    klasorler = os.environ.get("LADSPA_PATH", "/usr/lib64/ladspa:/usr/lib/ladspa").split(":")
    if any((Path(k) / f"{EKLENTI}.so").is_file() for k in klasorler if k):
        return EKLENTI
    if not PAKETTEKI.is_file():
        return None
    # Paket her açılışta başka yere bağlanır, süreç ise kalıcı bir yol ister
    klasor = eklenti.veri_klasoru()
    for kaynak in (PAKETTEKI.with_name("libatomic.so.1"), PAKETTEKI):  # ilki eklentinin yanında arandığı kitaplık
        yol = klasor / kaynak.name
        if kaynak.is_file() and (not yol.is_file() or yol.stat().st_size != kaynak.stat().st_size):
            klasor.mkdir(parents=True, exist_ok=True)
            gecici = yol.with_suffix(f".{os.getpid()}.tmp")
            gecici.write_bytes(kaynak.read_bytes())
            gecici.replace(yol)
    return str(yol)


def kurulu_mu():
    return sys.platform == "win32" or eklenti_adi() is not None  # Windows'ta kendi eklentimizin içindedir


@dataclass
class GurultuAyar:
    acik: bool = False
    seviye: str = "Normal"
    ses: str = KENDI
    efektler: dict = field(default_factory=dict)  # ad -> [açık, güç]
    panel: bool = False  # ses paneli bu oturumda kullanıldı mı

    def dogrula(self):
        if self.seviye not in SEVIYELER:
            raise ValueError("geçersiz gürültü engelleme seviyesi")
        if self.ses != KENDI and self.ses not in SESLER:
            raise ValueError("geçersiz ses")
        efektler.dogrula(self.efektler, efektler.MIKROFON)
        return self


def _eklentili(ayar):
    return ayar.ses != KENDI or ayar.panel or efektler.guc(ayar.efektler, "kompresor") > 0


def _zincirli(ayar):
    return ayar.acik or _eklentili(ayar)


def _yankili(ayar):
    return efektler.guc(ayar.efektler, "yanki") > 0


def _eklenti_degerleri(ayar):
    return [*zip(("Perde", "Robot", "Telsiz"), map(float, SESLER.get(ayar.ses, (0, 0, 0)))),
            ("Kompresor", efektler.guc(ayar.efektler, "kompresor"))]


def _yanki_modulu(cihaz, ayar):
    """Çalan sesi mikrofondan çıkarır. Mikrofona en yakın adımdır, ötekiler ondan sonra gelir."""
    sira = f"filter.smart.after = [ {tirnak('kulak_ge.' + cihaz)} ]" if _zincirli(ayar) else ""
    return f"""  {{ name = libpipewire-module-echo-cancel
    args = {{
      library.name = aec/libspa-aec-webrtc
      node.description = "Kulak yankı engelleme"
      monitor.mode = true
      audio.channels = 1
      audio.position = [ MONO ]
      aec.args = {{ webrtc.gain_control = false webrtc.noise_suppression = false }}
      capture.props = {{ node.name = {tirnak("kulak_ge_yanki_giris." + cihaz)} node.passive = true }}
      source.props = {{ media.class = Audio/Source {akilli("kulak_yanki." + cihaz, cihaz)} {sira} }}
      sink.props = {{ node.name = {tirnak("kulak_ge_yanki_ref." + cihaz)} node.passive = true stream.capture.sink = true }}
    }}
  }}"""


def filtre_metni(cihaz, ayar: GurultuAyar):
    moduller = [_yanki_modulu(cihaz, ayar)] if _yankili(ayar) else []
    if not _zincirli(ayar):
        return yapilandirma(*moduller)
    dugumler, bag = [], ""
    if ayar.acik:
        dugumler.append(f'{{ type = ladspa name = rnnoise plugin = {tirnak(eklenti_adi() or EKLENTI)} label = noise_suppressor_mono '
                        f'control = {{ "VAD Threshold (%)" = {SEVIYELER[ayar.seviye]} "VAD Grace Period (ms)" = 300.0 '
                        f'"Retroactive VAD Grace (ms)" = 0.0 }} }}')
    if _eklentili(ayar):
        kontrol = " ".join(f'"{ad}" = {d}' for ad, d in _eklenti_degerleri(ayar))
        dugumler.append(f'{{ type = ladspa name = ses plugin = {tirnak(str(eklenti.eklenti_yolu()))} '
                        f'label = kulak_ses control = {{ {kontrol} }} }}')
    if len(dugumler) == 2:
        bag = 'links = [ { output = "rnnoise:Output" input = "ses:In" } ]'
    sira = f"filter.smart.before = [ {tirnak('kulak_yanki.' + cihaz)} ]" if moduller else ""
    moduller.append(zincir("Kulak mikrofon", f"nodes = [ {' '.join(dugumler)} ] {bag}", f"""
      audio.rate = 48000
      audio.channels = 1
      audio.position = [ MONO ]
      capture.props = {{ node.name = {tirnak("kulak_ge_giris." + cihaz)} node.passive = true }}
      playback.props = {{ media.class = Audio/Source {akilli("kulak_ge." + cihaz, cihaz)} {sira} }}"""))
    return yapilandirma(*moduller)


def ayar_komutu(filtre_no, ayar: GurultuAyar):
    d = [("rnnoise:VAD Threshold (%)", SEVIYELER[ayar.seviye])] if ayar.acik else []
    if _eklentili(ayar):
        d += [(f"ses:{ad}", x) for ad, x in _eklenti_degerleri(ayar)]
    return parametre_komutu(filtre_no, d)


class Gurultu(FiltreYonetici):
    def uygun_cihazlar(self, durum):
        return {g.ad for g in durum.girisler}

    def filtre_nolari(self, durum):
        return durum.mikrofon_filtreleri

    def gerekli(self, ayar):
        return _zincirli(ayar) or _yankili(ayar)

    def yapi(self, ayar):
        return ayar.acik, _eklentili(ayar), _yankili(ayar), ayar.panel

    def metin(self, cihaz, ayar):
        return filtre_metni(cihaz, ayar)

    def komut(self, filtre_no, ayar):
        return ayar_komutu(filtre_no, ayar)
