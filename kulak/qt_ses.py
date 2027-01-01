"""Test sesi, mikrofon denemesi ve kendini dinleme (Qt'nin ses araçlarıyla, Windows için)."""

import array

from PySide6.QtCore import QBuffer, QByteArray, QEventLoop, QIODevice, QObject, QTimer, QUrl
from PySide6.QtMultimedia import QAudio, QAudioDecoder, QAudioFormat, QAudioSink, QAudioSource, QMediaDevices

from .sinama import seviye

IZIN_YOK = "Mikrofon açılamadı. Windows Ayarlar > Gizlilik ve güvenlik > Mikrofon bölümünden masaüstü uygulamalarına izin ver."


def _aygit(kimlik, cikis):
    liste = QMediaDevices.audioOutputs() if cikis else QMediaDevices.audioInputs()
    return next((a for a in liste if bytes(a.id()).decode(errors="replace").lower() == kimlik.lower()), None)


def _bicim(kanal, *aygitlar):
    for k in (kanal, 3 - kanal):
        b = QAudioFormat()
        b.setSampleRate(48000)
        b.setChannelCount(k)
        b.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if all(a.isFormatSupported(b) for a in aygitlar):
            return b
    return aygitlar[0].preferredFormat()


def _onaltilik(veri, bicim):
    """Cihaz 16 biti desteklemiyorsa ondalıklı örnekleri çevirir."""
    if bicim.sampleFormat() == QAudioFormat.SampleFormat.Float:
        f = array.array("f", veri[: len(veri) // 4 * 4])
        return array.array("h", (int(max(-1, min(1, x)) * 32767) for x in f)).tobytes()
    return veri


def coz(dosya, saniye):
    """Ses dosyasını 48 kHz tek kanala çevirir. Okunamazsa boş döner."""
    b = QAudioFormat()
    b.setSampleRate(48000)
    b.setChannelCount(1)
    b.setSampleFormat(QAudioFormat.SampleFormat.Float)
    v, dongu, c = array.array("f"), QEventLoop(), QAudioDecoder()
    c.setAudioFormat(b)
    c.setSource(QUrl.fromLocalFile(str(dosya)))

    def oku():
        while c.bufferAvailable():
            v.frombytes(bytes(c.read().constData()))
        if len(v) >= saniye * 48000:
            dongu.quit()
    c.bufferReady.connect(oku)
    c.finished.connect(dongu.quit)
    c.error.connect(lambda *_: dongu.quit())
    QTimer.singleShot(30_000, dongu, dongu.quit)
    c.start()
    dongu.exec()
    c.stop()
    return v[:saniye * 48000]


def onizle(ust, kimlik, ornekler, guc, hata):
    """Panel sesini kulaklıktan da duyurur. Durdurulabilen bir nesne döndürür."""
    h = array.array("h", bytes(4 * len(ornekler)))
    h[::2] = h[1::2] = array.array("h", (int(max(-1, min(1, x * guc)) * 32767) for x in ornekler))
    return cal(ust, kimlik, bytes(44) + h.tobytes(), hata)


class _Calan:
    def __init__(self, cikis):
        self._cikis = cikis

    def durdur(self):
        if self._cikis:
            self._cikis.reset()  # stop() tampondaki sesi sonuna kadar çalabilir
        if self._cikis:  # reset() durum bildirmediyse
            self._cikis.stop()


def cal(ust, kimlik, wav, hata):
    a = _aygit(kimlik, True)
    if not a:
        hata("Bu cihaz artık bağlı değil.")
        return None
    b = QAudioFormat()
    b.setSampleRate(48000)
    b.setChannelCount(2)
    b.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    cikis = QAudioSink(a, b, ust)
    veri = QBuffer(cikis)
    veri.setData(QByteArray(wav[44:]))  # WAV başlığını atla
    veri.open(QIODevice.OpenModeFlag.ReadOnly)

    basladi = False

    def durum(d):
        nonlocal basladi
        if d == QAudio.State.ActiveState:
            basladi = True
        elif d == QAudio.State.IdleState and veri.atEnd():  # bitmeden boşaldıysa kendiliğinden sürer
            cikis.stop()
        elif d == QAudio.State.StoppedState:
            # Veri bitince de bazı sürücüler hata kodu bırakır; yalnızca hiç başlamadıysa sorundur
            if not basladi:
                hata(f"Test sesi çalınamadı ({cikis.error().name}).")
            calan._cikis = None
            cikis.deleteLater()
    calan = _Calan(cikis)
    cikis.stateChanged.connect(durum)
    cikis.start(veri)
    return calan


class _Kaynak(QObject):
    """Açık bir mikrofon akışı. Kendiliğinden durursa `bitti` çağrılır."""

    def __init__(self, ust, kimlik, hata, bitti=lambda: None):
        super().__init__(ust)
        self._hata, self._bitti, self._kaynak, self._giris = hata, bitti, None, None
        self._aygit = _aygit(kimlik, False)

    @property
    def calisiyor(self):
        return bool(self._kaynak) and self._kaynak.state() != QAudio.State.StoppedState

    def _basla(self, bicim):
        self._kaynak = QAudioSource(self._aygit, bicim, self)
        self._kaynak.stateChanged.connect(self._durum)
        self._giris = self._kaynak.start()
        if self._giris and self.calisiyor:
            self._giris.readyRead.connect(self._oku)
        else:
            self._hata(IZIN_YOK)

    def _durum(self, d):
        if d == QAudio.State.StoppedState and self._kaynak.error() != QAudio.Error.NoError:
            self._hata(IZIN_YOK)
            self._bitti()

    def durdur(self):
        if self._kaynak:
            self._kaynak.blockSignals(True)
            self._kaynak.stop()
        self.deleteLater()


class Olcer(_Kaynak):
    def __init__(self, ust, kimlik, goster, hata, bitti=lambda: None):
        super().__init__(ust, kimlik, hata, bitti)
        self._goster = goster
        if self._aygit:
            self._b = _bicim(1, self._aygit)
            self._basla(self._b)

    def _oku(self):
        veri = bytes(self._giris.readAll())
        if veri:
            self._goster(seviye(_onaltilik(veri, self._b)))


class Dinleyici(_Kaynak):
    def __init__(self, ust, mikrofon, kulaklik, hata, bitti=lambda: None):
        super().__init__(ust, mikrofon, hata, bitti)
        hedef = _aygit(kulaklik, True)
        self._cikis = None
        if self._aygit and hedef:
            b = _bicim(2, self._aygit, hedef)
            self._cikis = QAudioSink(hedef, b, self)
            self._cikis.setBufferSize(b.bytesForDuration(80_000))  # 80 ms: gecikme az olsun
            self._hedef = self._cikis.start()
            self._basla(b)

    def _oku(self):
        veri = self._giris.readAll()
        if self._hedef:
            self._hedef.write(veri)  # sığmayan kısım atılır, gecikme birikmez

    def durdur(self):
        if self._cikis:
            self._cikis.stop()
        super().durdur()
