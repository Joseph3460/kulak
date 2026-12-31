"""Ses sistemine komut gönderir ve cihaz değişikliklerini izler."""

import json
import os
import re
import subprocess
import tempfile

from PySide6.QtCore import QObject, QProcess, QTimer, Signal

from .cozumleyici import Cihaz, Uygulama, coz, denge_uygula

CIKIS_EN_COK = 100
MIKROFON_EN_COK = 150


class SesHatasi(Exception):
    pass


def _pactl(*args):
    return _calistir("pactl", *args)


def _calistir(program, *args):
    try:
        s = subprocess.run([program, *args], capture_output=True, text=True, errors="replace",
                           timeout=3, env={**os.environ, "LC_ALL": "C.UTF-8"})
    except FileNotFoundError:
        raise SesHatasi(f"{program} bulunamadı. PipeWire araçlarını kur.") from None
    except subprocess.TimeoutExpired:
        raise SesHatasi("Ses sistemi yanıt vermiyor. PipeWire çalışıyor mu?") from None
    if s.returncode:
        raise SesHatasi(s.stderr.strip() or "Ses komutu çalışmadı.")
    return s.stdout


def durum_al():
    return coz(json.loads(_pactl("--format=json", "list")),
               json.loads(_pactl("--format=json", "info")))


def uygula(komut):
    if komut[0] == "pw-cli":
        _calistir(*komut)
    else:
        _pactl(*komut)


def bagli_baslat(surec: QProcess, *komut):
    """Süreci, Kulak çökerse o da kapanacak biçimde başlatır (mikrofon açık kalmasın)."""
    surec.start("setpriv", ["--pdeathsig", "TERM", *komut])


class FiltreSureci:
    """Ekolayzeri çalıştıran ayrı pipewire süreci. Kulak çökerse o da kapanır."""

    def __init__(self, ust, metin):
        self._dosya = tempfile.NamedTemporaryFile("w", prefix="kulak-", suffix=".conf")
        self._dosya.write(metin)
        self._dosya.flush()
        self._surec = QProcess(ust)
        self._surec.setStandardOutputFile(QProcess.nullDevice())
        self._surec.setStandardErrorFile(QProcess.nullDevice())
        bagli_baslat(self._surec, "pipewire", "-c", self._dosya.name)

    @property
    def calisiyor(self):
        return self._surec.state() != QProcess.ProcessState.NotRunning

    def durdur(self):
        self._surec.terminate()
        if not self._surec.waitForFinished(1000):
            self._surec.kill()
            self._surec.waitForFinished(500)
        self._surec.deleteLater()
        self._dosya.close()


def _tur(c: Cihaz):
    return "sink" if c.cikis else "source"


def ses_komutu(c: Cihaz, ses, denge):
    ses = max(0, min(ses, CIKIS_EN_COK if c.cikis else MIKROFON_EN_COK))
    degerler = denge_uygula(ses, denge) if c.kanal_sayisi == 2 else (ses,)
    return [f"set-{_tur(c)}-volume", c.ad, *(f"{d}%" for d in degerler)]


def sessiz_komutu(c: Cihaz, sessiz):
    return [f"set-{_tur(c)}-mute", c.ad, "1" if sessiz else "0"]


def varsayilan_komutu(c: Cihaz):
    return [f"set-default-{_tur(c)}", c.ad]


def profil_komutu(c: Cihaz, profil):
    return ["set-card-profile", c.kart_adi, profil]


def _akis(u: Uygulama):
    return "sink-input" if u.cikis else "source-output"


def uygulama_ses_komutlari(u: Uygulama, ses):
    ses = max(0, min(ses, 100))
    return [[f"set-{_akis(u)}-volume", str(no), f"{ses}%"] for no in u.akislar]


def uygulama_sessiz_komutlari(u: Uygulama, sessiz):
    return [[f"set-{_akis(u)}-mute", str(no), "1" if sessiz else "0"] for no in u.akislar]


def uygulama_tasi_komutlari(u: Uygulama, cihaz_adi):
    return [[f"move-{_akis(u)}", str(no), cihaz_adi] for no in u.akislar]


def dinleme_komutu(mikrofon: Cihaz, kulaklik: Cihaz):
    return ["pw-loopback", "-C", mikrofon.ad, "-P", kulaklik.ad]


_OLAY = re.compile(r" on (sink|source|card|server|sink-input|source-output)( #|\s*$)")


def olay_onemli_mi(satir):
    """İstemci olaylarını eler: her pactl çağrısı da bir istemci olayı üretir."""
    return bool(_OLAY.search(satir))


class Izleyici(QObject):
    """Cihaz takılınca, çıkarılınca ya da ayarı değişince haber verir."""

    degisti = Signal()

    def __init__(self, ust=None):
        super().__init__(ust)
        self._kapaniyor = False
        self._bekle = QTimer(self)
        self._bekle.setSingleShot(True)
        self._bekle.setInterval(120)
        self._bekle.timeout.connect(self.degisti)
        self._surec = QProcess(self)
        ortam = self._surec.processEnvironment()
        for k, v in {**os.environ, "LC_ALL": "C.UTF-8"}.items():
            ortam.insert(k, v)
        self._surec.setProcessEnvironment(ortam)
        self._surec.readyReadStandardOutput.connect(self._oku)
        self._surec.finished.connect(self._bitti)
        self._basla()

    def _basla(self):
        if not self._kapaniyor:
            bagli_baslat(self._surec, "pactl", "subscribe")

    def _oku(self):
        while self._surec.canReadLine():
            if olay_onemli_mi(bytes(self._surec.readLine()).decode(errors="replace")):
                self._bekle.start()

    def _bitti(self):
        if not self._kapaniyor:  # ses sistemi yeniden başlamış olabilir
            QTimer.singleShot(2000, self._basla)
            self._bekle.start()

    def kapat(self):
        self._kapaniyor = True
        self._surec.kill()
        self._surec.waitForFinished(500)
