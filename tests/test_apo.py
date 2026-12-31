"""Gerçek Windows'ta, gerçek Equalizer APO ile uçtan uca ölçüm. Sanal ses kablosu gerekir (KULAK_APO_SART=1)."""

import array
import math
import os
import random
import statistics
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kulak.ekolayzer import EkAyar
from kulak.gurultu import GurultuAyar
from tests.test_windows import bekle, uyg

SART = os.environ.get("KULAK_APO_SART")


def wav(ornekler):
    h = array.array("h", bytes(4 * len(ornekler)))
    h[::2] = h[1::2] = array.array("h", (int(x * 32767) for x in ornekler))
    return bytes(44) + h.tobytes()


def ton(f, sn=1.6, g=.3):
    return [g * math.sin(2 * math.pi * f * i / 48000) for i in range(int(sn * 48000))]


def guc(x):
    return math.sqrt(sum(v * v for v in x) / max(1, len(x)))


def bilesen(x, f):
    """x içindeki f frekansının genliği. 50 ms'lik parçaların ortancası: sanal makinedeki anlık takılmadan etkilenmez."""
    def genlik(p):
        c = sum(v * math.cos(2 * math.pi * f * i / 48000) for i, v in enumerate(p))
        s = sum(v * math.sin(2 * math.pi * f * i / 48000) for i, v in enumerate(p))
        return 2 * math.hypot(c, s) / len(p)
    return statistics.median(genlik(x[i:i + 2400]) for i in range(0, len(x) - 2399, 2400))


@unittest.skipUnless(SART, "Equalizer APO kurulu deneme makinesi gerekir")
class GercekApo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from kulak import sistem, windows_ses
        cls.s, cls.w = sistem, windows_ses
        d = cls.d = windows_ses.durum_al()
        cls.c = next(x for x in d.cikislar if x.etiket.startswith("Speakers (VB-Audio"))
        cls.g = next(x for x in d.girisler if "CABLE Output" in x.etiket)
        windows_ses.uygula(["set-sink-volume", cls.c.ad, "100%", "100%"])
        windows_ses.uygula(["set-source-volume", cls.g.ad, "100%", "100%"])
        sistem.filtre_hazirla()
        cls.eq, cls.ge = sistem.filtre_yoneticileri(None)
        cls.ayarla()
        bekle(1500)

    @classmethod
    def tearDownClass(cls):
        cls.eq.kapat()

    @classmethod
    def ayarla(cls, eq=None, ge=None):
        cls.eq.ayarla(cls.c.ad, eq or EkAyar())
        cls.ge.ayarla(cls.g.ad, ge or GurultuAyar())
        for f in (cls.eq, cls.ge):
            f.denkle(cls.d)
        assert not cls.eq.basarisiz()

    def kaydet(self, ornekler, ms=1500, sirada=None):
        """Sesi çıkışa verir, mikrofondan duyulanın ortasındaki yarım saniyeyi döndürür."""
        from kulak import qt_ses

        class Kayit(qt_ses._Kaynak):
            def __init__(k, *a):
                super().__init__(*a)
                k.veri = array.array("h")
                k.b = qt_ses._bicim(1, k._aygit)
                k._basla(k.b)

            def _oku(k):
                k.veri.frombytes(qt_ses._onaltilik(bytes(k._giris.readAll()), k.b))
        hatalar = []
        k = Kayit(None, self.g.ad, hatalar.append)
        bekle(300)
        calan = qt_ses.cal(uyg, self.c.ad, wav(ornekler), hatalar.append)
        if sirada:
            sirada()
        bekle(ms)
        k.durdur()
        calan.durdur()
        self.assertEqual(hatalar, [])
        self.assertEqual(k.b.sampleRate(), 48000)
        kanal = k.b.channelCount()
        son = len(k.veri) // kanal - 4800
        self.assertGreater(son, 24000)
        return [v / 32768 for v in k.veri[(son - 24000) * kanal:son * kanal:kanal]]

    def test_1_cihazlarda_acik(self):
        for c in (self.c, self.g):
            self.assertIn(self.s.filtre_sorunu(c.ad), ("", "yeniden"))

    def test_2_ekolayzer(self):
        self.ayarla()
        once = bilesen(self.kaydet(ton(1000)), 1000)
        self.assertGreater(once, .2)
        for kazanc in (-12, -6):
            self.ayarla(EkAyar(True, "Özel", [0] * 5 + [kazanc] + [0] * 4))
            self.assertAlmostEqual(20 * math.log10(bilesen(self.kaydet(ton(1000)), 1000) / once), kazanc, delta=.7)
        self.ayarla()
        x = self.kaydet(ton(1000))
        self.assertAlmostEqual(bilesen(x, 1000), once, delta=.02,
                               msg=str([round(guc(x[i:i + 2400]) * 2 ** .5, 3) for i in range(0, 24000, 2400)]))

    def test_3_sinirlayici(self):
        self.ayarla(EkAyar(efektler={"sinirla": [True, 40]}))
        self.assertAlmostEqual(max(self.kaydet(ton(300, g=.9))), 10 ** (-7.8 / 20), delta=.03)

    def test_4_ses_degistirici(self):
        self.ayarla(ge=GurultuAyar(ses="İnce"))
        x = self.kaydet(ton(300))
        self.assertGreater(bilesen(x, 300 * 2 ** (7 / 12)), 5 * bilesen(x, 300))

    def test_5_gurultu_engelleme(self):
        r = random.Random(1)
        g = [r.uniform(-.1, .1) for _ in range(48000 * 3)]
        self.ayarla()
        once = guc(self.kaydet(g, 2600))
        self.ayarla(ge=GurultuAyar(True, "Güçlü"))
        self.assertGreater(once, .02)
        self.assertLess(guc(self.kaydet(g, 2600)), once / 20)

    def test_6_ses_paneli(self):
        self.ayarla(ge=GurultuAyar(True, "Güçlü", "Robot", panel=True))
        sessiz = [0.0] * 48000
        panel = self.s.panel_ac("")
        self.assertLess(guc(self.kaydet(sessiz)), .01)
        x = self.kaydet(sessiz, sirada=lambda: panel.cal(array.array("f", ton(500, 3))))
        self.assertGreater(bilesen(x, 500), .2)

    def test_7_yanki_engelleme(self):
        """Kablodan geri gelen ses, hoparlörden mikrofona sızan sesin yerine geçer."""
        r = random.Random(2)
        g = [r.uniform(-.2, .2) for _ in range(48000 * 5)]
        self.ayarla()
        once = guc(self.kaydet(g, 1500))
        self.ayarla(ge=GurultuAyar(efektler={"yanki": [True, 50]}))
        self.assertLess(guc(self.kaydet(g, 4500)), once / 5)

    def test_8_kulak_kapaninca_ses_degismeden_gecer(self):
        self.ayarla()
        once = bilesen(self.kaydet(ton(1000)), 1000)
        self.ayarla(EkAyar(True, "Özel", [0] * 5 + [-12] + [0] * 4), GurultuAyar(ses="Robot"))
        self.s._baglanti._dur.set()  # çökme: ayarlar yerinde kalır, kalp atışı durur
        time.sleep(6)
        self.assertAlmostEqual(bilesen(self.kaydet(ton(1000)), 1000), once, delta=.02)


if __name__ == "__main__":
    unittest.main()
