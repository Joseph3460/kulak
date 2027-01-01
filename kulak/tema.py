"""Renkler ve görünüm. Yeşil çıkış, pembe mikrofon: bilgisayarlardaki ses jaklarının renkleri.

Basılabilen her şey klavye tuşu gibi alt kenarı kalın çizilir ve basınca içeri girer.
Basılamayan durumlar düzdür.
"""

from pathlib import Path
from string import Template

from PySide6.QtGui import QIcon

GORSEL = Path(__file__).with_name("gorsel")

KOYU = dict(ad="koyu", zemin="#1b1830", kart="#28233f", tus="#463d6b", tus_ustu="#574c86", kenar="#120f22",
            metin="#f4f1ff", sonuk="#b1a8cf", oluk="#3d3560", yesil="#3ddc84", pembe="#ff6fa8", sari="#ffc94d",
            yesil_yazi="#5be39a", pembe_yazi="#ff8fbb", kirmizi="#ff5d5d", murekkep="#17122b")
ACIK = dict(ad="acik", zemin="#f1edfb", kart="#ffffff", tus="#ebe4fb", tus_ustu="#ddd2f8", kenar="#b3a2de",
            metin="#2a2342", sonuk="#655a88", oluk="#d6ccee", yesil="#2fc777", pembe="#f0669b", sari="#f0a91a",
            yesil_yazi="#12713d", pembe_yazi="#b3245b", kirmizi="#ee5050", murekkep="#17122b")

_GENEL = Template("""
#pencere, #ic, QScrollArea, QDialog { background: $zemin; }
QLabel, QCheckBox { color: $metin; background: transparent; }
QLabel[sonuk="true"] { color: $sonuk; }
#hata { background: #b3372f; color: white; padding: 10px 20px; }
QLabel#bilgi { color: $metin; font-weight: 600; }
#kart { background: $kart; border-radius: 14px; }
QToolTip { background: $kart; color: $metin; border: 1px solid $oluk; padding: 4px; }

QPushButton, QToolButton, QComboBox {
    background: $tus; color: $metin; font-weight: 600;
    border: 1px solid $kenar; border-bottom: 4px solid $kenar; border-radius: 9px; padding: 5px 12px; }
QToolButton { padding: 5px 8px; }
QToolButton[ses="true"] { padding: 4px 0; }
QPushButton:hover, QToolButton:hover, QComboBox:hover { background: $tus_ustu; }
QPushButton:pressed, QToolButton:pressed, QPushButton:checked, QToolButton:checked, QComboBox:on {
    border-bottom: 1px solid $kenar; margin-top: 3px; }
QPushButton:focus, QToolButton:focus, QComboBox:focus { border-color: $sari; }
QPushButton:disabled, QToolButton:disabled, QComboBox:disabled {
    background: transparent; color: $sonuk; border: 1px solid $oluk; margin-top: 3px; font-weight: normal; }
QPushButton[bos="true"] { color: $sonuk; font-weight: normal; }
QToolButton#sustur:checked { background: $kirmizi; }
QPushButton#profil_kaydet { background: $sari; color: $murekkep; }

QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow { image: url("$gorsel/ok-$ad.svg"); width: 12px; height: 12px; }
QComboBox::down-arrow:disabled { image: none; }
QComboBox QAbstractItemView { background: $kart; color: $metin; border: 1px solid $oluk;
    selection-background-color: $tus_ustu; selection-color: $metin; outline: none; }
QLineEdit { background: $kart; color: $metin; border: 1px solid $oluk; border-radius: 6px; padding: 5px; }

QSlider:horizontal { min-height: 26px; }
QSlider::groove:horizontal { height: 8px; border-radius: 4px; background: $oluk; }
QSlider::groove:vertical { width: 6px; border-radius: 3px; background: $oluk; }
QSlider::handle:horizontal { width: 16px; margin: -6px 0; border-radius: 10px; }
QSlider::handle:vertical { height: 14px; margin: 0 -6px; border-radius: 9px; }

QScrollBar:vertical { background: transparent; width: 12px; }
QScrollBar::handle:vertical { background: $tus; border-radius: 4px; min-height: 40px; margin: 2px; }
QScrollBar::handle:vertical:hover { background: $tus_ustu; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; height: 0; }
""")

_SUTUN = Template("""
#kart[renk="$renk"] { border-left: 6px solid $vurgu; }
QLabel[baslik="$renk"] { color: $yazi; font-weight: 700; }
*[renk="$renk"] QSlider::sub-page:horizontal { background: $vurgu; border-radius: 4px; }
*[renk="$renk"] QSlider#denge::sub-page:horizontal { background: transparent; }
*[renk="$renk"] QSlider::handle { background: $metin; border: 3px solid $vurgu; }
*[renk="$renk"] QSlider::handle:hover { background: $vurgu; }
*[renk="$renk"] QSlider::handle:focus { border-color: $sari; }
*[renk="$renk"] QSlider::sub-page:horizontal:disabled { background: $oluk; }
*[renk="$renk"] QSlider::handle:disabled { background: $sonuk; border-color: $oluk; }
*[renk="$renk"] QPushButton:checked, *[renk="$renk"] QToolButton:checked { background: $vurgu; color: $murekkep; }
*[renk="$renk"] QPushButton[vurgulu="true"] { border-color: $vurgu; }
*[renk="$renk"] QPushButton#kullan:disabled { color: $yazi; border: none; font-weight: 600; padding: 5px 0; }
""")


def uygulama_simgesi(sessiz=False):
    return QIcon(str(GORSEL / ("kulak-sessiz.svg" if sessiz else "kulak.svg")))


def renkler(koyu):
    return KOYU if koyu else ACIK


def stil(koyu):
    r = renkler(koyu)
    parca = [_GENEL.substitute(r, gorsel=GORSEL.as_posix())]
    for ad in ("yesil", "pembe"):
        parca.append(_SUTUN.substitute(r, renk=ad, vurgu=r[ad], yazi=r[ad + "_yazi"]))
    # Susturma düğmesi her sütunda kırmızı kalsın
    parca.append(f'*[renk] QToolButton#sustur:checked {{ background: {r["kirmizi"]}; }}')
    return "\n".join(parca)
