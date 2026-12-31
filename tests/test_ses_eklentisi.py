"""C eklentisini PipeWire olmadan, doğrudan yükleyip ölçer."""

import cmath
import ctypes as c
import math
import os
import tempfile
import unittest
from pathlib import Path

from kulak import eklenti, ses_degistirici
from kulak.panel import Panel

F = 48000


class _Tanim(c.Structure):
    _fields_ = [("UniqueID", c.c_ulong), ("Label", c.c_char_p), ("Properties", c.c_int), ("Name", c.c_char_p),
                ("Maker", c.c_char_p), ("Copyright", c.c_char_p), ("PortCount", c.c_ulong),
                ("PortDescriptors", c.c_void_p), ("PortNames", c.POINTER(c.c_char_p)), ("RangeHints", c.c_void_p),
                ("Impl", c.c_void_p),
                ("instantiate", c.CFUNCTYPE(c.c_void_p, c.c_void_p, c.c_ulong)),
                ("connect_port", c.CFUNCTYPE(None, c.c_void_p, c.c_ulong, c.c_void_p)),
                ("activate", c.CFUNCTYPE(None, c.c_void_p)),
                ("run", c.CFUNCTYPE(None, c.c_void_p, c.c_ulong)),
                ("run_adding", c.c_void_p), ("set_gain", c.c_void_p), ("deactivate", c.c_void_p),
                ("cleanup", c.CFUNCTYPE(None, c.c_void_p))]


def guc(x, f):
    """x içindeki f frekansının genliği."""
    n = len(x)
    return 2 * abs(sum(v * cmath.exp(-2j * math.pi * f * i / F) for i, v in enumerate(x))) / n


class Eklenti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.k.cleanup)
        yol = eklenti.hazirla(Path(cls.k.name))
        kit = c.CDLL(str(yol))
        kit.ladspa_descriptor.restype = c.POINTER(_Tanim)
        cls.t, cls.ct = (kit.ladspa_descriptor(i).contents for i in (0, 1))

    def isle(self, giris, *ayar, parca=256, son=9600):
        ayar = (*ayar, *[0] * (4 - len(ayar)))
        return self._isle(self.t, [giris], ayar, parca)[0][-son:]

    def cikis(self, sol, sag, dengele=0, sinirla=0, bas=0, crossfeed=0, son=9600):
        return [k[-son:] for k in self._isle(self.ct, [sol, sag], (dengele, sinirla, bas, crossfeed), 256)]

    def _isle(self, t, girisler, ayar, parca, ara=None):
        h = t.instantiate(c.addressof(t), F)
        n = len(girisler)
        kontroller = [c.c_float(a) for a in ayar]
        for i, k in enumerate(kontroller):
            t.connect_port(h, 2 * n + i, c.addressof(k))
        tampon = [(c.c_float * parca)() for _ in range(2 * n)]
        for i, b in enumerate(tampon):
            t.connect_port(h, i, c.addressof(b))
        t.activate(h)
        sonuc = [[] for _ in range(n)]
        for i in range(0, len(girisler[0]) - parca + 1, parca):
            if ara:
                ara(i)
            for b, g in zip(tampon, girisler):
                b[:] = g[i:i + parca]
            t.run(h, parca)
            for y, b in zip(sonuc, tampon[n:]):
                y.extend(b)
        t.cleanup(h)
        self.assertTrue(all(math.isfinite(x) and abs(x) <= 1.0 for y in sonuc for x in y))
        return sonuc

    def ton(self, f, sure=0.8, g=0.3):
        return [g * math.sin(2 * math.pi * f * i / F) for i in range(int(F * sure))]

    def test_kapaliyken_ses_aynen_gecer(self):
        t = self.ton(200)[:F // 2]
        self.assertAlmostEqual(guc(self.isle(t, 0, 0, 0), 200), 0.3, places=2)

    def test_perde_kaydirir(self):
        for ad in ("Kalın", "İnce"):
            perde = ses_degistirici.SESLER[ad][0]
            y = self.isle(self.ton(300), perde, 0, 0, parca=170)
            hedef = 300 * 2 ** (perde / 12)
            self.assertGreater(guc(y, hedef), 0.15, ad)
            self.assertLess(guc(y, 300), 0.05, ad)

    def test_robot_yeni_frekanslar_uretir(self):
        y = self.isle(self.ton(300), 0, 1, 0)
        self.assertGreater(guc(y, 300 - 50) + guc(y, 300 + 50), 0.1)

    def test_telsiz_bas_ve_tizi_keser(self):
        for f, az, cok in ((80, 0, 0.05), (1000, 0.2, 1), (9000, 0, 0.05)):
            g = guc(self.isle(self.ton(f), 0, 0, 1), f)
            self.assertTrue(az <= g <= cok, (f, g))

    def test_sessizlik_sessiz_kalir(self):
        for s in ses_degistirici.SESLER.values():
            self.assertLess(max(map(abs, self.isle([0.0] * F, *s))), 1e-4)

    def test_dort_ses(self):
        self.assertEqual(list(ses_degistirici.SESLER), ["Kalın", "İnce", "Robot", "Telsiz"])

    def test_ikinci_hazirlama_yeniden_derlemez(self):
        a = eklenti.hazirla(Path(self.k.name))
        zaman = a.stat().st_mtime_ns
        self.assertEqual(eklenti.hazirla(Path(self.k.name)).stat().st_mtime_ns, zaman)

    # --- mikrofon kompresörü ve ses paneli ---
    def test_kompresor_farki_azaltir(self):
        oran = [guc(self.isle(self.ton(500, g=0.6), 0, 0, 0, k), 500) / guc(self.isle(self.ton(500, g=0.03), 0, 0, 0, k), 500)
                for k in (0, 1)]
        self.assertAlmostEqual(oran[0], 20, delta=0.5)
        self.assertLess(oran[1], 10)

    def test_ses_paneli_mikrofona_karisir_ve_durur(self):
        with tempfile.TemporaryDirectory() as k:
            panel = Panel(Path(k) / "panel")
            panel.cal(self.ton(700, 0.2))  # eklenti açılmadan çalınan ses sonradan duyulmamalı
            os.environ["KULAK_PANEL"] = str(panel.yol)
            self.addCleanup(os.environ.pop, "KULAK_PANEL")

            def ara(i):
                if i == 12800:
                    panel.cal(self.ton(900, 1))
                if i == 25600:
                    panel.dur()
            y = self._isle(self.t, [[0.0] * 38400], (0, 0, 0, 0), 256, ara)[0]
            self.assertEqual(max(map(abs, y[:12800])), 0)
            self.assertAlmostEqual(guc(y[12800:22400], 900), 0.3, places=2)
            self.assertEqual(max(map(abs, y[25600:])), 0)

    # --- kulaklık efektleri ---
    def test_cikis_efektleri_kapaliyken_degistirmez(self):
        sol, sag = self.cikis(self.ton(400), self.ton(900, g=0.2))
        self.assertAlmostEqual(guc(sol, 400), 0.3, places=2)
        self.assertAlmostEqual(guc(sag, 900), 0.2, places=2)
        self.assertLess(guc(sol, 900), 0.001)

    def test_sinirlayici_tavani_asmaz_kisik_sese_dokunmaz(self):
        patlama = [0.0] * 4800 + self.ton(400, 0.3, 1.0)
        y = self.cikis(patlama, patlama, sinirla=0.5, son=19000)[0]
        tavan = 10 ** ((-1 - 0.5 * 17) / 20)
        self.assertLessEqual(max(map(abs, y)), tavan + 1e-4)
        self.assertAlmostEqual(guc(self.cikis(self.ton(400, g=0.1), self.ton(400, g=0.1), sinirla=0.5)[0], 400), 0.1, places=2)

    def test_dengeleme_kisigi_yukseltir_yuksegi_kisar(self):
        g = [guc(self.cikis(self.ton(500, 3, a), self.ton(500, 3, a), dengele=1)[0], 500) for a in (0.03, 0.9)]
        self.assertGreater(g[0], 0.08)
        self.assertLess(g[1], 0.4)

    def test_dengeleme_sessizligi_yukseltmez(self):
        hiss = self.ton(500, 2, 0.0005)
        self.assertLess(guc(self.cikis(hiss, hiss, dengele=1)[0], 500), 0.001)

    def test_bas_guclenir_tiz_degismez(self):
        bas = guc(self.cikis(self.ton(60, g=0.1), self.ton(60, g=0.1), bas=1)[0], 60)
        tiz = guc(self.cikis(self.ton(3000, g=0.1), self.ton(3000, g=0.1), bas=1)[0], 3000)
        self.assertGreater(bas, 0.17)
        self.assertAlmostEqual(tiz, 0.1, delta=0.01)

    def test_crossfeed_diger_kulaga_da_verir(self):
        sol, sag = self.cikis(self.ton(300), [0.0] * int(F * 0.8), crossfeed=1)
        self.assertGreater(guc(sag, 300), 0.05)
        self.assertGreater(guc(sol, 300), guc(sag, 300))


if __name__ == "__main__":
    unittest.main()
