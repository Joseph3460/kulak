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
    BOY = _BASLIK.size + 4 * ORNEKLEME * EN_COK_SANIYE

    def __init__(self, yol=None, alan=None, bas=0):
        """Kendi dosyasını açar ya da verilen paylaşılan alanın `bas` konumunu kullanır."""
        self.yol = Path(yol) if yol else None
        self._kapasite = ORNEKLEME * EN_COK_SANIYE
        self._m, self._bas, self._sira = alan, bas, 0
        if yol:
            with open(self.yol, "w+b") as f:
                f.truncate(self.BOY)
                self._m = mmap.mmap(f.fileno(), self.BOY)
        else:
            self._sira = _BASLIK.unpack_from(alan, bas)[0]  # eklenti hâlâ açık olabilir, sayım sürsün
            self._yaz(0)

    def _yaz(self, uzunluk, kazanc=1.0):
        _BASLIK.pack_into(self._m, self._bas, self._sira, uzunluk, kazanc, self._kapasite)

    def cal(self, ornekler, kazanc=1.0):
        veri = array.array("f", ornekler[:self._kapasite])
        self._yaz(0)  # yazarken yarım ses çalmasın
        yer = self._bas + _BASLIK.size
        self._m[yer:yer + 4 * len(veri)] = veri.tobytes()
        self._yaz(len(veri), kazanc)
        self._sira = (self._sira + 1) % 2 ** 32
        self._yaz(len(veri), kazanc)

    def dur(self):
        self._yaz(0)

    def kapat(self):
        if not self.yol:
            return  # alan başkasına ait
        self._m.close()
        self.yol.unlink(missing_ok=True)
