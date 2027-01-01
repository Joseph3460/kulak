"""Açılır pencereler: seyrek değiştirilen efektler ve ses paneli."""

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QScrollArea, QToolButton, QVBoxLayout, QWidget)

from . import panel_sesleri, sistem, tuslar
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
    ayar_degisti = Signal(int, bool)  # güç, bana da çal
    silindi = Signal(str)
    tus_istendi = Signal()
    SUTUN = 3

    def __init__(self, ust, cihaz, sorun="", ayar=(60, True), atamalar=None):
        super().__init__(ust, cihaz, "Ses paneli", "pembe")
        self.setMinimumWidth(460)
        self.d.addWidget(sonuk("Bir sese basınca mikrofonunu kullanan uygulamadaki herkes duyar."))
        self._uyari(sorun)
        self.izgara = QGridLayout()
        self.izgara.setSpacing(8)
        self.d.addLayout(self.izgara)
        self.dugmeler = {}
        self._atamalar = atamalar or {}

        self.guc = Kaydirici(1, 100, "Ses paneli düzeyi")
        self.guc.setValue(ayar[0])
        satir = QHBoxLayout()
        satir.addWidget(QLabel("Düzey"))
        satir.addWidget(self.guc, 1)
        self.d.addLayout(satir)
        self.bana = Anahtar("Bana da çal", "pembe")
        self.bana.setChecked(ayar[1])
        self.d.addWidget(self.bana)
        self.guc.valueChanged.connect(self._ayar_bildir)
        self.bana.toggled.connect(self._ayar_bildir)

        satir = QHBoxLayout()
        dur = QPushButton("Durdur")
        dur.clicked.connect(self.durduruldu)
        ekle = QPushButton("Ses ekle…")
        ekle.clicked.connect(self._ekle)
        self.sil = QPushButton("Ses sil")
        self.sil.setCheckable(True)
        self.sil.setToolTip("Açıkken, eklediğin bir sese basınca onu siler")
        self.sil.toggled.connect(self._doldur)
        self.tus_d = QPushButton("Tuş ata…")
        self.tus_d.setToolTip("Seslere klavye kısayolu ver")
        self.tus_d.setVisible(atamalar is not None)
        self.tus_d.clicked.connect(self.tus_istendi)
        for w in (dur, ekle, self.tus_d, self.sil):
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
            tus = self._atamalar.get(tuslar.ses_eylemi(ad), "")
            b.setText("\n".join(b.fontMetrics().elidedText(y, Qt.TextElideMode.ElideRight, 115) for y in (ad, tuslar.yazi(tus)) if y))
            b.setToolTip(f"{ad} ({tuslar.yazi(tus)})" if tus else ad)
            b.setAccessibleName(ad)
            b.setMinimumSize(130, 92 if any(e.startswith(tuslar.SES) for e in self._atamalar) else 72)
            b.setEnabled(not self._sorun and (not siliniyor or ad in ekli))
            b.clicked.connect(lambda _=False, a=ad: self._basildi(a))
            self.izgara.addWidget(b, i // self.SUTUN, i % self.SUTUN)
            self.dugmeler[ad] = b
        imlecle(self)
        self.sil.setVisible(bool(ekli) or siliniyor)

    def _ayar_bildir(self):
        self.ayar_degisti.emit(self.guc.value(), self.bana.isChecked())

    def _basildi(self, ad):
        if not self.sil.isChecked():
            self.calindi.emit(ad, self.guc.value(), self.bana.isChecked())
        elif QMessageBox.question(self, "Sesi sil", f"“{ad}” panelden silinsin mi? Asıl dosyan yerinde kalır.") \
                == QMessageBox.StandardButton.Yes:
            panel_sesleri.sil(ad)
            self.silindi.emit(ad)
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


class TusDugmesi(QPushButton):
    """Basınca yeni tuşu bekler. Esc vazgeçer."""

    basladi = Signal()
    bitti = Signal(str)  # yeni tuş; vazgeçilirse boş
    uyari = Signal(str)

    def __init__(self, ad):
        super().__init__()
        self._ad, self._tus = ad, ""
        self.bekliyor = False
        self.setMinimumWidth(190)
        self.setCheckable(True)
        self.clicked.connect(lambda: self._dur("") if self.bekliyor else self._basla())
        self.goster("")

    def goster(self, tus):
        self._tus = tus
        self.setText(tuslar.yazi(tus) or "Tuş ata")
        self.setProperty("bos", not tus)
        self.style().unpolish(self)
        self.style().polish(self)
        self.setAccessibleName(f"{self._ad}: {tus or 'tuş yok'}")
        self.setToolTip("Değiştirmek için bas" if tus else "Tuş atamak için bas")

    def _basla(self):
        self.bekliyor = True
        self.setChecked(True)
        self.setText("Tuşlara bas…")
        self.setFocus()
        self.basladi.emit()

    def _dur(self, tus):
        self.bekliyor = False
        self.setChecked(False)
        self.goster(self._tus)
        self.bitti.emit(tus)

    def event(self, olay):
        if self.bekliyor and olay.type() in (olay.Type.ShortcutOverride, olay.Type.KeyPress, olay.Type.KeyRelease):
            olay.accept()  # Tab, boşluk ve Esc de bize gelsin
            if olay.type() == olay.Type.KeyPress and not olay.isAutoRepeat():
                self._basildi(olay)
            elif olay.type() == olay.Type.KeyRelease and not olay.isAutoRepeat():
                self.setText(self._yarim(olay.modifiers()))
            return True
        return super().event(olay)

    @staticmethod
    def _yarim(d):
        m = Qt.KeyboardModifier
        adlar = [ad for b, ad in ((m.MetaModifier, "Win" if sistem.WINDOWS else "Meta"), (m.ControlModifier, "Ctrl"), (m.AltModifier, "Alt"),
                                  (m.ShiftModifier, "Shift")) if d & b]
        return "+".join([*adlar, "…"]) if adlar else "Tuşlara bas…"

    def _basildi(self, olay):
        if olay.key() == Qt.Key.Key_Escape and not olay.modifiers():
            self._dur("")
            return
        tus, sorun = tuslar.coz(Qt.Key(olay.key()), olay.modifiers(), olay.text(), olay.nativeVirtualKey(), sistem.WINDOWS)
        if tus:
            self._dur(tus)
        else:
            self.setText(self._yarim(olay.modifiers()))
            self.uyari.emit(sorun)

    def focusOutEvent(self, olay):
        if self.bekliyor:
            self._dur("")
        super().focusOutEvent(olay)


class _TusSatiri(QWidget):
    def __init__(self, simge, ad):
        super().__init__()
        d = QHBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(10)
        resim = QLabel()
        resim.setPixmap(emoji_simge(simge).pixmap(24, 24))
        yazi = QLabel(self.fontMetrics().elidedText(ad, Qt.TextElideMode.ElideRight, 210))
        yazi.setTextFormat(Qt.TextFormat.PlainText)
        yazi.setToolTip(ad)
        self.dugme = TusDugmesi(ad)
        self.kaldir = QToolButton()
        self.kaldir.setText("✕")
        self.kaldir.setToolTip("Tuşu kaldır")
        self.kaldir.setAccessibleName(f"{ad} tuşunu kaldır")
        d.addWidget(resim)
        d.addWidget(yazi, 1)
        d.addWidget(self.dugme)
        d.addWidget(self.kaldir)

    def goster(self, tus, calisiyor):
        self.dugme.goster(tus)
        self.dugme.setEnabled(calisiyor)
        self.kaldir.setEnabled(calisiyor and bool(tus))


class KisayolPenceresi(_Acilir):
    """Her satır bir iş: düğmeye bas, yeni tuşlara bas, bitti."""

    def __init__(self, ust, kisayol):
        super().__init__(ust, None, "Kısayollar", "yesil")
        self.k = kisayol
        self.setMinimumWidth(540)
        self.d.addWidget(sonuk("Değiştirmek istediğin satırdaki düğmeye, sonra klavyende yeni tuşlara bas. "
                               "Vazgeçmek için Esc. Kısayollar oyundayken ve Kulak tepsideyken de çalışır."))
        self.mesaj = QLabel()
        self.mesaj.setTextFormat(Qt.TextFormat.PlainText)
        self.mesaj.setWordWrap(True)
        self.mesaj.setObjectName("bilgi")
        self.mesaj.setMinimumHeight(2 * self.fontMetrics().lineSpacing() + 18)  # yazı gelince satırlar kaymasın
        liste = QWidget()
        liste.setObjectName("ic")
        self._liste = QVBoxLayout(liste)
        self._liste.setContentsMargins(0, 0, 10, 0)
        self._liste.setSpacing(8)
        self.satirlar = {}
        self._baslik("Susturma", "yesil")
        self._satir(tuslar.MIKROFON, "🎤", "Mikrofonu sustur / aç")
        self._satir(tuslar.CIKIS, "🎧", "Kulaklığı sustur / aç")
        self._baslik("Ses efektleri", "pembe")
        for ad in (*panel_sesleri.HAZIR, *panel_sesleri.kullanici_sesleri()):
            self._satir(tuslar.ses_eylemi(ad), panel_sesleri.HAZIR.get(ad, ("🎧",))[0], ad)
        self._satir(tuslar.DUR, "⏹️", "Çalan sesi durdur")
        self._liste.addStretch()
        kaydir = QScrollArea()
        kaydir.setWidgetResizable(True)
        kaydir.setFrameShape(QFrame.Shape.NoFrame)
        kaydir.setWidget(liste)
        kaydir.setMinimumHeight(min(470, liste.sizeHint().height() + 4))
        self.d.addWidget(kaydir, 1)
        self.d.addWidget(self.mesaj)
        tamam = QPushButton("Tamam")
        tamam.clicked.connect(self.accept)
        self.d.addWidget(tamam, 0, Qt.AlignmentFlag.AlignRight)
        self.k.degisti.connect(self._yenile)
        self.finished.connect(self._kapandi)
        self._yenile()
        if not self.k.calisiyor:
            self.mesaj.setText(self.k.nerede)

    def _baslik(self, yazi, renk):
        b = QLabel(yazi)
        b.setProperty("baslik", renk)
        if self.satirlar:
            self._liste.addSpacing(8)
        self._liste.addWidget(b)

    def _satir(self, eylem, simge, ad):
        s = _TusSatiri(simge, ad)
        s.dugme.basladi.connect(self._basladi)
        s.dugme.uyari.connect(self.mesaj.setText)
        s.dugme.bitti.connect(lambda tus, e=eylem: self._bitti(e, tus))
        s.kaldir.clicked.connect(lambda _=False, e=eylem: self._ata(e, ""))
        self._liste.addWidget(s)
        self.satirlar[eylem] = s

    def _basladi(self):
        self.mesaj.clear()
        self.k.duraklat(True)

    def _bitti(self, eylem, tus):
        if tus:
            self._ata(eylem, tus)
        else:
            self.mesaj.clear()
        self.k.duraklat(False)

    def _ata(self, eylem, tus):
        self.mesaj.setText(self.k.ata(eylem, tus)[1])

    def _yenile(self):
        for e, s in self.satirlar.items():
            s.goster(self.k.tuslar.get(e, ""), self.k.calisiyor)

    def _kapandi(self):
        self.k.degisti.disconnect(self._yenile)
        self.k.duraklat(False)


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
