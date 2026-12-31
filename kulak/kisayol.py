"""KDE genel kısayolu: Kulak penceresi önde değilken de mikrofonu susturur."""

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QKeySequence

VARSAYILAN = 0x1200004D  # Meta+Shift+M
_SERVIS = "org.kde.kglobalaccel"
_ISTE, _VARSAYILAN_YAZ = 2, 8  # KGlobalAccel bayrakları: SetPresent, IsDefault


def tus_adi(kod):
    return QKeySequence(kod).toString(QKeySequence.SequenceFormat.PortableText) if kod else ""


def _gio():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    return Gio, GLib


def ekranda_goster(simge, metin):
    """Plasma'nın ses değişince çıkan küçük göstergesi. Plasma yoksa sessizce geçer."""
    try:
        Gio, GLib = _gio()
        Gio.bus_get_sync(Gio.BusType.SESSION).call(
            "org.kde.plasmashell", "/org/kde/osdService", "org.kde.osdService", "showText",
            GLib.Variant("(ss)", (simge, metin)), None, Gio.DBusCallFlags.NO_AUTO_START, 1000, None, None)
    except Exception:
        pass


class Kisayol(QObject):
    basildi = Signal()

    def __init__(self, bilesen="kulak", ust=None):
        super().__init__(ust)
        self.kimlik = [bilesen, "mikrofonu-sustur", "Kulak", "Mikrofonu sustur ya da aç"]
        self.tus = ""  # kullanıcının KDE'de seçtiği güncel tuş; kayıt başarısızsa boş
        self._yol = None

    def _cagir(self, metot, imza, *degerler):
        return self._bus.call_sync(_SERVIS, "/kglobalaccel", "org.kde.KGlobalAccel", metot,
                                   self._GLib.Variant(imza, degerler), None, 0, 2000, None).unpack()

    def kaydol(self):
        try:
            Gio, self._GLib = _gio()
            self._bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            tuslar = [([VARSAYILAN, 0, 0, 0],)]
            self._cagir("doRegister", "(as)", self.kimlik)
            self._cagir("setShortcutKeys", "(asa(ai)u)", self.kimlik, tuslar, _VARSAYILAN_YAZ)
            # KDE daha önce değiştirilmiş tuşu biliyorsa onu döndürür
            etkin = self._cagir("setShortcutKeys", "(asa(ai)u)", self.kimlik, tuslar, _ISTE)[0]
            self.tus = tus_adi(etkin[0][0][0]) if etkin else ""
            self._yol = self._cagir("getComponent", "(s)", self.kimlik[0])[0]
            self._bus.signal_subscribe(_SERVIS, "org.kde.kglobalaccel.Component", "globalShortcutPressed",
                                       self._yol, None, 0, self._geldi)
            return True
        except Exception:  # KDE dışında genel kısayol yok, uygulama onsuz çalışır
            self.tus = ""
            return False

    def _geldi(self, _baglanti, _gonderen, _yol, _arayuz, _sinyal, veri, *_):
        if veri.unpack()[1] == self.kimlik[1]:
            self.basildi.emit()

    def birak(self):
        if self._yol:
            try:
                self._cagir("setInactive", "(as)", self.kimlik)
            except Exception:
                pass
