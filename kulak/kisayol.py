"""KDE genel kısayolları: Kulak penceresi önde değilken de çalışır."""

import hashlib

from PySide6.QtGui import QKeySequence

from .tuslar import MIKROFON, SES, Kisayollar, eylem_adi, qt_kodu

_SERVIS = "org.kde.kglobalaccel"
# KGlobalAccel bayrakları: etkinleştir, KDE'deki eski kaydı değil bunu kullan, varsayılan olarak yaz
_ISTE, _UZERINE, _VARSAYILAN_YAZ = 2, 4, 8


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


def _no(eylem):
    """KDE'nin ayar dosyasına güvenle yazılabilen kısa ad."""
    return f"ses-{hashlib.sha256(eylem.encode()).hexdigest()[:12]}" if eylem.startswith(SES) else eylem


class Kisayol(Kisayollar):
    varsayilan = "Meta+Shift+M"
    nerede = "Genel kısayollar yalnızca KDE Plasma masaüstünde çalışır."

    def _cagir(self, metot, imza, *degerler):
        return self._bus.call_sync(_SERVIS, "/kglobalaccel", "org.kde.KGlobalAccel", metot,
                                   self._GLib.Variant(imza, degerler), None, 0, 2000, None).unpack()

    def _kimlik(self, eylem):
        return [self.bilesen, _no(eylem), "Kulak", eylem_adi(eylem)]

    def _baslat(self):
        self._yol = None
        try:
            Gio, self._GLib = _gio()
            self._bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            self._cagir("allMainComponents", "()")
            self._bus.signal_subscribe(_SERVIS, "org.kde.KGlobalAccel", "yourShortcutsChanged", "/kglobalaccel",
                                       None, 0, self._kde_degisti)
            return True
        except Exception:  # KDE dışında genel kısayol yok, uygulama onsuz çalışır
            return False

    _ilk = False

    def kaydol(self, atamalar):
        self._ilk = True  # açılışta KDE ayarlarından seçilmiş tuş geçerlidir
        try:
            return super().kaydol(atamalar)
        finally:
            self._ilk = False

    def _bagla(self, eylem, tus):
        kimlik, tuslar = self._kimlik(eylem), [([qt_kodu(tus), 0, 0, 0],)]
        if not self._ilk and self._sahibi(tus):
            return False  # KDE aynı tuşu iki programa vermeyi engellemiyor
        try:
            self._cagir("doRegister", "(as)", kimlik)
            if eylem == MIKROFON:
                self._cagir("setShortcutKeys", "(asa(ai)u)", kimlik, [([qt_kodu(self.varsayilan), 0, 0, 0],)],
                            _VARSAYILAN_YAZ)
            etkin = self._cagir("setShortcutKeys", "(asa(ai)u)", kimlik, tuslar,
                                 _ISTE if self._ilk else _ISTE | _UZERINE)[0]
            if self._ilk and etkin and etkin[0][0][0]:
                self.tuslar[eylem] = tus_adi(etkin[0][0][0])
            elif not etkin or etkin[0][0][0] != tuslar[0][0][0]:  # tuş başkasında
                self._kaldir(eylem)
                return False
            if not self._yol:
                self._yol = self._cagir("getComponent", "(s)", self.bilesen)[0]
                self._bus.signal_subscribe(_SERVIS, "org.kde.kglobalaccel.Component", "globalShortcutPressed",
                                           self._yol, None, 0, self._geldi)
            return True
        except Exception:
            return False

    def _kaldir(self, eylem):
        try:
            self._cagir("unregister", "(ss)", self.bilesen, _no(eylem))
        except Exception:
            pass

    def _birak(self, eylem):
        try:
            self._cagir("setInactive", "(as)", self._kimlik(eylem))
        except Exception:
            pass

    def _sahibi(self, tus):
        try:
            for b in self._cagir("globalShortcutsByKey", "((ai)(i))", ([qt_kodu(tus), 0, 0, 0],), (0,))[0]:
                if b[2] != self.bilesen:
                    return f"{b[3]} ({b[1]})"
        except Exception:
            pass
        return ""

    def _geldi(self, _baglanti, _gonderen, _yol, _arayuz, _sinyal, veri, *_):
        no = veri.unpack()[1]
        eylem = next((e for e in self.tuslar if _no(e) == no), None)
        if eylem and not self._durdu:
            self.basildi.emit(eylem)

    def _kde_degisti(self, _baglanti, _gonderen, _yol, _arayuz, _sinyal, veri, *_):
        """Tuş KDE Sistem Ayarları'ndan değiştirildi."""
        kimlik, tuslar = veri.unpack()
        eylem = next((e for e in self.tuslar if kimlik[:2] == [self.bilesen, _no(e)]), None)
        tus = tus_adi(tuslar[0][0][0]) if tuslar else ""
        if eylem and tus != self.tuslar[eylem] and not self._durdu:
            self.tuslar[eylem] = tus
            self.degisti.emit()
