"""Ses paneli: mikrofona karışan kısa sesler.

Sesler paylaşılan bir dosyaya yazılır, mikrofon filtresindeki eklenti oradan okur. Böylece ses
paneli gürültü engelleme ve ses değiştiriciden etkilenmez.
"""

import array
import mmap
import struct
from pathlib import Path

ORNEKLEME = 48000
EN_COK_SANIYE = 15
_BASLIK = struct.Struct("<IIfI")  # sıra, uzunluk, kazanç, kapasite


class Panel:
    def __init__(self, yol):
        self.yol = Path(yol)
        self._kapasite = ORNEKLEME * EN_COK_SANIYE
        boy = _BASLIK.size + 4 * self._kapasite
        with open(self.yol, "w+b") as f:
            f.truncate(boy)
            self._m = mmap.mmap(f.fileno(), boy)
        self._sira = 0

    def _yaz(self, uzunluk, kazanc=1.0):
        _BASLIK.pack_into(self._m, 0, self._sira, uzunluk, kazanc, self._kapasite)

    def cal(self, ornekler, kazanc=1.0):
        veri = array.array("f", ornekler[:self._kapasite])
        self._yaz(0)  # yazarken yarım ses çalmasın
        self._m[_BASLIK.size:_BASLIK.size + 4 * len(veri)] = veri.tobytes()
        self._yaz(len(veri), kazanc)
        self._sira += 1
        self._yaz(len(veri), kazanc)

    def dur(self):
        self._yaz(0)

    def kapat(self):
        self._m.close()
        self.yol.unlink(missing_ok=True)
