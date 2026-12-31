import argparse
import os
import signal
import sys

from PySide6.QtCore import QDir, QLockFile, QStandardPaths, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from .arayuz import Pencere
from .baslangic import menuye_ekle
from .kisayol import Kisayol
from .tepsi import Tepsi


def main():
    secenek = argparse.ArgumentParser(prog="kulak", description="Kulaklık ve mikrofon yönetimi")
    secenek.add_argument("--gizli", action="store_true", help="pencereyi açmadan tepside başlat")
    secenek.add_argument("--menuye-ekle", action="store_true", help="uygulama menüsüne ekle ve çık")
    args = secenek.parse_args()
    if args.menuye_ekle:
        menuye_ekle()
        print("Kulak uygulama menüsüne eklendi.")
        return 0
    kimlik = os.environ.get("KULAK_KIMLIK", "kulak")  # denemeler açık olan Kulak'a karışmasın diye

    uyg = QApplication(sys.argv[:1])
    uyg.setApplicationName("kulak")
    uyg.setApplicationDisplayName("Kulak")
    uyg.setDesktopFileName("kulak")  # görev çubuğu simgeyi bununla bulur
    uyg.setQuitOnLastWindowClosed(False)

    # Tek kopya: iki Kulak aynı kulaklığa ekolayzeri iki kez uygulardı
    klasor = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.RuntimeLocation) or QDir.tempPath()
    kilit = QLockFile(f"{klasor}/{kimlik}.lock")
    kilit.setStaleLockTime(0)
    if not kilit.tryLock(100):
        s = QLocalSocket()
        s.connectToServer(f"{klasor}/{kimlik}.sock")
        if not s.waitForConnected(1000):
            QMessageBox.information(None, "Kulak", "Kulak zaten açık. Açık olan pencereyi kullan.")
        return 0

    pencere = Pencere()
    pencere.kapandi.connect(uyg.quit)

    QLocalServer.removeServer(f"{klasor}/{kimlik}.sock")  # çökmeden kalan eski soket
    sunucu = QLocalServer()
    sunucu.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    sunucu.newConnection.connect(lambda: (sunucu.nextPendingConnection().close(), pencere.one_getir()))
    sunucu.listen(f"{klasor}/{kimlik}.sock")

    kisayol = Kisayol(kimlik)
    kisayol.kaydol()
    tepsi_var = QSystemTrayIcon.isSystemTrayAvailable()
    pencere.arka_planda = tepsi_var or args.gizli
    tepsi = Tepsi(pencere, kisayol)
    if not args.gizli:
        pencere.show()

    # Terminalden ya da oturum kapanırken sonlandırılınca süreçler düzgün dursun
    for s in (signal.SIGINT, signal.SIGTERM):
        signal.signal(s, lambda *_: pencere.cik())
    nabiz = QTimer()
    nabiz.setInterval(300)
    nabiz.timeout.connect(lambda: None)
    nabiz.start()

    sonuc = uyg.exec()
    kisayol.birak()
    tepsi.simge.hide()
    sunucu.close()
    return sonuc


sys.exit(main())
