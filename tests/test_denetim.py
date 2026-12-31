import unittest

from kulak.cozumleyici import coz
from kulak.denetim import (dinleme_komutu, olay_onemli_mi, ses_komutu, sessiz_komutu,
                                    varsayilan_komutu)
from tests.ornekler import *

D = coz(dokum([JAK_KULAKLIK], [BT_MIK, JAK_MIK]), {})
CIKIS = D.cikislar[0]
MONO = next(g for g in D.girisler if g.ad == BT_MIK["name"])


class Komutlar(unittest.TestCase):
    def test_stereo_ses_dengeyi_korur(self):
        self.assertEqual(ses_komutu(CIKIS, 60, 50), ["set-sink-volume", "jak", "30%", "60%"])

    def test_tek_kanal_ses(self):
        self.assertEqual(ses_komutu(MONO, 70, 0), ["set-source-volume", MONO.ad, "70%"])

    def test_ses_siniri(self):
        self.assertEqual(ses_komutu(CIKIS, 140, 0)[2:], ["100%", "100%"])
        self.assertEqual(ses_komutu(MONO, 170, 0)[2:], ["150%"])

    def test_sessiz_ve_varsayilan(self):
        self.assertEqual(sessiz_komutu(MONO, True), ["set-source-mute", MONO.ad, "1"])
        self.assertEqual(varsayilan_komutu(CIKIS), ["set-default-sink", "jak"])

    def test_dinleme(self):
        self.assertEqual(dinleme_komutu(MONO, CIKIS)[1:], ["-C", MONO.ad, "-P", "jak"])

    def test_istemci_olaylari_haric_yenileme_yapar(self):
        for o in ("Event 'change' on sink #59", "Event 'new' on source #61",
                  "Event 'remove' on card #90", "Event 'change' on server"):
            self.assertTrue(olay_onemli_mi(o), o)
        for o in ("Event 'new' on client #500", "Event 'change' on module #3", ""):
            self.assertFalse(olay_onemli_mi(o), o)


if __name__ == "__main__":
    unittest.main()
