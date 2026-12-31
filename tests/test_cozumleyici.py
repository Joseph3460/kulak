import unittest

from kulak.cozumleyici import Tur, coz, denge_uygula
from tests.ornekler import *


def cozumle(cikislar=(), girisler=(), kartlar=(), vc="", vg=""):
    return coz(dokum(cikislar, girisler, kartlar),
               {"default_sink_name": vc, "default_source_name": vg})


class Algilama(unittest.TestCase):
    def test_kulaklik_takili_degilken_yalnizca_dahili_cihazlar(self):
        d = cozumle([HOPARLOR, HDMI_BOS], [MONITOR, DAHILI_MIK, JAK_MIK_BOS], [kart(44)])
        self.assertEqual([(c.ad, c.tur) for c in d.cikislar], [("hop", Tur.HOPARLOR)])
        self.assertEqual([(c.ad, c.tur) for c in d.girisler], [("mik1", Tur.DAHILI_MIKROFON)])

    def test_mikrofonlu_kablolu_kulaklik_iki_bagli_cihaz(self):
        d = cozumle([JAK_KULAKLIK], [DAHILI_MIK, JAK_MIK], [kart(44)])
        k, m = d.cikislar[0], d.girisler[0]
        self.assertEqual((k.tur, m.tur), (Tur.KULAKLIK, Tur.KULAKLIK_MIKROFONU))
        self.assertEqual((k.es, m.es), ("mik2", "jak"))
        self.assertIsNone(d.girisler[1].es)

    def test_mikrofonsuz_kablolu_kulaklik_es_almaz(self):
        d = cozumle([JAK_KULAKLIK], [DAHILI_MIK, JAK_MIK_BOS], [kart(44)])
        self.assertIsNone(d.cikislar[0].es)

    def test_kulaklik_hoparlorden_once_gelir(self):
        d = cozumle([HOPARLOR, BT_CIKIS], [], [kart(44), BT_KART])
        self.assertEqual([c.tur for c in d.cikislar], [Tur.KULAKLIK, Tur.HOPARLOR])

    def test_bluetooth_sanal_mikrofonu_adresle_eslesir(self):
        d = cozumle([BT_CIKIS], [BT_MIK], [BT_KART])
        self.assertEqual(d.cikislar[0].es, BT_MIK["name"])
        self.assertEqual(d.girisler[0].tur, Tur.KULAKLIK_MIKROFONU)
        self.assertEqual(d.girisler[0].baglanti, "Bluetooth")

    def test_bluetooth_mikrofonu_kapaliysa_acan_profil_onerilir(self):
        c = cozumle([BT_CIKIS], [], [BT_KART]).cikislar[0]
        self.assertEqual((c.kart_adi, c.mikrofon_profili), ("kart90", "headset-head-unit"))

    def test_arama_modunda_muzik_profiline_donus_onerilir(self):
        k = dict(BT_KART, active_profile="headset-head-unit")
        c = cozumle([BT_CIKIS], [BT_MIK], [k]).cikislar[0]
        self.assertEqual((c.mikrofon_profili, c.muzik_profili), (None, "a2dp-sink"))

    def test_usb_mikrofonlu_kulaklik(self):
        o = {"device__bus": "usb", "device__product__name": "HyperX Cloud"}
        d = cozumle([dugum("uc", "HyperX Cloud Analog Stereo", 7, **o)],
                    [dugum("ug", "HyperX Cloud Mono", 7, **o)], [kart(7, device__bus="usb")])
        self.assertEqual((d.cikislar[0].tur, d.cikislar[0].es), (Tur.KULAKLIK, "ug"))
        self.assertEqual((d.cikislar[0].etiket, d.cikislar[0].baglanti), ("HyperX Cloud", "USB"))

    def test_yalniz_usb_mikrofon_harici_mikrofondur(self):
        d = cozumle([], [dugum("ug", "Blue Yeti", 7, device__bus="usb")], [kart(7)])
        self.assertEqual((d.girisler[0].tur, d.girisler[0].es), (Tur.HARICI_MIKROFON, None))

    def test_iki_usb_kulaklik_birbirine_karismaz(self):
        u = {"device__bus": "usb"}
        d = cozumle([dugum("a", "A", 7, **u), dugum("b", "B", 8, **u)],
                    [dugum("bm", "B", 8, **u), dugum("am", "A", 7, **u)], [kart(7), kart(8)])
        self.assertEqual({c.ad: c.es for c in d.cikislar}, {"a": "am", "b": "bm"})


class Bilgiler(unittest.TestCase):
    def test_ozel_ad_korunur_karmasik_ad_sadelesir(self):
        d = cozumle([JAK_KULAKLIK], [JAK_MIK], [kart(44)])
        self.assertEqual(d.cikislar[0].etiket, "Kablolu kulaklık")
        self.assertEqual(d.girisler[0].etiket, "Havit Headphone")

    def test_varsayilan_ses_denge_ve_sessiz(self):
        c = cozumle([dugum("x", "X", ses=(80, 40), sessiz=True)], vc="x").cikislar[0]
        self.assertTrue(c.varsayilan and c.sessiz)
        self.assertEqual((c.ses, c.denge), (80, -50))

    def test_tek_kanalda_denge_yok(self):
        self.assertIsNone(cozumle([dugum("x", "X", ses=(80,))]).cikislar[0].denge)

    def test_bos_dokum(self):
        d = coz({}, {})
        self.assertEqual((d.cikislar, d.girisler), ([], []))


class Denge(unittest.TestCase):
    def test_denge_uygula(self):
        self.assertEqual(denge_uygula(80, 0), (80, 80))
        self.assertEqual(denge_uygula(80, -50), (80, 40))
        self.assertEqual(denge_uygula(80, 100), (0, 80))


if __name__ == "__main__":
    unittest.main()
