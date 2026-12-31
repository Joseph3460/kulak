"""Windows ses eklentisini Equalizer APO gibi yükleyip ölçer. KULAK_VST derlenmiş dosyayı göstermelidir."""

import array
import ctypes as c
import math
import os
import random
import shutil
import struct
import tempfile
import time
import unittest
from pathlib import Path

VST = os.environ.get("KULAK_VST", "")
BLOK = 480
EQ, ON, BANT, DENGELE, SINIRLA, BAS, CROSSFEED = 0, 1, 2, 12, 13, 14, 15
PERDE, ROBOT, TELSIZ, KOMPRESOR, RNN, VAD, YANKI, PANEL, GIRIS = range(16, 25)


class Etki(c.Structure):
    pass


DAGIT = c.CFUNCTYPE(c.c_ssize_t, c.c_void_p, c.c_int32, c.c_int32, c.c_ssize_t, c.c_void_p, c.c_float)
ISLE = c.CFUNCTYPE(None, c.c_void_p, c.POINTER(c.c_void_p), c.POINTER(c.c_void_p), c.c_int32)
YAZ = c.CFUNCTYPE(None, c.c_void_p, c.c_int32, c.c_float)
Etki._fields_ = [("sihir", c.c_int32), ("dagit", DAGIT), ("eski", c.c_void_p), ("yaz", YAZ), ("oku", c.c_void_p),
                 *((a, c.c_int32) for a in ("program", "deger", "giris", "cikis", "bayrak")),
                 ("a1", c.c_ssize_t), ("a2", c.c_ssize_t), ("g", c.c_int32), ("k1", c.c_int32), ("k2", c.c_int32),
                 ("oran", c.c_float), ("nesne", c.c_void_p), ("kullanici", c.c_void_p), ("kimlik", c.c_int32),
                 ("surum", c.c_int32), ("isle", ISLE)]


def guc(x):
    return math.sqrt(sum(v * v for v in x) / max(1, len(x)))


def ton(f, n, hiz=48000, g=.2):
    return [g * math.sin(2 * math.pi * f * i / hiz) for i in range(n)]


def gurultu(n, g=.1, tohum=1):
    r = random.Random(tohum)
    return [r.uniform(-g, g) for _ in range(n)]


@unittest.skipUnless(VST, "KULAK_VST verilmedi")
class Vst(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(k.cleanup)
        self.k = Path(k.name)
        self.yuva, self.acik = {}, 1
        self.alan(1)
        shutil.copy(VST, self.k)
        self.kit = c.CDLL(str(self.k / Path(VST).name))
        self.kit.VSTPluginMain.restype = c.POINTER(Etki)
        self.kanal = 2
        self._b = DAGIT(lambda e, op, i, *_: int(i >= self.kanal) if op == 4 else 0)

    def alan(self, kalp, panel=()):
        kalp = kalp and int(time.monotonic() * 1000) % 2 ** 32 or 0
        v = bytearray(16 + 64 * 128 + 16 + 4 * 48000)
        struct.pack_into("<4I", v, 0, 0x4b4c554b, 1, kalp, 0)
        for (no, i), d in self.yuva.items():
            struct.pack_into("<f", v, 16 + no * 128 + 4 * i, d)
        if panel:
            struct.pack_into("<IIfI", v, 16 + 64 * 128, 7, len(panel), 1, 48000)
            struct.pack_into(f"<{len(panel)}f", v, 16 + 64 * 128 + 16, *panel)
        yol = self.k / "alan.bin"
        with open(yol, "r+b" if yol.exists() else "wb") as f:  # aynı dosya: eklenti eşlemeyi açık tutar
            f.write(v)

    def ac(self, no, hiz=48000, kanal=2, ilk_asama=0):
        self.kanal = kanal
        self.alan(self.acik)  # yön bilgisi eklenti açılırken okunur
        e = self.kit.VSTPluginMain(self._b)
        d = lambda op, deger=0, f=0.0: e.contents.dagit(e, op, 0, deger, None, f)
        self.assertEqual((e.contents.sihir, e.contents.giris, e.contents.cikis), (0x56737450, 2, 2))
        d(10, f=float(hiz))
        d(11, BLOK)
        e.contents.yaz(e, 0, float(no))
        e.contents.yaz(e, 1, float(ilk_asama))
        d(12, 1)
        self.addCleanup(lambda: (d(12, 0), d(1)))
        return e

    def isle(self, e, *kanallar, blok=BLOK):
        kanallar = kanallar if len(kanallar) == 2 else (kanallar[0], [0.0] * len(kanallar[0]))
        cik = ([], [])
        for i in range(0, len(kanallar[0]) - blok + 1, blok):
            g = [(c.c_float * blok)(*k[i:i + blok]) for k in kanallar]
            o = [(c.c_float * blok)() for _ in g]
            e.contents.isle(e, (c.c_void_p * 2)(*map(c.addressof, g)), (c.c_void_p * 2)(*map(c.addressof, o)), blok)
            for a, b in zip(cik, o):
                a.extend(b)
        return cik

    def canlandir(self, e):
        """20 ms'lik yumuşak açılışı geçirir."""
        self.alan(1)
        self.isle(e, [0.0] * 960)

    def test_ses_baslar_baslamaz_islenir(self):
        self.yuva = {(0, SINIRLA): .4}
        x = ton(300, 4800, g=.9)
        self.assertLess(max(self.isle(self.ac(0), x, x)[0]), .45)

    def test_kulak_kapaliyken_ses_aynen_gecer(self):
        self.yuva = {(0, EQ): 1, (0, BANT + 5): 12, (0, BAS): 1}
        self.acik = 0
        e = self.ac(0)
        x = array.array("f", gurultu(4800)).tolist()
        self.assertEqual(self.isle(e, x, x), (x, x))
        self.canlandir(e)
        self.assertNotEqual(self.isle(e, x, x)[0], x)
        time.sleep(5.2)
        self.isle(e, [0.0] * 4800)
        self.assertEqual(self.isle(e, x, x), (x, x))  # Kulak çöktü

    def test_ekolayzer(self):
        e = self.ac(0)
        for kazanc in (6, -6):
            self.yuva = {(0, EQ): 1, (0, BANT + 5): kazanc}
            self.canlandir(e)
            for f, bekle in ((1000, kazanc), (60, 0)):
                y = self.isle(e, ton(f, 24000), ton(f, 24000))
                for k in y:
                    self.assertAlmostEqual(20 * math.log10(guc(k[9600:]) / guc(ton(f, 24000)[9600:])), bekle, delta=.3)

    def test_iki_asamadan_yalniz_biri_isler(self):
        self.yuva = {(5, EQ): 1, (5, BANT + 5): -12}
        ilk = self.ac(5, ilk_asama=1)
        self.canlandir(ilk)
        x = ton(1000, 24000)
        self.assertAlmostEqual(guc(self.isle(ilk, x, x)[0][9600:]) / guc(x), .251, delta=.01)  # tek başına
        son = self.ac(5)
        self.canlandir(son)
        y = []
        for i in range(0, 24000, BLOK):  # ses önce ilk, sonra son aşamadan geçer
            a = self.isle(ilk, x[i:i + BLOK], x[i:i + BLOK])
            y += self.isle(son, *a)[0]
        self.assertAlmostEqual(guc(y[9600:]) / guc(x), .251, delta=.01)

    def test_sinirlayici_tavani(self):
        self.yuva = {(0, SINIRLA): .4}
        e = self.ac(0)
        self.canlandir(e)
        y = self.isle(e, ton(300, 24000, g=.9), ton(300, 24000, g=.9))
        self.assertAlmostEqual(max(y[0][4800:]), 10 ** ((-1 - 17 * .4) / 20), delta=.01)

    def test_robot_ve_stereo_mikrofon(self):
        self.yuva = {(3, GIRIS): 1, (3, ROBOT): 1}
        for kanal in (1, 2):
            e = self.ac(3, kanal=kanal)
            self.canlandir(e)
            x = ton(300, 24000)
            y = self.isle(e, x, x)
            self.assertGreater(guc(y[0][4800:]), .03)
            self.assertGreater(guc([a - b for a, b in zip(y[0], x)][4800:]), .05)
            self.assertEqual(guc(y[1][4800:]) > 0, kanal == 2)

    def test_ses_paneli(self):
        self.yuva = {(3, GIRIS): 1, (3, PANEL): 1, (3, RNN): 1, (3, VAD): 80}
        self.alan(1)
        e = self.ac(3, kanal=1)
        self.canlandir(e)
        self.assertLess(guc(self.isle(e, [0.0] * 9600)[0]), 1e-4)
        self.alan(1, ton(500, 9600))
        self.assertGreater(guc(self.isle(e, [0.0] * 9600)[0]), .1)

    def test_gurultu_engelleme_her_hizda(self):
        self.yuva = {(3, GIRIS): 1, (3, RNN): 1, (3, VAD): 40}
        for hiz in (48000, 44100, 16000):
            with self.subTest(hiz=hiz):
                e = self.ac(3, hiz, 1)
                self.canlandir(e)
                y = self.isle(e, gurultu(hiz * 2), blok=hiz // 100)[0]
                self.assertLess(guc(y[hiz:]), .002)

    def test_yanki_silinir_konusma_kalir(self):
        self.yuva = {(3, GIRIS): 1, (3, YANKI): 1}
        for hiz in (48000, 44100):
            with self.subTest(hiz=hiz):
                kul, mik = self.ac(0, 48000, 2), self.ac(3, hiz, 1)
                self.canlandir(mik)
                n, m, gecikme = 480, hiz // 100, int(hiz * .045)
                if hiz == 48000:
                    calan = duyulan = gurultu(48000 * 4, .3)
                else:  # iki cihazın hızı farklı: aynı ses iki hızda üretilir
                    f = lambda t: .1 * sum(math.sin(2 * math.pi * a * t + a) for a in (217, 523, 811, 1303))
                    calan, duyulan = ([f(i / h) for i in range(h * 4)] for h in (48000, hiz))
                yanki = [0.0] * gecikme + [.5 * v for v in duyulan]
                y = []
                for i in range(400):
                    p = calan[i * n:(i + 1) * n]
                    self.isle(kul, p, p)
                    y += self.isle(mik, yanki[i * m:(i + 1) * m], blok=m)[0]
                once, sonra = guc(yanki[3 * hiz:4 * hiz]), guc(y[3 * hiz:])
                self.assertLess(sonra, once / 6)

    def test_yanki_acikken_calan_yoksa_ses_gecer(self):
        self.yuva = {(3, GIRIS): 1, (3, YANKI): 1}
        e = self.ac(3, kanal=1)
        time.sleep(.25)
        self.canlandir(e)
        y = self.isle(e, ton(300, 24000))[0]
        self.assertAlmostEqual(guc(y[9600:]), guc(ton(300, 24000)), delta=.005)


if __name__ == "__main__":
    unittest.main()
