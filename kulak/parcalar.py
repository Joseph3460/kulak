"""Pencerelerin ortak kullandığı küçük parçalar."""

import sys

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QCheckBox, QComboBox, QLabel, QSizePolicy, QSlider

from . import tema


def imlecle(kok):
    """Basılabilen öğelerin üstünde el imleci gösterir."""
    for tur in (QAbstractButton, QComboBox, QSlider):
        for w in kok.findChildren(tur):
            w.setCursor(Qt.CursorShape.PointingHandCursor)


class Kaydirici(QSlider):
    """Sayfa kaydırılırken yanlışlıkla değişmeyen sürgü."""

    def __init__(self, en_az, en_cok, ad, yon=Qt.Orientation.Horizontal):
        super().__init__(yon)
        self.setRange(en_az, en_cok)
        self.setPageStep(5)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(ad)

    def wheelEvent(self, olay):
        if self.hasFocus():
            super().wheelEvent(olay)
        else:
            olay.ignore()


def koyu_mu(w):
    return w.palette().color(QPalette.ColorRole.Window).lightness() < 128


def emoji_simge(emoji):
    resim = QPixmap(64, 64)
    resim.fill(Qt.GlobalColor.transparent)
    p = QPainter(resim)
    f = p.font()
    f.setPixelSize(48)
    p.setFont(f)
    p.drawText(resim.rect(), Qt.AlignmentFlag.AlignCenter, emoji)
    p.end()
    return QIcon(resim)


class Anahtar(QCheckBox):
    """Kaydırmalı açma kapama anahtarı."""

    def __init__(self, yazi, renk):
        super().__init__(yazi)
        self._renk = renk
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)

    def sizeHint(self):
        m = self.fontMetrics()
        return QSize(52 + m.horizontalAdvance(self.text()), max(28, m.height() + 6))

    minimumSizeHint = sizeHint

    def hitButton(self, _):
        return True

    def paintEvent(self, _):
        r = tema.renkler(koyu_mu(self.window()))
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.5)
        yol = QRectF(1.5, self.height() / 2 - 11, 40, 22)
        acik = self.isChecked()
        kenar = r["sari"] if self.hasFocus() else r[self._renk] if acik else r["sonuk"]
        p.setPen(QPen(QColor(kenar), 2))
        p.setBrush(QColor(r[self._renk] if acik else r["oluk"]))
        p.drawRoundedRect(yol, 11, 11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(yol.right() - 19 if acik else yol.left() + 3, yol.top() + 3, 16, 16))
        p.setPen(QColor(r["metin"]))
        p.drawText(self.rect().adjusted(50, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text())


def tema_simgesi(ad, yedek):
    """Masaüstü temasının simgesi; tema yoksa (Windows) aynı anlamda bir emoji."""
    return QIcon.fromTheme(ad) if sys.platform != "win32" and QIcon.hasThemeIcon(ad) else emoji_simge(yedek)


def sonuk(metin=""):
    e = QLabel(metin)
    e.setWordWrap(True)
    e.setProperty("sonuk", True)
    return e
