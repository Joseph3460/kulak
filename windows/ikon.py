"""SVG simgeden Kulak.exe için .ico üretir."""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QSize
from PySide6.QtGui import QGuiApplication, QIcon

uyg = QGuiApplication(["ikon", "-platform", "offscreen"])
simge = QIcon(str(Path(__file__).resolve().parent.parent / "kulak" / "gorsel" / "kulak.svg"))
resimler = []
for boy in (16, 24, 32, 48, 64, 256):
    b = QBuffer()
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    if not simge.pixmap(QSize(boy, boy), 1.0).toImage().save(b, "PNG"):
        sys.exit("Simge çizilemedi")
    resimler.append((boy, bytes(b.data())))
yer = 6 + 16 * len(resimler)
baslik = struct.pack("<HHH", 0, 1, len(resimler))
for boy, png in resimler:
    baslik += struct.pack("<BBBBHHII", boy % 256, boy % 256, 0, 0, 1, 32, len(png), yer)
    yer += len(png)
Path(sys.argv[1]).write_bytes(baslik + b"".join(png for _, png in resimler))
