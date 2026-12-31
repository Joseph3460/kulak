import tempfile
import unittest
from pathlib import Path

from kulak.ayarlar import Ayarlar
from kulak.cozumleyici import coz
from kulak.ekolayzer import BANTLAR, HAZIR, EkAyar, Ekolayzer, ayar_komutu, filtre_metni, on_kazanc
from tests.ornekler import *

DUZ = [0] * 10


class SahteSurec:
    def __init__(self):
        self.calisiyor = True

    def durdur(self):
        self.calisiyor = False


class Hesap(unittest.TestCase):
    def test_hazir_ayarlar_gecerli(self):
        for ad, k in HAZIR.items():
            self.assertEqual(len(k), len(BANTLAR), ad)
            self.assertTrue(all(-12 <= x <= 12 for x in k), ad)
        self.assertEqual(HAZIR["Düz"], DUZ)

    def test_on_kazanc_patlamayi_onler(self):
        self.assertEqual(on_kazanc(DUZ), 0)
        self.assertEqual(on_kazanc([-6] * 10), 0)
        self.assertAlmostEqual(on_kazanc([0] * 5 + [6] + [0] * 4), -6, delta=0.1)
        self.assertLess(on_kazanc([6] * 10), -6)  # komşu bantlar üst üste biner

    def test_filtre_metni(self):
        m = filtre_metni("alsa.x", EkAyar(True, "Özel", [0] * 5 + [6] + [0] * 4))
        self.assertIn('filter.smart.target = { node.name = "alsa.x" }', m)
        self.assertIn('node.name = "kulak_eq.alsa.x"', m)
        self.assertIn('"Freq" = 1000.0 "Q" = 1.41 "Gain" = 6.0', m)

    def test_ayar_komutu(self):
        k = ayar_komutu("97", EkAyar(True, "Özel", [0] * 5 + [6] + [0] * 4))
        self.assertEqual(k[:4], ["pw-cli", "set-param", "97", "Props"])
        self.assertIn('"b5R:Gain" 6.0', k[4])
        self.assertIn('"onL:Gain" -6.0', k[4])


class Algilama(unittest.TestCase):
    def test_filtre_gizlenir_uygulama_gercek_cihazda_gorunur(self):
        f = dict(dugum("kulak_eq.hop", "Kulak ekolayzer", object__id="97"), index=9)
        d = coz(uygulama_dokumu([akis(1, "Zen", 9), akis(2, "", 5, node__name="kulak_eq_cikis.hop")], (),
                                [dict(HOPARLOR, index=5), f]), {"default_sink_name": "hop"})
        self.assertEqual([c.ad for c in d.cikislar], ["hop"])
        self.assertEqual([(u.etiket, u.hedef) for u in d.calanlar], [("Zen", "hop")])
        self.assertEqual(d.filtreler, {"hop": "97"})


class Yonetim(unittest.TestCase):
    def setUp(self):
        self.baslayan, self.hatalar = [], []
        self.e = Ekolayzer(self.baslat)
        self.d = coz(dokum([HOPARLOR]), {})

    def baslat(self, cihaz, metin):
        s = SahteSurec()
        self.baslayan.append((cihaz, s))
        return s

    def test_acik_ekolayzer_cihaz_varken_bir_kez_baslar(self):
        self.e.ayarla("hop", EkAyar(True, "Oyun", HAZIR["Oyun"]))
        self.e.ayarla("yok", EkAyar(True, "Oyun", HAZIR["Oyun"]))
        self.e.denkle(self.d)
        self.e.denkle(self.d)
        self.assertEqual([c for c, _ in self.baslayan], ["hop"])

    def test_kapatinca_ve_cihaz_cikinca_durur(self):
        for bitir in (lambda: self.e.ayarla("hop", EkAyar(False, "Düz", DUZ)), lambda: setattr(self, "d", coz({}, {}))):
            self.d = coz(dokum([HOPARLOR]), {})
            self.e.ayarla("hop", EkAyar(True, "Düz", DUZ))
            self.e.denkle(self.d)
            bitir()
            self.e.denkle(self.d)
            self.assertFalse(self.baslayan[-1][1].calisiyor)

    def test_canli_degisiklik_bir_kez_gonderilir(self):
        self.e.ayarla("hop", EkAyar(True, "Düz", DUZ))
        self.assertEqual(self.e.denkle(self.d), [])
        self.d.filtreler = {"hop": "97"}
        self.assertEqual(self.e.denkle(self.d), [])
        self.e.ayarla("hop", EkAyar(True, "Oyun", HAZIR["Oyun"]))
        self.assertEqual(self.e.denkle(self.d), [ayar_komutu("97", EkAyar(True, "Oyun", HAZIR["Oyun"]))])
        self.assertEqual(self.e.denkle(self.d), [])

    def test_hemen_cokerse_surekli_yeniden_denemez(self):
        self.e.ayarla("hop", EkAyar(True, "Düz", DUZ))
        for _ in range(5):
            self.e.denkle(self.d)
            self.baslayan[-1][1].calisiyor = False
        self.assertEqual(len(self.baslayan), 2)  # ilk deneme + bir kez daha


class Kayit(unittest.TestCase):
    def test_kaydet_oku_ve_bozuk_dosya(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "alt" / "ayarlar.json"
            a = Ayarlar(yol)
            a.kaydet(ekolayzer={"hop": EkAyar(True, "Oyun", HAZIR["Oyun"])})
            self.assertEqual(Ayarlar(yol).ekolayzer(), {"hop": EkAyar(True, "Oyun", HAZIR["Oyun"])})
            for bozuk in ("{", "[]", '{"ekolayzer": {"hop": {"acik": true, "kazanclar": [99]}}}'):
                yol.write_text(bozuk)
                self.assertEqual(Ayarlar(yol).ekolayzer(), {})


if __name__ == "__main__":
    unittest.main()
