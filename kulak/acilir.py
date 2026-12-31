"""Açılır pencereler: seyrek değiştirilen efektler ve ses paneli."""

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QToolButton, QVBoxLayout, QWidget)

from . import panel_sesleri, sistem
from .parcalar import Anahtar, Kaydirici, emoji_simge, imlecle, sonuk


class _Acilir(QDialog):
    def __init__(self, ust, cihaz, baslik, renk):
        super().__init__(ust)
        self.cihaz = cihaz
        self.setWindowTitle(baslik)
        self.setProperty("renk", renk)
        self.d = QVBoxLayout(self)
        self.d.setContentsMargins(22, 18, 22, 18)
        self.d.setSpacing(14)
        b = QLabel(baslik)
        b.setTextFormat(Qt.TextFormat.PlainText)
        b.setProperty("baslik", renk)
        f = b.font()
        f.setPointSizeF(f.pointSizeF() * 1.35)
        b.setFont(f)
        self.d.addWidget(b)

    def showEvent(self, olay):
        for d in self.findChildren(QPushButton):
            d.setAutoDefault(False)  # Enter tuşu istenmeden bir düğmeye basmasın
        super().showEvent(olay)

    def _uyari(self, metin):
        if metin:
            self.d.addWidget(sonuk(metin))


class EfektPenceresi(_Acilir):
    degisti = Signal(dict)  # ad -> [açık, güç]

    def __init__(self, ust, cihaz, etiket, tanimlar, ayarlar, renk, sorun=""):
        super().__init__(ust, cihaz, f"{etiket} efektleri", renk)
        self.setMinimumWidth(460)
        self._tanimlar = tanimlar
        self.satirlar = {}
        self._uyari(sorun)
        for ad, e in tanimlar.items():
            acik, guc = ayarlar.get(ad, (False, e.guc or 50))
            kutu = QWidget()
            g = QVBoxLayout(kutu)
            g.setContentsMargins(0, 0, 0, 0)
            g.setSpacing(4)
            anahtar = Anahtar(e.baslik, renk)
            anahtar.setChecked(acik)
            kaydirici = None
            satir = QHBoxLayout()
            satir.addWidget(anahtar)
            satir.addStretch()
            g.addLayout(satir)
            g.addWidget(sonuk(e.aciklama))
            if e.guc is not None:
                kaydirici = Kaydirici(1, 100, f"{e.baslik} gücü")
                kaydirici.setValue(guc)
                kaydirici.setEnabled(acik)
                yuzde = QLabel(f"%{guc}")
                yuzde.setMinimumWidth(self.fontMetrics().horizontalAdvance("%100 "))
                yuzde.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                kaydirici.valueChanged.connect(lambda v, y=yuzde: (y.setText(f"%{v}"), self._bildir()))
                anahtar.toggled.connect(kaydirici.setEnabled)
                satir = QHBoxLayout()
                satir.addWidget(QLabel("Güç"))
                satir.addWidget(kaydirici, 1)
                satir.addWidget(yuzde)
                g.addLayout(satir)
            anahtar.toggled.connect(self._bildir)
            if sorun and ad != "yanki":  # yankı engelleme kendi eklentimizi kullanmaz
                kutu.setEnabled(False)
            self.satirlar[ad] = (anahtar, kaydirici)
            self.d.addWidget(kutu)
        kapat = QPushButton("Tamam")
        kapat.clicked.connect(self.accept)
        self.d.addWidget(kapat, 0, Qt.AlignmentFlag.AlignRight)

    def _bildir(self):
        self.degisti.emit({ad: [a.isChecked(), k.value() if k else 50] for ad, (a, k) in self.satirlar.items()})


# Yalnızca CC0 (serbestçe kullanılabilen) sesler, en çok indirilenler önce
SES_SITESI = QUrl("https://freesound.org/search/?q=&f=license%3A%22Creative+Commons+0%22&s=Downloads+%28most+first%29")


class PanelPenceresi(_Acilir):
    calindi = Signal(str, int, bool)  # ses adı, güç, bana da çal
    durduruldu = Signal()
    SUTUN = 3

    def __init__(self, ust, cihaz, sorun=""):
        super().__init__(ust, cihaz, "Ses paneli", "pembe")
        self.setMinimumWidth(460)
        self.d.addWidget(sonuk("Bir sese basınca mikrofonunu kullanan uygulamadaki herkes duyar."))
        self._uyari(sorun)
        self.izgara = QGridLayout()
        self.izgara.setSpacing(8)
        self.d.addLayout(self.izgara)
        self.dugmeler = {}

        self.guc = Kaydirici(1, 100, "Ses paneli düzeyi")
        self.guc.setValue(60)
        satir = QHBoxLayout()
        satir.addWidget(QLabel("Düzey"))
        satir.addWidget(self.guc, 1)
        self.d.addLayout(satir)
        self.bana = Anahtar("Bana da çal", "pembe")
        self.bana.setChecked(True)
        self.d.addWidget(self.bana)

        satir = QHBoxLayout()
        dur = QPushButton("Durdur")
        dur.clicked.connect(self.durduruldu)
        ekle = QPushButton("Ses ekle…")
        ekle.clicked.connect(self._ekle)
        self.sil = QPushButton("Ses sil")
        self.sil.setCheckable(True)
        self.sil.setToolTip("Açıkken, eklediğin bir sese basınca onu siler")
        self.sil.toggled.connect(self._doldur)
        for w in (dur, ekle, self.sil):
            satir.addWidget(w)
        satir.addStretch()
        self.d.addLayout(satir)

        self.bul = QPushButton("Freesound'da ses bul")
        self.bul.setProperty("vurgulu", True)
        self.bul.setIcon(emoji_simge("🔎"))
        self.bul.setToolTip("Tarayıcıda freesound.org'u açar")
        self.bul.clicked.connect(self._site_ac)
        self.d.addWidget(self.bul, 0, Qt.AlignmentFlag.AlignLeft)
        self.d.addWidget(sonuk("Beğendiğin sesi siteden indir, sonra “Ses ekle…” ile seç. "
                               "İndirmek için siteye ücretsiz üye olman gerekir."))
        self._sorun = bool(sorun)
        self._doldur()

    def _doldur(self):
        for b in self.dugmeler.values():
            b.hide()
            b.deleteLater()
        self.dugmeler = {}
        ekli = panel_sesleri.kullanici_sesleri()
        siliniyor = self.sil.isChecked()
        for i, ad in enumerate([*panel_sesleri.HAZIR, *ekli]):
            b = QToolButton()
            simge = panel_sesleri.HAZIR[ad][0] if ad in panel_sesleri.HAZIR else "🗑️" if siliniyor else "🎧"
            b.setIcon(emoji_simge(simge))
            b.setIconSize(QSize(30, 30))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setText(b.fontMetrics().elidedText(ad, Qt.TextElideMode.ElideRight, 115))
            b.setToolTip(ad)
            b.setAccessibleName(ad)
            b.setMinimumSize(130, 72)
            b.setEnabled(not self._sorun and (not siliniyor or ad in ekli))
            b.clicked.connect(lambda _=False, a=ad: self._basildi(a))
            self.izgara.addWidget(b, i // self.SUTUN, i % self.SUTUN)
            self.dugmeler[ad] = b
        imlecle(self)
        self.sil.setVisible(bool(ekli) or siliniyor)

    def _basildi(self, ad):
        if not self.sil.isChecked():
            self.calindi.emit(ad, self.guc.value(), self.bana.isChecked())
        elif QMessageBox.question(self, "Sesi sil", f"“{ad}” panelden silinsin mi? Asıl dosyan yerinde kalır.") \
                == QMessageBox.StandardButton.Yes:
            panel_sesleri.sil(ad)
            self.sil.setChecked(False)

    def _site_ac(self):
        if not QDesktopServices.openUrl(SES_SITESI):
            QMessageBox.warning(self, "Tarayıcı açılamadı", "Tarayıcında freesound.org adresini aç.")

    def _ekle(self):
        dosya, _ = QFileDialog.getOpenFileName(self, "Ses ekle (ilk 15 saniyesi alınır)", "",
                                               "Ses dosyaları (*.mp3 *.wav *.ogg *.opus *.flac *.m4a *.webm *.mp4)")
        if dosya:
            try:
                panel_sesleri.ekle(dosya)
            except (panel_sesleri.SesDosyasiHatasi, OSError) as e:
                QMessageBox.warning(self, "Ses eklenemedi", str(e))
            self._doldur()


APO_SITESI = QUrl("https://sourceforge.net/projects/equalizerapo/files/latest/download")


class YardimPenceresi(_Acilir):
    """Windows'ta filtreler için gereken Equalizer APO'yu kurdurur ya da cihazda açtırır."""

    hata = Signal(str)

    def __init__(self, ust, sorun, etiket):
        kur = sorun == "kur"
        super().__init__(ust, None, "Equalizer APO'yu kur" if kur else "Equalizer APO'yu aç", "yesil")
        self.setFixedWidth(500)
        self.d.addWidget(sonuk("Windows, bir programın sese efekt katmasına kendiliğinden izin vermez. "
                               "Equalizer APO bu işi yapan ücretsiz ve açık kaynaklı bir programdır; Kulak onu kendisi yönetir."))
        isaretle = ("Listede kulaklığını “Playback devices”, mikrofonunu “Capture devices” bölümünden işaretle." if kur
                    else f"Açılan listede “{etiket}” cihazını işaretle. Kulaklığın “Playback devices”, mikrofonun "
                         "“Capture devices” bölümündedir.")
        adimlar = (["Aşağıdaki düğmeyle siteyi aç, inen dosyayı çalıştır. Soruları olduğu gibi geç.", isaretle]
                   if kur else ["Aşağıdaki düğmeye bas ve yönetici iznine “Evet” de.", isaretle])
        for i, a in enumerate([*adimlar, "Bilgisayarı yeniden başlat, sonra Kulak'ı aç."], 1):
            y = QLabel(f"{i}. {a}")
            y.setTextFormat(Qt.TextFormat.PlainText)
            y.setWordWrap(True)
            self.d.addWidget(y)
        satir = QHBoxLayout()
        satir.addStretch()
        kapat = QPushButton("Kapat")
        kapat.clicked.connect(self.reject)
        self.ac = QPushButton("İndirme sayfasını aç" if kur else "Cihaz listesini aç")
        self.ac.setProperty("vurgulu", True)
        self.ac.clicked.connect(self._site if kur else self._liste)
        satir.addWidget(kapat)
        satir.addWidget(self.ac)
        self.d.addLayout(satir)

    def _site(self):
        if not QDesktopServices.openUrl(APO_SITESI):
            self.hata.emit("Tarayıcı açılamadı. sourceforge.net/projects/equalizerapo adresini elle aç.")
        self.accept()

    def _liste(self):
        if not sistem.cihaz_secici_ac():
            self.hata.emit("Cihaz listesi açılamadı. Başlat menüsünden “Equalizer APO Device Selector”ı aç.")
        self.accept()
