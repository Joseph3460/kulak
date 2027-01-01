"""Windows'ta genel kısayol, ekran göstergesi ve oturum açılınca başlatma."""

import subprocess
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel

from .tuslar import Kisayollar, windows_kodu

_YINELEME_YOK = 0x4000  # basılı tutunca bir kez
_WM_HOTKEY, _WM_QUIT = 0x0312, 0x0012
_CALISTIR = r"Software\Microsoft\Windows\CurrentVersion\Run"


class Kisayol(Kisayollar):
    """Tuşları kendi iş parçacığında bekler; pencere mesajlarını yavaşlatmaz. Liste değişince yeniden kurulur."""

    varsayilan = "Ctrl+Shift+F9"

    def _baslat(self):
        self._bagli, self._is, self._no = {}, None, None
        return True

    def _bagla(self, eylem, tus):
        kod = windows_kodu(tus)
        if not kod:
            return False
        self._bagli[eylem] = kod
        if eylem in self._yenile():  # Windows ya da başka program kullanıyor
            del self._bagli[eylem]
            self._yenile()
            return False
        return True

    def _birak(self, eylem):
        if self._bagli.pop(eylem, None):
            self._yenile()

    def _yenile(self):
        """Bütün tuşları yeniden bağlar, bağlanamayanları döndürür."""
        if self._is:
            import ctypes
            ctypes.WinDLL("user32").PostThreadMessageW(self._no, _WM_QUIT, 0, 0)
            self._is.join(2)
            self._is = None
        olmayan, hazir = set(), threading.Event()
        if self._bagli:
            self._is = threading.Thread(target=self._bekle, args=(list(self._bagli.items()), olmayan, hazir),
                                        name="kulak-kisayol", daemon=True)
            self._is.start()
            hazir.wait(2)
        return olmayan

    def _bekle(self, liste, olmayan, hazir):
        import ctypes
        from ctypes import wintypes
        u = ctypes.WinDLL("user32")
        self._no = ctypes.WinDLL("kernel32").GetCurrentThreadId()
        m = wintypes.MSG()
        u.PeekMessageW(ctypes.byref(m), None, 0, 0, 0)  # ileti kuyruğunu kurar, yoksa erken gelen kapatma kaybolur
        for no, (eylem, (bayrak, vk)) in enumerate(liste, 1):
            if not u.RegisterHotKey(None, no, bayrak | _YINELEME_YOK, vk):
                olmayan.add(eylem)
        hazir.set()
        while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
            if m.message == _WM_HOTKEY and m.wParam <= len(liste):
                self.basildi.emit(liste[m.wParam - 1][0])
        for no in range(1, len(liste) + 1):
            u.UnregisterHotKey(None, no)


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
