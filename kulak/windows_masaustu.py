"""Windows'ta genel kısayol, ekran göstergesi ve oturum açılınca başlatma."""

import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel

TUS = "Ctrl+Shift+F9"
_DEGISTIRICI, _KOD = 0x0002 | 0x0004 | 0x4000, 0x78  # Ctrl, Shift, basılı tutunca yineleme; F9
_WM_HOTKEY, _WM_QUIT = 0x0312, 0x0012
_CALISTIR = r"Software\Microsoft\Windows\CurrentVersion\Run"


class Kisayol(QObject):
    """Kısayolu kendi iş parçacığında bekler; pencere mesajlarını yavaşlatmaz."""

    basildi = Signal()

    def __init__(self, bilesen="kulak", ust=None):
        super().__init__(ust)
        self.tus = ""
        self._is = self._no = None

    def kaydol(self):
        hazir = threading.Event()
        self._is = threading.Thread(target=self._bekle, args=(hazir,), name="kulak-kisayol", daemon=True)
        self._is.start()
        hazir.wait(2)
        return bool(self.tus)

    def _bekle(self, hazir):
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32")
        self._no = ctypes.WinDLL("kernel32").GetCurrentThreadId()
        tamam = u.RegisterHotKey(None, 1, _DEGISTIRICI, _KOD)  # başka program kullanıyorsa 0 döner
        self.tus = TUS if tamam else ""
        hazir.set()
        m = wintypes.MSG()
        while tamam and u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            if m.message == _WM_HOTKEY:
                self.basildi.emit()
        if tamam:
            u.UnregisterHotKey(None, 1)

    def birak(self):
        if self._is and self._is.is_alive():
            import ctypes
            ctypes.WinDLL("user32").PostThreadMessageW(self._no, _WM_QUIT, 0, 0)
            self._is.join(1)


_gosterge = None


def ekranda_goster(_simge, metin, sure=1300):
    """Ekranın altında kısa süre görünen yazı. Tıklamayı ve klavyeyi almaz."""
    global _gosterge
    if _gosterge is None:
        b = Qt.WindowType
        _gosterge = QLabel(None, b.ToolTip | b.FramelessWindowHint | b.WindowStaysOnTopHint
                           | b.WindowTransparentForInput | b.WindowDoesNotAcceptFocus)
        _gosterge.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        _gosterge.setStyleSheet("background: #28233f; color: #f4f1ff; border: 2px solid #463d6b;"
                                "font-size: 18px; font-weight: 600; padding: 14px 24px;")
        _gosterge.zaman = QTimer(_gosterge)
        _gosterge.zaman.setSingleShot(True)
        _gosterge.zaman.timeout.connect(_gosterge.hide)
    _gosterge.setText(metin)
    _gosterge.adjustSize()
    ekran = QGuiApplication.primaryScreen()
    if ekran:
        r = ekran.availableGeometry()
        _gosterge.move(r.center().x() - _gosterge.width() // 2, r.bottom() - _gosterge.height() - 60)
    _gosterge.show()
    _gosterge.zaman.start(sure)


def _komut():
    if getattr(sys, "frozen", False):
        return subprocess.list2cmdline([sys.executable, "--gizli"])
    return subprocess.list2cmdline([str(Path(sys.executable).with_name("pythonw.exe")),
                                    str(Path(__file__).resolve().parent.parent / "windows" / "baslat.py"), "--gizli"])


def acik_mi(ad="Kulak"):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CALISTIR) as k:
            return bool(winreg.QueryValueEx(k, ad)[0])
    except OSError:
        return False


def ayarla(acik, ad="Kulak"):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _CALISTIR, 0, winreg.KEY_SET_VALUE) as k:
        if acik:
            winreg.SetValueEx(k, ad, 0, winreg.REG_SZ, _komut())
        else:
            try:
                winreg.DeleteValue(k, ad)
            except FileNotFoundError:
                pass
