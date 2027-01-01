"""Ana pencere: solda çıkışlar, sağda mikrofonlar, mikrofonlu kulaklıkta aralarında kablo."""

import copy
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QFileInfo, QProcess, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFileIconProvider, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from . import denetim, efektler, gurultu, profiller, sistem, tema
from .acilir import EfektPenceresi, KisayolPenceresi, PanelPenceresi, YardimPenceresi
from .ayarlar import Ayarlar
from .cozumleyici import Cihaz, Durum, Tur, Uygulama
from .ekolayzer import BANTLAR, HAZIR, OZEL, SINIR, EkAyar
from .gurultu import SEVIYELER, GurultuAyar
from .panel_sesleri import var_mi as ses_var_mi, yukle as ses_yukle
from .parcalar import Anahtar, Kaydirici, emoji_simge, imlecle, koyu_mu, sonuk, tema_simgesi
from .pil import pil_bul
from .ses_degistirici import KENDI, SESLER
from .tuslar import DUR, SES
from .sohbet import SohbetDengesi
from .sinama import seviye, test_sesi

SES_SIMGESI = {KENDI: "🙂", "Kalın": "🐻", "İnce": "🐿️", "Robot": "🤖", "Telsiz": "📻"}

SIMGE = {
    Tur.KULAKLIK: "audio-headphones", Tur.HOPARLOR: "audio-speakers", Tur.EKRAN: "video-display",
    Tur.DIGER_CIKIS: "audio-card", Tur.KULAKLIK_MIKROFONU: "audio-headset",
    Tur.DAHILI_MIKROFON: "audio-input-microphone", Tur.HARICI_MIKROFON: "audio-input-microphone",
}
YEDEK_SIMGE = {Tur.KULAKLIK: "🎧", Tur.HOPARLOR: "🔊", Tur.EKRAN: "🖥️", Tur.DIGER_CIKIS: "🔈",
               Tur.KULAKLIK_MIKROFONU: "🎧", Tur.DAHILI_MIKROFON: "🎤", Tur.HARICI_MIKROFON: "🎤"}


class SeviyeCubugu(QWidget):
    PARCA = 28

    def __init__(self):
        super().__init__()
        self.setFixedHeight(12)
        self.deger = 0.0
        self.setAccessibleName("Mikrofon seviyesi")

    def goster(self, deger):
        self.deger = max(deger, self.deger - 0.06)  # hızlı yüksel, yavaş in
        self.update()

    def sifirla(self):
        self.deger = 0.0
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        r = tema.renkler(koyu_mu(self.window()))
        bos = QColor(r["oluk"])
        adim = self.width() / self.PARCA
        for i in range(self.PARCA):
            oran = (i + 1) / self.PARCA
            renk = bos
            if oran <= self.deger:
                renk = QColor(r["kirmizi"] if oran > 0.95 else r["sari"] if oran > 0.85 else r["pembe"])
            p.setBrush(renk)
            p.drawRoundedRect(QRectF(i * adim, 0, adim - 3, self.height()), 2, 2)


class Kablo(QWidget):
    """Aynı kulaklığın iki yarısını birleştiren çizim. İki sütunun arasını boydan boya kaplar."""

    def __init__(self, ciftler):
        super().__init__()
        self._ciftler = ciftler  # (sol kart, sağ kart)
        for k in {k for c in ciftler for k in c}:
            k.installEventFilter(self)
        self.setFixedWidth(44)
        self.setToolTip("Bu ikisi aynı kulaklığın parçaları")

    def eventFilter(self, _, olay):
        if olay.type() == olay.Type.Move:  # üstteki kart açılıp kapandı
            self.update()
        return False

    def uclar(self):
        return [tuple(k.y() - self.y() + 38 for k in c) for c in self._ciftler]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        r = tema.renkler(koyu_mu(self.window()))
        for sol, sag in self.uclar():
            yol = QPainterPath()
            yol.moveTo(0, sol)
            yol.cubicTo(w * 0.4, sol + 22, w * 0.6, sag + 22, w, sag)
            for renk, bas in ((r["yesil"], 0), (r["pembe"], w / 2)):
                p.setClipRect(QRectF(bas, 0, w / 2, self.height()))
                p.setPen(QPen(QColor(renk), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawPath(yol)


class EkolayzerPaneli(QWidget):
    degisti = Signal(object)  # EkAyar
    efekt_sayisi = Signal(int)

    def __init__(self, ayar: EkAyar, genis: bool):
        super().__init__()
        self._yukleniyor = True
        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        ust = QHBoxLayout()
        self.acik = Anahtar("Ekolayzer", "yesil")
        self.acik.toggled.connect(self._bildir)
        self.hazir = QComboBox()
        self.hazir.setAccessibleName("Hazır ekolayzer ayarı")
        self.hazir.addItems([*HAZIR, OZEL])
        self.hazir.textActivated.connect(self._hazir_sec)
        self.ayrinti = QToolButton()
        self.ayrinti.setText("Bantlar")
        self.ayrinti.setCheckable(True)
        self.ayrinti.setChecked(genis)
        ust.addWidget(self.acik)
        ust.addWidget(self.hazir, 1)
        ust.addWidget(self.ayrinti)
        d.addLayout(ust)
        self.govde = QWidget()
        g = QGridLayout(self.govde)
        g.setContentsMargins(0, 4, 0, 0)
        g.setHorizontalSpacing(0)
        g.setVerticalSpacing(2)
        kucuk = self.font()
        kucuk.setPointSizeF(kucuk.pointSizeF() * 0.85)
        self.bantlar, self._degerler = [], []
        for i, f in enumerate(BANTLAR):
            etiket = f"{f // 1000}k" if f >= 1000 else str(f)
            deger, ad = QLabel(), QLabel(etiket)
            for e in (deger, ad):
                e.setFont(kucuk)
                e.setAlignment(Qt.AlignmentFlag.AlignCenter)
            s = Kaydirici(-SINIR, SINIR, f"{etiket} hertz", Qt.Orientation.Vertical)
            s.setPageStep(3)
            s.setFixedHeight(110)
            s.valueChanged.connect(self._bant_oynadi)
            g.addWidget(deger, 0, i)
            g.addWidget(s, 1, i, Qt.AlignmentFlag.AlignHCenter)
            g.addWidget(ad, 2, i)
            g.setColumnStretch(i, 1)
            self.bantlar.append(s)
            self._degerler.append(deger)
        d.addWidget(self.govde)
        self.ayrinti.toggled.connect(self.govde.setVisible)
        self.govde.setVisible(genis)
        self.yukle(ayar)

    def efekt_degistir(self, ayarlar):
        self.efektler = ayarlar
        self.efekt_sayisi.emit(efektler.acik_sayisi(ayarlar))
        self._bildir()

    def yukle(self, ayar: EkAyar):
        self._yukleniyor = True
        self.efektler = copy.deepcopy(ayar.efektler)
        self.efekt_sayisi.emit(efektler.acik_sayisi(self.efektler))
        self.acik.setChecked(ayar.acik)
        self.hazir.setCurrentText(ayar.hazir)
        for s, k in zip(self.bantlar, ayar.kazanclar):
            s.setValue(round(k))
        self._yukleniyor = False
        self._goster()

    def _goster(self):
        for s, e in zip(self.bantlar, self._degerler):
            e.setText(f"{s.value():+d}" if s.value() else "0")
        for w in (self.hazir, self.govde):
            w.setEnabled(self.acik.isChecked())

    def _bant_oynadi(self):
        if not self._yukleniyor:
            self.hazir.setCurrentText(OZEL)
            self._bildir()

    def _hazir_sec(self, ad):
        if ad in HAZIR:
            self._yukleniyor = True
            for s, k in zip(self.bantlar, HAZIR[ad]):
                s.setValue(k)
            self._yukleniyor = False
        self._bildir()

    def _bildir(self):
        if self._yukleniyor:
            return
        self._goster()
        self.degisti.emit(EkAyar(self.acik.isChecked(), self.hazir.currentText(),
                                 [s.value() for s in self.bantlar], self.efektler))


class GurultuPaneli(QWidget):
    degisti = Signal(object)  # GurultuAyar
    efekt_sayisi = Signal(int)

    def __init__(self, ayar: GurultuAyar):
        super().__init__()
        self._yukleniyor = False
        dis = QVBoxLayout(self)
        dis.setContentsMargins(0, 0, 0, 0)
        dis.setSpacing(8)
        d = QHBoxLayout()
        dis.addLayout(d)
        self.acik = Anahtar("Gürültü engelleme", "pembe")
        self.acik.toggled.connect(self._bildir)
        self.seviye = QComboBox()
        self.seviye.setAccessibleName("Gürültü engelleme seviyesi")
        self.seviye.addItems(SEVIYELER)
        self.seviye.textActivated.connect(self._bildir)
        d.addWidget(self.acik)
        d.addWidget(self.seviye, 1)
        dis.addWidget(QLabel("Ses değiştirici"))
        satir = QHBoxLayout()
        satir.setSpacing(6)
        self.sesler = {}
        grup = QButtonGroup(self)
        for ad in (KENDI, *SESLER):
            b = QToolButton()
            b.setText("Kendim" if ad == KENDI else ad)
            b.setIcon(emoji_simge(SES_SIMGESI[ad]))
            b.setIconSize(QSize(26, 26))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setMinimumWidth(0)
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            b.setAccessibleName(ad)
            b.setToolTip(ad)
            b.setProperty("ses", True)
            b.clicked.connect(self._bildir)
            grup.addButton(b)
            satir.addWidget(b, 1)
            self.sesler[ad] = b
        dis.addLayout(satir)
        self.ses_uyari = sonuk()
        self.ses_uyari.hide()
        dis.addWidget(self.ses_uyari)
        self.yukle(ayar)
        self.kurulu_goster(gurultu.kurulu_mu())

    def kurulu_goster(self, kurulu):
        self.acik.setEnabled(kurulu)
        self.seviye.setEnabled(kurulu and self.acik.isChecked())
        self.setToolTip("Klavye, fan gibi arka plan seslerini keser" if kurulu
                        else f"Önce {gurultu.PAKET} paketini kur")

    def ses_durumu(self, sorun):
        """Ses değiştirici hazırsa boş, değilse nedeni."""
        for ad, b in self.sesler.items():
            b.setEnabled(not sorun or ad == KENDI)
        self.ses_uyari.setText(sorun)
        self.ses_uyari.setVisible(bool(sorun))

    def efekt_degistir(self, ayarlar):
        self.efektler = ayarlar
        self.efekt_sayisi.emit(efektler.acik_sayisi(ayarlar))
        self._bildir()

    def paneli_ac(self):
        """Ses panelinin mikrofona karışabilmesi için filtreyi hazır tutar."""
        if not self.panel:
            self.panel = True
            self._bildir()

    def yukle(self, ayar: GurultuAyar):
        self._yukleniyor = True
        self.efektler, self.panel = copy.deepcopy(ayar.efektler), ayar.panel
        self.efekt_sayisi.emit(efektler.acik_sayisi(self.efektler))
        self.sesler[ayar.ses].setChecked(True)
        self.acik.setChecked(ayar.acik)
        self.seviye.setCurrentText(ayar.seviye)
        self.seviye.setEnabled(ayar.acik)
        self._yukleniyor = False

    def _bildir(self):
        if not self._yukleniyor:
            self.seviye.setEnabled(self.acik.isChecked())
            ses = next(ad for ad, b in self.sesler.items() if b.isChecked())
            self.degisti.emit(GurultuAyar(self.acik.isChecked(), self.seviye.currentText(), ses,
                                          self.efektler, self.panel))


class Kart(QFrame):
    komut = Signal(str, list)  # (birleştirme anahtarı, pactl komutu)
    test_istendi = Signal(str, bool)
    olcum_istendi = Signal(str, bool)
    dinleme_istendi = Signal(str, bool)
    efekt_istendi = Signal(str)
    panel_istendi = Signal(str)
    yardim_istendi = Signal(str, str)  # (sorun, cihaz etiketi)

    def __init__(self, c: Cihaz, eq_ayar: EkAyar | None = None, eq_genis=False,
                 ge_ayar: GurultuAyar | None = None):
        super().__init__()
        self.c = c
        self._yukleniyor = False
        self.setObjectName("kart")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        self._kilit = QTimer(self)  # sürgü oynarken eski değeri basma
        self._kilit.setSingleShot(True)
        self._kilit.setInterval(500)
        self.setProperty("renk", "yesil" if c.cikis else "pembe")

        d = QVBoxLayout(self)
        d.setContentsMargins(16, 14, 16, 14)
        d.setSpacing(12)

        ust = QHBoxLayout()
        ust.setSpacing(12)
        simge = QLabel()
        simge.setPixmap(tema_simgesi(SIMGE[c.tur], YEDEK_SIMGE[c.tur]).pixmap(32, 32))
        ust.addWidget(simge)
        adlar = QVBoxLayout()
        adlar.setSpacing(1)
        self.ad = QLabel()
        self.ad.setTextFormat(Qt.TextFormat.PlainText)
        self.ad.setWordWrap(True)
        f = self.ad.font()
        f.setPointSizeF(f.pointSizeF() * 1.2)
        f.setBold(True)
        self.ad.setFont(f)
        self.alt = sonuk()
        adlar.addWidget(self.ad)
        adlar.addWidget(self.alt)
        ust.addLayout(adlar, 1)
        self.kullan = QPushButton()
        self.kullan.setObjectName("kullan")
        self.kullan.clicked.connect(lambda: self.komut.emit("varsayilan", denetim.varsayilan_komutu(self.c)))
        ust.addWidget(self.kullan, 0, Qt.AlignmentFlag.AlignTop)
        d.addLayout(ust)

        self.govde = QWidget()  # yalnızca kullanılan cihazda görünür
        d.addWidget(self.govde)
        d = QVBoxLayout(self.govde)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(12)
        izgara = QGridLayout()
        izgara.setHorizontalSpacing(10)
        izgara.setVerticalSpacing(10)
        izgara.setColumnStretch(1, 1)
        self.sustur = QToolButton()
        self.sustur.setCheckable(True)
        self.sustur.setObjectName("sustur")
        self.sustur.clicked.connect(self._sustur)
        self.ses = Kaydirici(0, denetim.CIKIS_EN_COK if c.cikis else sistem.MIKROFON_EN_COK, "Ses düzeyi")
        self.ses.valueChanged.connect(self._ses_degisti)
        self.yuzde = QLabel()
        self.yuzde.setMinimumWidth(self.fontMetrics().horizontalAdvance("%100 "))
        self.yuzde.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        izgara.addWidget(self.sustur, 0, 0)
        izgara.addWidget(self.ses, 0, 1)
        izgara.addWidget(self.yuzde, 0, 2)
        self.denge = None
        if c.cikis and c.denge is not None:
            self.denge = Kaydirici(-100, 100, "Sol sağ dengesi")
            # Denge ortadan iki yana gider; dolu şerit burada yanıltıcı olur
            self.denge.setObjectName("denge")
            self.denge.valueChanged.connect(self._ses_degisti)
            self.ortala = QToolButton()
            self.ortala.setText("Ortala")
            self.ortala.clicked.connect(lambda: self.denge.setValue(0))
            izgara.addWidget(QLabel("Denge"), 1, 0)
            izgara.addWidget(self.denge, 1, 1)
            izgara.addWidget(self.ortala, 1, 2)
        d.addLayout(izgara)

        self.sorun = ""
        self.sorun_kutusu = QWidget()
        sd = QHBoxLayout(self.sorun_kutusu)
        sd.setContentsMargins(0, 0, 0, 0)
        self.sorun_yazi = sonuk()
        self.sorun_d = QPushButton()
        self.sorun_d.setProperty("vurgulu", True)
        self.sorun_d.clicked.connect(lambda: self.yardim_istendi.emit(self.sorun, self.c.etiket))
        sd.addWidget(self.sorun_yazi, 1)
        sd.addWidget(self.sorun_d, 0, Qt.AlignmentFlag.AlignTop)
        self.sorun_kutusu.hide()
        d.addWidget(self.sorun_kutusu)
        self.eq = None
        if c.cikis and c.kanal_sayisi == 2:
            self.eq = EkolayzerPaneli(eq_ayar or EkAyar(), eq_genis)
            d.addWidget(self.eq)
        self.gurultu = None
        if not c.cikis:
            self.gurultu = GurultuPaneli(ge_ayar or GurultuAyar())
            d.addWidget(self.gurultu)

        dugmeler = QHBoxLayout()
        self.olc = self.dinle = self.cubuk = None
        if c.cikis:
            if c.kanal_sayisi == 2:
                for yazi, sag in (("Sol tarafı dene", False), ("Sağ tarafı dene", True)):
                    b = QPushButton(yazi)
                    b.clicked.connect(lambda _=False, s=sag: self.test_istendi.emit(self.c.ad, s))
                    dugmeler.addWidget(b)
        else:
            self.cubuk = SeviyeCubugu()
            self.cubuk.hide()
            d.addWidget(self.cubuk)
            self.olc = QPushButton("Mikrofonu dene")
            self.olc.setCheckable(True)
            self.olc.toggled.connect(self._olcum)
            self.dinle = QPushButton("Kendimi dinle")
            self.dinle.setCheckable(True)
            self.dinle.toggled.connect(lambda a: self.dinleme_istendi.emit(self.c.ad, a))
            dugmeler.addWidget(self.olc)
            dugmeler.addWidget(self.dinle)
        dugmeler.addStretch()
        d.addLayout(dugmeler)
        self.efekt_d = self.panel_d = None
        filtre = self.eq or self.gurultu
        if filtre:
            alt = QHBoxLayout() if self.gurultu else dugmeler
            self.efekt_d = QPushButton()
            self.efekt_d.setProperty("vurgulu", True)
            self.efekt_d.setIcon(emoji_simge("✨"))
            self.efekt_d.clicked.connect(lambda: self.efekt_istendi.emit(self.c.ad))
            alt.insertWidget(0 if self.gurultu else dugmeler.count() - 1, self.efekt_d)
            if self.gurultu:
                self.panel_d = QPushButton("Ses paneli")
                self.panel_d.setProperty("vurgulu", True)
                self.panel_d.setIcon(emoji_simge("🎵"))
                self.panel_d.clicked.connect(lambda: self.panel_istendi.emit(self.c.ad))
                alt.addWidget(self.panel_d)
                alt.addStretch()
                d.addLayout(alt)
            filtre.efekt_sayisi.connect(self._efekt_sayisi)
            self._efekt_sayisi(efektler.acik_sayisi(filtre.efektler))

        self.profil = None
        hedef = c.mikrofon_profili or c.muzik_profili
        if hedef:
            d.addWidget(sonuk("Bu kulaklığın mikrofonu kapalı. Açınca müzik kalitesi düşer."
                               if c.mikrofon_profili else
                               "Arama modu açık: mikrofon çalışıyor, müzik kalitesi düşük."))
            self.profil = QPushButton("Mikrofonu aç" if c.mikrofon_profili else "Müzik kalitesine dön")
            self.profil.clicked.connect(lambda: self.komut.emit("profil", denetim.profil_komutu(self.c, hedef)))
            d.addWidget(self.profil, 0, Qt.AlignmentFlag.AlignLeft)
        self.guncelle(c)

    def sorun_goster(self, sorun):
        """Windows'ta filtrelerin çalışması için eksik olan adım. Eksik yoksa boş."""
        filtre = self.eq or self.gurultu
        if not filtre or sorun == self.sorun:
            return
        self.sorun = sorun
        neler = "Ekolayzer ve efektler" if self.eq else "Gürültü engelleme, ses değiştirici ve ses paneli"
        yazi, dugme = {"kur": (f"{neler} için ücretsiz Equalizer APO programı gerekir.", "Nasıl kurarım?"),
                       "ac": (f"{neler} için Equalizer APO bu cihazda açılmalı.", "Nasıl açarım?"),
                       "yeniden": ("Equalizer APO az önce açıldı. Çalışması için bilgisayarı yeniden başlat.", ""),
                       }.get(sorun, ("", ""))
        self.sorun_yazi.setText(yazi)
        self.sorun_d.setText(dugme)
        self.sorun_d.setVisible(bool(dugme))
        self.sorun_kutusu.setVisible(bool(yazi))
        for w in (filtre, self.efekt_d, self.panel_d):
            if w:
                w.setEnabled(not dugme)

    def _efekt_sayisi(self, n):
        self.efekt_d.setText(f"Efektler ({n})" if n else "Efektler")

    def _olcum(self, acik):
        self.olc.setText("Denemeyi bitir" if acik else "Mikrofonu dene")
        self.cubuk.setVisible(acik)
        self.cubuk.sifirla()
        self.olcum_istendi.emit(self.c.ad, acik)

    def _ses_degisti(self):
        self.yuzde.setText(f"%{self.ses.value()}")
        if not self._yukleniyor:
            self._kilit.start()
            denge = self.denge.value() if self.denge else (self.c.denge or 0)
            self.komut.emit("ses", denetim.ses_komutu(self.c, self.ses.value(), denge))

    def _sustur(self, sessiz):
        self._sessiz_goster(sessiz)
        self.komut.emit("sessiz", denetim.sessiz_komutu(self.c, sessiz))

    def _sessiz_goster(self, sessiz):
        _sustur_dugmesi_goster(self.sustur, self.c.cikis, sessiz)

    def guncelle(self, c: Cihaz):
        self.c = c
        self.ad.setText(c.etiket)
        alt = (c.baglanti if c.etiket.startswith(c.tur.value) or c.etiket == "Kablolu kulaklık"
               else f"{c.tur.value}, {c.baglanti}")
        self.alt.setText(alt if c.pil is None else f"{alt}, pil %{c.pil}")
        self.kullan.setText("Kullanılıyor" if c.varsayilan else "Bunu kullan")
        self.kullan.setEnabled(not c.varsayilan)
        self.govde.setVisible(c.varsayilan)
        if self.olc and not c.varsayilan:  # görünmeyen mikrofon açık kalmasın
            self.olc.setChecked(False)
            self.dinle.setChecked(False)
        self._sessiz_goster(c.sessiz)
        surukleniyor = self.ses.isSliderDown() or (self.denge and self.denge.isSliderDown())
        if not surukleniyor and not self._kilit.isActive():
            self._yukleniyor = True
            self.ses.setValue(c.ses)
            if self.denge and c.denge is not None and c.ses:  # ses 0 iken denge okunamaz
                self.denge.setValue(c.denge)
            self._yukleniyor = False
            self.yuzde.setText(f"%{c.ses}")


def _sustur_dugmesi_goster(dugme, cikis, sessiz):
    on = "audio-volume" if cikis else "microphone-sensitivity"
    yedek = ("🔇" if sessiz else "🔊") if cikis else ("🚫" if sessiz else "🎤")
    dugme.setIcon(tema_simgesi(f"{on}-{'muted' if sessiz else 'high'}", yedek))
    dugme.setChecked(sessiz)
    ipucu = "Sesi aç" if sessiz else "Sesi kapat"
    dugme.setToolTip(ipucu)
    dugme.setAccessibleName(ipucu)


def _uygulama_simgesi(simge):
    if sistem.WINDOWS:  # simge programın dosya yoludur, içindeki simge kullanılır
        s = QFileIconProvider().icon(QFileInfo(simge))
        return emoji_simge("🎵") if s.isNull() else s
    return QIcon.fromTheme(simge, QIcon.fromTheme("applications-multimedia"))


class UygulamaSatiri(QWidget):
    komut = Signal(str, list)
    sohbet_secildi = Signal(bool)

    def __init__(self, u: Uygulama):
        super().__init__()
        self.u = u
        self.setProperty("renk", "yesil" if u.cikis else "pembe")
        self._yukleniyor = False
        self._kilit = QTimer(self)
        self._kilit.setSingleShot(True)
        self._kilit.setInterval(500)
        d = QGridLayout(self)
        d.setContentsMargins(0, 6, 0, 6)
        d.setHorizontalSpacing(10)
        d.setVerticalSpacing(6)
        d.setColumnStretch(2, 1)
        simge = QLabel()
        simge.setPixmap(_uygulama_simgesi(u.simge).pixmap(28, 28))
        d.addWidget(simge, 0, 0, 2, 1, Qt.AlignmentFlag.AlignVCenter)
        self.ad = QLabel(u.etiket)
        self.ad.setTextFormat(Qt.TextFormat.PlainText)
        self.ad.setMinimumWidth(0)
        self.ad.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.ad.setToolTip(u.etiket)
        ust = QHBoxLayout()
        ust.addWidget(self.ad, 1)
        self.hedef = QComboBox()
        self.hedef.setAccessibleName(f"{u.etiket} için cihaz")
        self.hedef.setToolTip("Bu uygulamanın kullandığı cihaz" + (
            ". Bazı uygulamalar yeni cihaza ancak yeniden açılınca geçer." if sistem.WINDOWS else ""))
        self.hedef.setMaximumWidth(190)
        self.hedef.activated.connect(self._tasi)
        self.sohbet = None
        if u.cikis:
            self.sohbet = QToolButton()
            self.sohbet.setIconSize(QSize(18, 18))
            self.sohbet.clicked.connect(lambda: self.sohbet_secildi.emit(not self._sohbet))
            ust.addWidget(self.sohbet)
            self.sohbet_goster(False)
        ust.addWidget(self.hedef)
        d.addLayout(ust, 0, 1, 1, 3)
        self.sustur = QToolButton()
        self.sustur.setCheckable(True)
        self.sustur.setObjectName("sustur")
        self.sustur.clicked.connect(self._sustur)
        self.ses = Kaydirici(0, 100, f"{u.etiket} ses düzeyi")
        self.ses.valueChanged.connect(self._ses_degisti)
        self.yuzde = QLabel()
        self.yuzde.setMinimumWidth(self.fontMetrics().horizontalAdvance("%100 "))
        self.yuzde.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        d.addWidget(self.sustur, 1, 1)
        d.addWidget(self.ses, 1, 2)
        d.addWidget(self.yuzde, 1, 3)

    def _ses_degisti(self, deger):
        self.yuzde.setText(f"%{deger}")
        if not self._yukleniyor:
            self._kilit.start()
            self.komut.emit("ses", denetim.uygulama_ses_komutlari(self.u, deger))

    def _sustur(self, sessiz):
        _sustur_dugmesi_goster(self.sustur, self.u.cikis, sessiz)
        self.komut.emit("sessiz", denetim.uygulama_sessiz_komutlari(self.u, sessiz))

    def sohbet_goster(self, sohbet):
        self._sohbet = sohbet
        self.sohbet.setIcon(emoji_simge("💬" if sohbet else "🎮"))
        self.sohbet.setToolTip("Sohbet uygulaması sayılıyor. Oyun saymak için bas." if sohbet
                               else "Oyun sayılıyor. Sohbet uygulaması saymak için bas.")
        self.sohbet.setAccessibleName(self.sohbet.toolTip())

    def _tasi(self):
        self.komut.emit("tasi", denetim.uygulama_tasi_komutlari(self.u, self.hedef.currentData()))

    def guncelle(self, u: Uygulama, cihazlar: list[Cihaz]):
        self.u = u
        _sustur_dugmesi_goster(self.sustur, u.cikis, u.sessiz)
        secenekler = [(c.etiket, c.ad) for c in cihazlar]
        if secenekler != [(self.hedef.itemText(i), self.hedef.itemData(i)) for i in range(self.hedef.count())]:
            self.hedef.clear()
            for etiket, ad in secenekler:
                self.hedef.addItem(etiket, ad)
        self.hedef.setCurrentIndex(self.hedef.findData(u.hedef))
        self.hedef.setVisible(len(secenekler) > 1)
        if not self.ses.isSliderDown() and not self._kilit.isActive():
            self._yukleniyor = True
            self.ses.setValue(u.ses)
            self._yukleniyor = False
            self.yuzde.setText(f"%{u.ses}")


class UygulamaPaneli(QWidget):
    """Uygulama listesi. Uygulamalar açılıp kapanırken yalnızca ilgili satır değişir."""

    komut = Signal(str, str, list)
    sohbet_secildi = Signal(str, bool)

    def __init__(self, baslik, bos_yazi, renk):
        super().__init__()
        self.satirlar: dict[str, UygulamaSatiri] = {}
        self.setProperty("renk", renk)
        self._d = QVBoxLayout(self)
        self._d.setContentsMargins(0, 0, 0, 0)
        self._d.setSpacing(4)
        b = QLabel(baslik)
        f = b.font()
        f.setPointSizeF(f.pointSizeF() * 1.2)
        b.setFont(f)
        b.setProperty("baslik", renk)
        self._d.addWidget(b)
        self.bos = sonuk(bos_yazi)
        self._d.addWidget(self.bos)
        self._d.addStretch()

    def goster(self, uygulamalar: list[Uygulama], cihazlar: list[Cihaz]):
        gelen = {u.anahtar: u for u in uygulamalar}
        for a in [a for a in self.satirlar if a not in gelen]:
            s = self.satirlar.pop(a)
            s.hide()
            s.deleteLater()
        for sira, u in enumerate(uygulamalar):
            if u.anahtar not in self.satirlar:
                s = UygulamaSatiri(u)
                imlecle(s)
                s.komut.connect(lambda tur, k, a=u.anahtar: self.komut.emit(a, tur, k))
                s.sohbet_secildi.connect(lambda v, a=u.anahtar: self.sohbet_secildi.emit(a, v))
                self.satirlar[u.anahtar] = s
                self._d.insertWidget(self._d.indexOf(self.bos) + 1 + sira, s)
            self.satirlar[u.anahtar].guncelle(u, cihazlar)
        self.bos.setVisible(not uygulamalar)


class Pencere(QWidget):
    durum_geldi = Signal(object)
    durum_yenilendi = Signal(object)
    hata_geldi = Signal(str)
    pil_geldi = Signal(list)
    ses_hazirlandi = Signal(str)  # boş: hazır, dolu: sorun
    mikrofon_degisti = Signal(object)  # True kapalı, False açık, None mikrofon yok
    cikis_degisti = Signal(object, bool)  # (kapalı mı ya da None, kulaklık mı)
    gizlendi = Signal()
    kapandi = Signal()

    def __init__(self, durum_al=sistem.durum_al, uygula=sistem.uygula, izle=True,
                 eq_baslat=None, ayarlar=None):
        super().__init__()
        self.setWindowTitle("Kulak")
        self.setObjectName("pencere")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._temala()
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._temala)
        self.setWindowIcon(tema.uygulama_simgesi())
        self.resize(960, 820)
        self._durum_al, self._uygula = durum_al, uygula
        self._isci = ThreadPoolExecutor(1)  # tek işçi: komutlar sırayla, pencere donmadan çalışır
        self._bekleyen = {}
        self._ayarlar = ayarlar or Ayarlar()
        self._eq, self._ge = sistem.filtre_yoneticileri(
            eq_baslat or (lambda _, metin: denetim.FiltreSureci(self, metin)))
        for yonetici, kayit in ((self._eq, self._ayarlar.ekolayzer()), (self._ge, self._ayarlar.gurultu())):
            for cihaz, a in kayit.items():
                if yonetici is self._ge:
                    a.ses = KENDI  # dünden kalan robot sesiyle görüşmeye girilmesin
                yonetici.ayarla(cihaz, a)
        self._ses_sorunu = "" if not izle or sistem.filtre_hazir_mi() else "Efektler hazırlanıyor…"
        self._eklenti_bekleniyor = bool(self._ses_sorunu)
        self._profiller = self._ayarlar.profiller()
        self.arka_planda = False  # True ise pencereyi kapatmak yalnızca gizler
        self._bitti = False
        self._piller = []
        self._panel = None  # ses paneli ilk açılışta kurulur
        self._onizleme = None
        self.acilir = self.kisayol = None
        self._mikrofon_sessiz = self._cikis_durumu = "bilinmiyor"
        self._susturulan = set()  # kısayolun kapattığı mikrofonlar
        self._profil_uygulaniyor = False
        self._eq_genis = set()  # bantları açık duran cihazlar
        self._kayit_zaman = QTimer(self)
        self._kayit_zaman.setSingleShot(True)
        self._kayit_zaman.setInterval(800)
        self._kayit_zaman.timeout.connect(self._kaydet)
        self.kartlar: dict[str, Kart] = {}
        self._yapi = None
        self._durum = Durum()
        self._olcum = self._dinleme = None  # (mikrofon adı, süreç[, kulaklık adı])

        d = QVBoxLayout(self)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(0)
        self.hata = QLabel()
        self.hata.setTextFormat(Qt.TextFormat.PlainText)
        self.hata.setWordWrap(True)
        self.hata.setObjectName("hata")
        self.hata.hide()
        d.addWidget(self.hata)
        kaydir = QScrollArea()
        kaydir.setWidgetResizable(True)
        kaydir.setFrameShape(QFrame.Shape.NoFrame)
        d.addWidget(kaydir)
        self._ic = QWidget()
        self._ic.setObjectName("ic")
        dis = QVBoxLayout(self._ic)
        dis.setContentsMargins(20, 18, 20, 20)
        dis.setSpacing(26)
        dis.addLayout(self._profil_cubugu())
        kartlar = QHBoxLayout()
        kartlar.setSpacing(0)
        dis.addLayout(kartlar)
        self._sol, self._orta, self._sag = (QVBoxLayout() for _ in range(3))
        for sutun, oran in ((self._sol, 1), (self._orta, 0), (self._sag, 1)):
            sutun.setSpacing(14)
            kartlar.addLayout(sutun, oran)
        paneller = QHBoxLayout()
        paneller.setSpacing(44)
        self.calan_panel = UygulamaPaneli("Ses çalan uygulamalar", "Şu an ses çalan uygulama yok.", "yesil")
        self.dinleyen_panel = UygulamaPaneli("Mikrofonu kullanan uygulamalar", "Şu an mikrofonunu kullanan uygulama yok.",
                                             "pembe")
        self._sohbet = SohbetDengesi(self._ayarlar.sohbet())
        self.calan_panel._d.insertLayout(1, self._sohbet_cubugu())
        self.calan_panel.sohbet_secildi.connect(self._sohbet_sec)
        for panel in (self.calan_panel, self.dinleyen_panel):
            panel.komut.connect(lambda a, tur, k, p=panel: self._uygulama_komutu(p, a, tur, k))
            paneller.addWidget(panel, 1)
        dis.addLayout(paneller)
        dis.addStretch(1)
        kaydir.setWidget(self._ic)
        imlecle(self)

        self._komut_zaman = QTimer(self)
        self._komut_zaman.setSingleShot(True)
        self._komut_zaman.setInterval(40)
        self._komut_zaman.timeout.connect(self._komutlari_gonder)
        self.durum_geldi.connect(self.goster)
        self.durum_yenilendi.connect(self._yerlestir)
        self.hata_geldi.connect(self._hata_goster)
        self._izleyici = None
        if izle:
            self._izleyici = sistem.Izleyici(self)
            self._izleyici.degisti.connect(self.yenile)
            self.yenile()
            self.pil_geldi.connect(self.pilleri_goster)
            pil_zaman = QTimer(self)
            pil_zaman.setInterval(60_000)
            pil_zaman.timeout.connect(self._pil_yenile)
            pil_zaman.start()
            self._pil_yenile()
            self.ses_hazirlandi.connect(self._ses_durumu)
            self._isci.submit(self._ses_hazirla)
            if sistem.WINDOWS:  # Equalizer APO dışarıdan kurulur ya da açılır
                sorun_zaman = QTimer(self)
                sorun_zaman.setInterval(3000)
                sorun_zaman.timeout.connect(self._sorunlari_goster)
                sorun_zaman.start()

    def _temala(self):
        self.setStyleSheet(tema.stil(koyu_mu(QApplication)))

    # --- arka planda çalışma, kısayol ve pil ---
    def one_getir(self):
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def _ses_hazirla(self):
        try:
            sistem.filtre_hazirla()
            self.ses_hazirlandi.emit("")
        except Exception as e:
            self.ses_hazirlandi.emit(str(e))

    def _ses_durumu(self, sorun):
        self._ses_sorunu = sorun
        if self._eklenti_bekleniyor:
            self._eklenti_bekleniyor = False
            self._filtre_denkle()
        self._panel_hazirla()
        for k in self.kartlar.values():
            if k.gurultu:
                k.gurultu.ses_durumu(sorun)

    def _pil_yenile(self):
        if self._bitti:
            return
        self._isci.submit(lambda: self.pil_geldi.emit(sistem.piller()))

    def pilleri_goster(self, liste):
        self._piller = liste
        self._pil_isle(self._durum)
        for c in self._durum.cikislar:
            self.kartlar[c.ad].guncelle(c)

    def _pil_isle(self, durum):
        for c in durum.cikislar:
            c.pil = pil_bul(c, self._piller)

    def mikrofonu_sustur(self):
        """Varsayılan mikrofonu ve uygulamaların o an dinlediklerini susturur ya da açar.

        Yeni durumu, mikrofon yoksa None döndürür.
        """
        hedefler = self._duyulan_mikrofonlar()
        if not hedefler:
            return None
        sessiz = not all(g.sessiz for g in hedefler)
        if sessiz:
            self._susturulan = {g.ad for g in hedefler if not g.sessiz}
        else:  # görüşme bu arada bittiyse onun mikrofonu kapalı kalmasın
            hedefler += [g for g in self._durum.girisler if g.ad in self._susturulan and g not in hedefler]
            self._susturulan = set()
        for g in hedefler:
            if g.sessiz != sessiz:
                self._sustur(g)
        return sessiz

    def _duyulan_mikrofonlar(self):
        dinlenen = {u.hedef for u in self._durum.dinleyenler}
        return [g for g in self._durum.girisler if g.varsayilan or g.ad in dinlenen]

    def cikisi_sustur(self):
        """Kullanılan kulaklığı ya da hoparlörü susturur ya da açar."""
        return self._sustur(self._kullanilan_cikis())

    def _kullanilan_cikis(self):
        return next((c for c in self._durum.cikislar if c.varsayilan), None)

    def _sustur(self, c):
        if not c:
            return None
        c.sessiz = not c.sessiz
        self.kartlar[c.ad].guncelle(c)
        self._komut_al(c.ad, "sessiz", denetim.sessiz_komutu(c, c.sessiz))
        self._sessizligi_bildir()
        return c.sessiz

    def _sessizligi_bildir(self):
        c = self._kullanilan_cikis()
        cikis = (c.sessiz if c else None, not c or c.tur is Tur.KULAKLIK)
        if cikis != self._cikis_durumu:
            self._cikis_durumu = cikis
            self.cikis_degisti.emit(*cikis)
        duyulan = self._duyulan_mikrofonlar()
        sessiz = all(g.sessiz for g in duyulan) if duyulan else None
        if sessiz != self._mikrofon_sessiz:
            self._mikrofon_sessiz = sessiz
            self.mikrofon_degisti.emit(sessiz)

    def ayar_bayragi(self, ad):
        """Bir kez gösterilecek bildirimler için: ilk soruşta False döner ve işaretler."""
        onceki = self._ayarlar.bayrak(ad)
        if not onceki:
            try:
                self._ayarlar.bayrak_koy(ad)
            except OSError:
                pass
        return onceki

    # --- açılır pencereler ---
    def _acilir_ac(self, w):
        if self.acilir:
            self.acilir.close()
        self.acilir = w
        w.finished.connect(lambda: self._acilir_kapandi(w))
        imlecle(w)
        w.show()

    def _acilir_kapandi(self, w):
        w.deleteLater()
        if self.acilir is w:
            self.acilir = None

    def _efekt_ac(self, ad):
        k = self.kartlar[ad]
        filtre = k.eq or k.gurultu
        w = EfektPenceresi(self, ad, k.c.etiket, efektler.KULAKLIK if k.eq else efektler.MIKROFON,
                           filtre.efektler, "yesil" if k.eq else "pembe", self._ses_sorunu)

        def degisti(ayarlar):
            guncel = self.kartlar.get(ad)  # kart bu arada yeniden kurulmuş olabilir
            if guncel:
                (guncel.eq or guncel.gurultu).efekt_degistir(ayarlar)
        w.degisti.connect(degisti)
        self._acilir_ac(w)

    def _sorunlari_goster(self):
        for ad, k in self.kartlar.items():
            k.sorun_goster(sistem.filtre_sorunu(ad))

    def _yardim_ac(self, sorun, etiket):
        w = YardimPenceresi(self, sorun, etiket)
        w.hata.connect(self._hata_goster)
        self._acilir_ac(w)

    # --- kısayollar ---
    def kisayollari_bagla(self, kisayol):
        """Kayıtlı tuşları etkinleştirir. Susturma tuşlarını tepsi, ses efektlerininkini pencere karşılar."""
        self.kisayol = kisayol
        kisayol.kaydol({e: t for e, t in self._ayarlar.tuslar().items()
                        if not e.startswith(SES) or ses_var_mi(e.removeprefix(SES))})
        kisayol.degisti.connect(self._tuslar_degisti)
        kisayol.basildi.connect(self._tusa_basildi)
        self.kisayol_d.show()
        self._panel_hazirla()

    def kisayollari_ac(self):
        self.one_getir()
        self._acilir_ac(KisayolPenceresi(self, self.kisayol))

    def _tuslar_degisti(self):
        try:
            self._ayarlar.yaz("tuslar", self.kisayol.tuslar)
        except OSError as e:
            self._hata_goster(f"Kısayollar kaydedilemedi: {e.strerror}")
        self._panel_hazirla()

    def _tusa_basildi(self, eylem):
        if eylem == DUR:
            self._panel_dur()
        elif eylem.startswith(SES) and self._panel_kur():
            self._panel_hazirla()
            self._panel_cal(eylem.removeprefix(SES), *self._panel_ayari())

    def _panel_hazirla(self):
        """Seslerden birinin tuşu varsa mikrofon filtresini önceden açar; ilk basışta ses kaçmasın."""
        if not self.kisayol or not any(e.startswith(SES) for e in self.kisayol.tuslar) or not self._panel_kur():
            return
        uygulaniyor, self._profil_uygulaniyor = self._profil_uygulaniyor, True  # seçili profil bırakılmasın
        for g in self._duyulan_mikrofonlar():
            if g.ad in self.kartlar:
                self.kartlar[g.ad].gurultu.paneli_ac()
        self._profil_uygulaniyor = uygulaniyor

    def _panel_kur(self):
        if not self._panel:
            self._panel = sistem.panel_ac(f"kulak-panel-{os.getpid()}-{id(self):x}")
        return bool(self._panel)

    def _panel_ayari(self):
        return self._ayarlar.panel()

    def _panel_ayarla(self, guc, bana):
        try:
            self._ayarlar.yaz("panel", [guc, bana])
        except OSError as e:
            self._hata_goster(f"Ayarlar kaydedilemedi: {e.strerror}")

    def _panel_ac(self, ad):
        if not self._panel_kur():
            self._hata_goster("Ses paneli açılamadı. Kulak'ı kapatıp yeniden aç.")
            return
        # Görüşmedeki uygulama başka bir mikrofon kullanıyor olabilir
        for m in {ad} | {g.ad for g in self._duyulan_mikrofonlar()}:
            if m in self.kartlar:
                self.kartlar[m].gurultu.paneli_ac()
        w = PanelPenceresi(self, ad, self._ses_sorunu, self._panel_ayari(), self.kisayol and self.kisayol.tuslar)
        w.calindi.connect(self._panel_cal)
        w.durduruldu.connect(self._panel_dur)
        w.ayar_degisti.connect(self._panel_ayarla)
        w.silindi.connect(lambda ses: self.kisayol and self.kisayol.ata(SES + ses, ""))
        w.tus_istendi.connect(self.kisayollari_ac)
        self._acilir_ac(w)

    def _panel_cal(self, ad, guc, bana_da):
        try:
            veri = ses_yukle(ad)
        except OSError as e:
            self._hata_goster(f"{ad} sesi açılamadı: {e.strerror}")
            return
        self._panel_dur()
        self._panel.cal(veri, guc / 100)
        hedef = next((c.ad for c in self._durum.cikislar if c.varsayilan), None)
        if bana_da and hedef and sistem.WINDOWS:
            from . import qt_ses
            s = qt_ses.onizle(self, hedef, veri, guc / 200, self._hata_goster)
            self._onizleme = (s, None) if s else None
        elif bana_da and hedef:
            with tempfile.NamedTemporaryFile(suffix=".f32", delete=False) as f:
                f.write(veri.tobytes())
            s = self._surec(["pw-play", "--raw", "--format=f32", "--rate=48000", "--channels=1", f"--volume={guc / 200}",
                             "-P", "{ node.name = kulak_ge_onizleme }", "--target", hedef, f.name])
            self._onizleme = (s, f.name)
            s.finished.connect(lambda: self._onizleme and self._onizleme[0] is s and self._onizleme_bitir())

    def _onizleme_bitir(self):
        if self._onizleme:
            (s, yol), self._onizleme = self._onizleme, None
            self._oldur(s)
            if yol:
                Path(yol).unlink(missing_ok=True)

    def _panel_dur(self):
        if self._panel:
            self._panel.dur()
        self._onizleme_bitir()

    # --- oyun ve sohbet dengesi ---
    def _sohbet_cubugu(self):
        d = QHBoxLayout()
        self.denge_kaydir = Kaydirici(-100, 100, "Oyun ve sohbet dengesi")
        self.denge_kaydir.setObjectName("denge")
        self.denge_kaydir.setToolTip("Sağa kaydırınca oyun kısılır, sola kaydırınca sohbet kısılır")
        self.denge_kaydir.valueChanged.connect(self._sohbet_kaydi)
        ortala = QToolButton()
        ortala.setText("Ortala")
        ortala.clicked.connect(lambda: self.denge_kaydir.setValue(0))
        for w, oran in ((QLabel("🎮 Oyun"), 0), (self.denge_kaydir, 1), (QLabel("Sohbet 💬"), 0), (ortala, 0)):
            d.addWidget(w, oran)
        return d

    def _sohbet_kaydi(self, deger):
        if 0 < abs(deger) <= 6:  # ortaya otursun
            self.denge_kaydir.setValue(0)
            return
        self._sohbet_uygula(self._sohbet.ayarla(deger, self._durum.calanlar))

    def _sohbet_uygula(self, degisen):
        for u, ses in degisen:
            self._komutlar_al((self.calan_panel, u.anahtar), "ses", denetim.uygulama_ses_komutlari(u, ses))

    def _sohbet_sec(self, anahtar, sohbet):
        u = self.calan_panel.satirlar[anahtar].u
        self._sohbet_uygula(self._sohbet.sec(u, sohbet, self._durum.calanlar))
        self.calan_panel.satirlar[anahtar].sohbet_goster(sohbet)
        try:
            self._ayarlar.sohbet_kaydet(self._sohbet.secim)
        except OSError as e:
            self._hata_goster(f"Ayarlar kaydedilemedi: {e.strerror}")

    def _uygulama_komutu(self, panel, anahtar, tur, komutlar):
        if tur == "ses" and panel is self.calan_panel:
            satir = panel.satirlar[anahtar]
            self._sohbet.elle(satir.u, satir.ses.value())
        self._komutlar_al((panel, anahtar), tur, komutlar)

    # --- profiller ---
    def _profil_cubugu(self):
        d = QHBoxLayout()
        self.profil = QComboBox()
        self.profil.setAccessibleName("Profil")
        self.profil.setPlaceholderText("Profil seç")
        self.profil.setMinimumWidth(200)
        self.profil.addItems(self.profil_adlari())
        self.profil.setCurrentIndex(-1)
        self.profil.textActivated.connect(self.profil_uygula)
        kaydet = QPushButton("Şu anki ayarları kaydet")
        kaydet.setObjectName("profil_kaydet")
        kaydet.clicked.connect(self._profil_adi_sor)
        self.profil_sil_d = QPushButton("Profili sil")
        self.profil_sil_d.clicked.connect(lambda: self.profil_sil(self.profil.currentText()))
        self.profil.currentTextChanged.connect(lambda ad: self.profil_sil_d.setVisible(ad in self._profiller))
        self.profil_sil_d.hide()
        etiket = QLabel("Profil")
        etiket.setBuddy(self.profil)
        for w in (etiket, self.profil, kaydet, self.profil_sil_d):
            d.addWidget(w)
        d.addStretch()
        self.kisayol_d = QPushButton("Kısayollar")
        self.kisayol_d.setIcon(emoji_simge("⌨️"))
        self.kisayol_d.setToolTip("Susturma ve ses efektleri için tuş ata")
        self.kisayol_d.clicked.connect(self.kisayollari_ac)
        self.kisayol_d.hide()
        d.addWidget(self.kisayol_d)
        return d

    def profil_adlari(self):
        return [*profiller.HAZIR_PROFILLER, *self._profiller]

    def profil_uygula(self, ad):
        p = self._profiller.get(ad) or profiller.hazir_profil(ad, self._durum, self._eq.ayarlar, self._ge.ayarlar)
        self._profil_uygulaniyor = True
        komutlar = profiller.komutlar(p, self._durum)
        if komutlar:
            self._komutlar_al("profil", "", komutlar)
        for yonetici, kayit, panel in ((self._eq, p.ekolayzer, "eq"), (self._ge, p.gurultu, "gurultu")):
            for cihaz, ayar in kayit.items():
                yonetici.ayarla(cihaz, ayar)
                w = getattr(self.kartlar.get(cihaz), panel, None)
                if w:
                    w.yukle(ayar)
        self._kayit_zaman.start()
        self._filtre_denkle()
        self.profil.setCurrentText(ad)
        self._profil_uygulaniyor = False

    def _profil_birak(self):
        """Elle değişiklikten sonra seçili profil artık geçerli değildir."""
        if not self._profil_uygulaniyor:
            self.profil.setCurrentIndex(-1)

    def _profil_adi_sor(self):
        ad, tamam = QInputDialog.getText(self, "Profili kaydet", "Profil adı:")
        if tamam and not self.profil_kaydet(ad):
            self._hata_goster("Profil kaydedilmedi. Boş olmayan ve hazır profillerden farklı bir ad yaz.")

    def profil_kaydet(self, ad):
        ad = ad.strip()
        if not ad or ad in profiller.HAZIR_PROFILLER:
            return False
        self._profiller[ad] = profiller.yakala(self._durum, self._eq.ayarlar, self._ge.ayarlar)
        if self.profil.findText(ad) < 0:
            self.profil.addItem(ad)
        self.profil.setCurrentText(ad)
        self._kaydet()
        return True

    def profil_sil(self, ad):
        if self._profiller.pop(ad, None):
            self.profil.setCurrentIndex(-1)
            self.profil.removeItem(self.profil.findText(ad))
            self._kaydet()

    # --- arka plan işleri ---
    def yenile(self):
        if self._bitti:
            return
        self._isci.submit(self._oku)

    def _oku(self):
        try:
            self.durum_geldi.emit(self._durum_al())
        except Exception as e:
            self.hata_geldi.emit(str(e))

    def _komut_al(self, cihaz, anahtar, komut):
        self._profil_birak()
        self._komutlar_al(cihaz, anahtar, [komut])

    def _komutlar_al(self, sahip, anahtar, komutlar):
        self._bekleyen[sahip, anahtar] = komutlar  # sürgü oynarken yalnızca son değer gider
        if not self._komut_zaman.isActive():
            self._komut_zaman.start()

    def _komutlari_gonder(self):
        for komutlar in self._bekleyen.values():
            for komut in komutlar:
                self._isci.submit(self._calistir, komut)
        self._bekleyen.clear()

    def _calistir(self, komut):
        try:
            self._uygula(komut)
        except Exception as e:
            if "No such entity" not in str(e):  # uygulama ya da cihaz az önce kapandıysa sorun değil
                self.hata_geldi.emit(str(e))
            self._oku_sessiz()

    def _oku_sessiz(self):
        """Komut başarısızsa arayüzü gerçek duruma döndürür, hata yazısını silmez."""
        try:
            self.durum_yenilendi.emit(self._durum_al())
        except Exception:
            pass

    def _hata_goster(self, metin):
        self.hata.setText(metin)
        self.hata.show()

    # --- görünüm ---
    def goster(self, durum: Durum):
        self.hata.hide()
        self._yerlestir(durum)

    def _yerlestir(self, durum: Durum):
        if self._bitti:  # kuyrukta kalan haber filtreleri yeniden başlatmasın
            return
        self._durum = durum
        self._pil_isle(durum)
        hepsi = durum.cikislar + durum.girisler
        yapi = [(c.ad, c.tur, c.es, c.kanal_sayisi, c.mikrofon_profili, c.muzik_profili) for c in hepsi]
        if yapi != self._yapi:
            self._yapi = yapi
            self._kur(durum)
        else:
            for c in hepsi:
                self.kartlar[c.ad].guncelle(c)
        self.calan_panel.goster(durum.calanlar, durum.cikislar)
        self.dinleyen_panel.goster(durum.dinleyenler, durum.girisler)
        for satir in self.calan_panel.satirlar.values():
            satir.sohbet_goster(self._sohbet.sohbet_mi(satir.u))
        self._sohbet_uygula(self._sohbet.yeniler(durum.calanlar))
        if self.acilir and self.acilir.cihaz and self.acilir.cihaz not in self.kartlar:
            self.acilir.close()
        self._dinleme_denetle()
        self._filtre_denkle()
        self._panel_hazirla()
        self._sessizligi_bildir()

    def _filtre_degisti(self, yonetici, cihaz, ayar):
        self._profil_birak()
        yonetici.ayarla(cihaz, ayar)
        self._kayit_zaman.start()
        self._filtre_denkle()

    def _filtre_denkle(self):
        if self._eklenti_bekleniyor:  # güncelleme sonrası ilk açılış: eklenti derlenmeden süreç başlatma
            return
        for yonetici, ad in ((self._eq, "Ekolayzer"), (self._ge, "Mikrofon filtresi")):
            for komut in yonetici.denkle(self._durum):
                self._komutlar_al(ad, komut[2], [komut])
            if yonetici.basarisiz():
                self._hata_goster(f"{ad} başlatılamadı, ses onsuz çalışmaya devam ediyor. "
                                  "Yeniden denemek için kapatıp aç.")

    def _kaydet(self):
        try:
            self._ayarlar.kaydet(ekolayzer=self._eq.ayarlar, gurultu=self._ge.ayarlar,
                                 profiller=self._profiller)
        except OSError as e:
            self._hata_goster(f"Ayarlar kaydedilemedi: {e.strerror}")

    def _kur(self, durum: Durum):
        self._olcum_durdur()
        for sutun in (self._sol, self._orta, self._sag):
            while (oge := sutun.takeAt(0)) is not None:
                if oge.widget():
                    oge.widget().hide()
                    oge.widget().deleteLater()
        self.kartlar = {}
        for sutun, yazi, renk in ((self._sol, "Kulaklık ve çıkışlar", "yesil"), (self._sag, "Mikrofonlar", "pembe")):
            baslik = QLabel(yazi)
            f = baslik.font()
            f.setPointSizeF(f.pointSizeF() * 1.45)
            baslik.setFont(f)
            baslik.setProperty("baslik", renk)
            sutun.addWidget(baslik)

        # Aynı kulaklığın parçaları üstte ve karşılıklı durur, eşi olmayanlar altlarına dizilir
        girisler = {g.ad: g for g in durum.girisler}
        esli = [c for c in durum.cikislar if c.es]
        if not any(c.tur is Tur.KULAKLIK for c in durum.cikislar):
            self._sol.addWidget(sonuk("Kulaklık bağlı değil. Kablosunu tak ya da Bluetooth'tan bağlan, "
                                      "burada kendiliğinden görünür."))
        for c in [*esli, *(c for c in durum.cikislar if not c.es)]:
            self._kart_ekle(c, self._sol)
        if not durum.girisler:
            self._sag.addWidget(sonuk("Mikrofon bulunamadı. Bir mikrofon tak, burada kendiliğinden görünür."))
        for g in [*(girisler[c.es] for c in esli), *(g for g in durum.girisler if not g.es)]:
            self._kart_ekle(g, self._sag)
        self._sol.addStretch(1)
        self._sag.addStretch(1)
        self._orta.addWidget(Kablo([(self.kartlar[c.ad], self.kartlar[c.es]) for c in esli]))

    def _kart_ekle(self, c, sutun):
        k = Kart(c, self._eq.ayarlar.get(c.ad), c.ad in self._eq_genis, self._ge.ayarlar.get(c.ad))
        if k.eq:
            k.eq.degisti.connect(lambda a, ad=c.ad: self._filtre_degisti(self._eq, ad, a))
            k.eq.ayrinti.toggled.connect(
                lambda acik, ad=c.ad: (self._eq_genis.add if acik else self._eq_genis.discard)(ad))
        if k.gurultu:
            k.gurultu.ses_durumu(self._ses_sorunu)
            k.gurultu.degisti.connect(lambda a, ad=c.ad: self._filtre_degisti(self._ge, ad, a))
        k.komut.connect(lambda anahtar, komut, ad=c.ad: self._komut_al(ad, anahtar, komut))
        k.test_istendi.connect(self._test_cal)
        k.olcum_istendi.connect(self._olcum_degis)
        k.dinleme_istendi.connect(self._dinleme_degis)
        k.efekt_istendi.connect(self._efekt_ac)
        k.panel_istendi.connect(self._panel_ac)
        k.yardim_istendi.connect(self._yardim_ac)
        k.sorun_goster(sistem.filtre_sorunu(c.ad))
        imlecle(k)
        self.kartlar[c.ad] = k
        sutun.addWidget(k)

    # --- testler ---
    def _surec(self, komut):
        s = QProcess(self)
        # setpriv, komutu bulamazsa 127 ile çıkar
        s.finished.connect(lambda kod: kod == 127 and self._hata_goster(f"{komut[0]} bulunamadı. PipeWire araçlarını kur."))
        denetim.bagli_baslat(s, *komut)
        return s

    @staticmethod
    def _oldur(s):
        if hasattr(s, "durdur"):  # Windows'ta süreç değil, Qt ses akışı
            s.durdur()
            return
        s.blockSignals(True)
        s.kill()
        s.waitForFinished(500)
        s.deleteLater()

    def _test_cal(self, ad, sag):
        if sistem.WINDOWS:
            from . import qt_ses
            qt_ses.cal(self, ad, test_sesi(sag), self._hata_goster)
            return
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(test_sesi(sag))
        s = self._surec(["paplay", f"--device={ad}", f.name])
        s.finished.connect(lambda: (os.unlink(f.name), s.deleteLater()))

    def _olcum_degis(self, ad, acik):
        if not acik:
            if self._olcum and self._olcum[0] == ad:
                self._olcum_durdur()
            return
        if self._olcum:
            self.kartlar[self._olcum[0]].olc.setChecked(False)
        if sistem.WINDOWS:
            from . import qt_ses
            s = qt_ses.Olcer(self, ad, lambda v: self.kartlar[ad].cubuk.goster(v), self._hata_goster,
                             lambda: self.kartlar[ad].olc.setChecked(False))
            self._olcum = (ad, s)
            return
        s = self._surec(["parec", f"--device={ad}", "--format=s16le", "--rate=16000",
                         "--channels=1", "--latency-msec=40"])
        self._olcum = (ad, s)
        s.readyReadStandardOutput.connect(
            lambda: self.kartlar[ad].cubuk.goster(seviye(bytes(s.readAllStandardOutput()))))
        s.finished.connect(lambda: self.kartlar[ad].olc.setChecked(False))

    def _olcum_durdur(self):
        if self._olcum:
            (_, s), self._olcum = self._olcum, None
            self._oldur(s)

    def _dinleme_hedefi(self, ad):
        """Ötme olmaması için kendini dinleme yalnızca kulaklığa verilir."""
        kulakliklar = [c for c in self._durum.cikislar if c.tur is Tur.KULAKLIK]
        return min(kulakliklar, key=lambda c: (c.es != ad, not c.varsayilan), default=None)

    def _dinleme_degis(self, ad, acik):
        if self._dinleme:
            (eski, s, _), self._dinleme = self._dinleme, None
            self._oldur(s)
            if eski != ad and eski in self.kartlar:
                self.kartlar[eski].dinle.setChecked(False)
        hedef = self._dinleme_hedefi(ad)
        if acik and hedef and sistem.WINDOWS:
            from . import qt_ses
            s = qt_ses.Dinleyici(self, ad, hedef.ad, self._hata_goster,
                                 lambda: ad in self.kartlar and self.kartlar[ad].dinle.setChecked(False))
            self._dinleme = (ad, s, hedef.ad)
        elif acik and hedef:
            s = self._surec(denetim.dinleme_komutu(self.kartlar[ad].c, hedef))
            self._dinleme = (ad, s, hedef.ad)
            s.finished.connect(lambda: ad in self.kartlar and self.kartlar[ad].dinle.setChecked(False))

    def _dinleme_denetle(self):
        if self._dinleme:
            ad, s, hedef = self._dinleme
            if ad not in self.kartlar or hedef not in self.kartlar:
                self._dinleme = None
                self._oldur(s)
        for ad, k in self.kartlar.items():
            if k.dinle:
                var = self._dinleme_hedefi(ad) is not None
                k.dinle.setEnabled(var)
                k.dinle.setToolTip("Sesini kulaklıktan duyarsın" if var else "Önce kulaklık bağla")
                k.dinle.blockSignals(True)
                k.dinle.setChecked(bool(self._dinleme and self._dinleme[0] == ad))
                k.dinle.blockSignals(False)

    def closeEvent(self, olay):
        # Pencere görünmüyorken mikrofon denemesi ya da dinleme açık kalmasın
        for k in self.kartlar.values():
            if k.olc:
                k.olc.setChecked(False)
                k.dinle.setChecked(False)
        if self.acilir:
            self.acilir.close()
        super().closeEvent(olay)
        if self.arka_planda and not self._bitti:
            self.gizlendi.emit()
        else:
            self.cik()

    def cik(self):
        """Uygulamayı bütünüyle kapatır."""
        if self._bitti:
            return
        self._bitti = True
        if self.acilir:
            self.acilir.close()
        self.hide()
        if self._sohbet.deger:  # kısılan uygulamalar kısık kalmasın
            self._sohbet_uygula(self._sohbet.ayarla(0, self._durum.calanlar))
        self._komutlari_gonder()
        self._panel_dur()
        self._olcum_durdur()
        if self._dinleme:
            self._oldur(self._dinleme[1])
            self._dinleme = None
        if self._izleyici:
            self._izleyici.kapat()
        if self._kayit_zaman.isActive():
            self._kayit_zaman.stop()
            self._kaydet()
        self._eq.kapat()
        self._ge.kapat()
        if self._panel:
            self._panel.kapat()
        self._isci.shutdown()
        self.kapandi.emit()
