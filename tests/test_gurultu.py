import unittest

from kulak.cozumleyici import coz
from kulak.gurultu import SEVIYELER, Gurultu, GurultuAyar, ayar_komutu, filtre_metni
from tests.ornekler import *
from tests.test_ekolayzer import SahteSurec


class GurultuTesti(unittest.TestCase):
    def test_filtre_metni(self):
        m = filtre_metni("mik1", GurultuAyar(True, "Güçlü"))
        self.assertIn('filter.smart.target = { node.name = "mik1" }', m)
        self.assertIn('node.name = "kulak_ge.mik1"', m)
        self.assertIn('media.class = Audio/Source', m)
        self.assertIn(f'"VAD Threshold (%)" = {SEVIYELER["Güçlü"]}', m)

    def test_ayar_komutu(self):
        k = ayar_komutu("7", GurultuAyar(True, "Hafif"))
        self.assertEqual(k[:4], ["pw-cli", "set-param", "7", "Props"])
        self.assertIn('"rnnoise:VAD Threshold (%)" 0.0', k[4])

    def test_filtre_gizlenir_dinleyen_uygulama_gercek_mikrofonda_gorunur(self):
        f = dict(dugum("kulak_ge.mik1", "x", ses=(100,), object__id="70"), index=9)
        d = coz(uygulama_dokumu((), [akis(1, "Discord", 9, False), akis(2, "", 8, False, node__name="kulak_ge_giris.mik1")],
                                (), [dict(DAHILI_MIK, index=8), f]), {})
        self.assertEqual([g.ad for g in d.girisler], ["mik1"])
        self.assertEqual([(u.etiket, u.hedef) for u in d.dinleyenler], [("Discord", "mik1")])
        self.assertEqual(d.mikrofon_filtreleri, {"mik1": "70"})

    def test_mikrofona_baslar_ve_seviye_canli_degisir(self):
        baslayan = []
        g = Gurultu(lambda c, m: baslayan.append(c) or SahteSurec())
        d = coz(dokum([HOPARLOR], [BT_MIK]), {})
        g.ayarla(BT_MIK["name"], GurultuAyar(True, "Normal"))
        g.denkle(d)
        self.assertEqual(baslayan, [BT_MIK["name"]])
        d.mikrofon_filtreleri = {BT_MIK["name"]: "5"}
        g.ayarla(BT_MIK["name"], GurultuAyar(True, "Güçlü"))
        self.assertEqual(g.denkle(d), [ayar_komutu("5", GurultuAyar(True, "Güçlü"))])

    def test_ses_degistirici_gurultu_engellemeden_sonra_gelir(self):
        m = filtre_metni("m", GurultuAyar(True, "Normal", "Robot"))
        self.assertIn('{ output = "rnnoise:Output" input = "ses:In" }', m)
        self.assertIn('"Perde" = 0.0 "Robot" = 1.0 "Telsiz" = 0.0', m)
        yalniz = filtre_metni("m", GurultuAyar(False, "Normal", "Kalın"))
        self.assertNotIn("rnnoise", yalniz)
        self.assertIn('"Perde" = -5.0', yalniz)

    def test_ses_degisince_surec_yeniden_baslamaz_acilinca_baslar(self):
        baslayan = []
        g = Gurultu(lambda c, m: baslayan.append(SahteSurec()) or baslayan[-1])
        d = coz(dokum([], [DAHILI_MIK]), {})
        g.ayarla("mik1", GurultuAyar(False, "Normal", "Kalın"))
        g.denkle(d)
        self.assertEqual(len(baslayan), 1)
        d.mikrofon_filtreleri = {"mik1": "5"}
        g.ayarla("mik1", GurultuAyar(False, "Normal", "Robot"))
        k, = g.denkle(d)
        self.assertIn('"ses:Robot" 1.0', k[4])
        g.ayarla("mik1", GurultuAyar(True, "Normal", "Robot"))  # zincir değişti
        g.denkle(d)
        self.assertEqual([s.calisiyor for s in baslayan], [False, True])
        g.ayarla("mik1", GurultuAyar(False, "Normal"))
        g.denkle(d)
        self.assertFalse(baslayan[-1].calisiyor)

    def test_gecersiz_ses(self):
        with self.assertRaises(ValueError):
            GurultuAyar(True, "Normal", "yok").dogrula()

    def test_gecersiz_seviye(self):
        with self.assertRaises(ValueError):
            GurultuAyar(True, "yok").dogrula()


if __name__ == "__main__":
    unittest.main()
