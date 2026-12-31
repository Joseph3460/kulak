"""Sistem tepsisi simgesi ve menüsü."""

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from . import sistem, tema
from .sistem import ekranda_goster


class Tepsi(QObject):
    def __init__(self, pencere, kisayol):
        super().__init__(pencere)
        self.p, self.kisayol = pencere, kisayol
        self.simge = QSystemTrayIcon(self)
        self.menu = QMenu()
        ac = self.menu.addAction("Kulak'ı göster")
        ac.triggered.connect(pencere.one_getir)
        self.menu.addSeparator()
        self.sustur = QAction("Mikrofonu sustur" + (f" ({kisayol.tus})" if kisayol.tus else ""), self.menu)
        self.sustur.setCheckable(True)
        self.sustur.triggered.connect(self.mikrofon)
        self.menu.addAction(self.sustur)
        self.cikis = QAction("Kulaklığı sustur", self.menu)
        self.cikis.setCheckable(True)
        self.cikis.triggered.connect(self.cikisi_sustur)
        self.menu.addAction(self.cikis)
        self.profil_menu = self.menu.addMenu("Profil")
        self.profil_menu.aboutToShow.connect(self._profilleri_doldur)
        self._profilleri_doldur()
        self.menu.addSeparator()
        self.baslangic = self.menu.addAction("Oturum açılınca başlat")
        self.baslangic.setCheckable(True)
        self.baslangic.setChecked(sistem.acik_mi())
        self.baslangic.triggered.connect(self._baslangic)
        self.menu.addAction("Kulak'ı kapat").triggered.connect(pencere.cik)
        self.simge.setContextMenu(self.menu)
        self.simge.activated.connect(self._tiklandi)
        kisayol.basildi.connect(self.mikrofon)
        pencere.mikrofon_degisti.connect(self.mikrofon_goster)
        pencere.gizlendi.connect(self._gizlendi)
        pencere.cikis_degisti.connect(self.cikis_goster)
        self.mikrofon_goster(None)
        self.cikis_goster(None, True)
        self.simge.show()

    def _tiklandi(self, neden):
        if neden == QSystemTrayIcon.ActivationReason.Trigger:
            self.p.close() if self.p.isVisible() else self.p.one_getir()
        elif neden == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.mikrofon()

    def mikrofon(self):
        sessiz = self.p.mikrofonu_sustur()
        if sessiz is None:
            self.sustur.setChecked(False)
            ekranda_goster("microphone-sensitivity-muted", "Mikrofon bulunamadı")
        else:
            ekranda_goster(f"microphone-sensitivity-{'muted' if sessiz else 'high'}",
                           "Mikrofon kapalı" if sessiz else "Mikrofon açık")

    def cikisi_sustur(self):
        sessiz = self.p.cikisi_sustur()
        if sessiz is not None:
            ad = "Kulaklık" if self.cikis.text().startswith("Kulak") else "Hoparlör"
            ekranda_goster(f"audio-volume-{'muted' if sessiz else 'high'}", f"{ad} {'kapalı' if sessiz else 'açık'}")

    def cikis_goster(self, sessiz, kulaklik):
        self.cikis.setText("Kulaklığı sustur" if kulaklik else "Hoparlörü sustur")
        self.cikis.setChecked(bool(sessiz))
        self.cikis.setEnabled(sessiz is not None)

    def mikrofon_goster(self, sessiz):
        self.simge.setIcon(tema.uygulama_simgesi(bool(sessiz)))
        self.simge.setToolTip("Kulak: mikrofon kapalı" if sessiz else "Kulak")
        self.sustur.setChecked(bool(sessiz))
        self.sustur.setEnabled(sessiz is not None)

    def _profilleri_doldur(self):
        self.profil_menu.clear()
        for ad in self.p.profil_adlari():
            self.profil_menu.addAction(ad).triggered.connect(lambda _=False, a=ad: self.p.profil_uygula(a))

    def _baslangic(self, acik):
        try:
            sistem.ayarla(acik)
        except OSError as e:
            self.baslangic.setChecked(sistem.acik_mi())
            self.simge.showMessage("Kulak", f"Başlangıç ayarı kaydedilemedi: {e.strerror}")

    def _gizlendi(self):
        if self.p.ayar_bayragi("tepsi_bildirildi"):
            return
        self.simge.showMessage("Kulak arka planda çalışıyor",
                               ("Ekolayzer ve gürültü engelleme sürüyor. " if sistem.FILTRE else
                                f"{self.kisayol.tus} ile mikrofonu susturabilirsin. " if self.kisayol.tus else "")
                               + "Tamamen kapatmak için tepsi simgesine sağ tıkla.",
                               tema.uygulama_simgesi())
