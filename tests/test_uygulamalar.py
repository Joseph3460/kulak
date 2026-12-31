import unittest

from kulak.cozumleyici import coz
from kulak.denetim import (olay_onemli_mi, uygulama_ses_komutlari, uygulama_sessiz_komutlari,
                           uygulama_tasi_komutlari)
from tests.ornekler import *

HOP = dict(HOPARLOR, index=5)
MIK = dict(DAHILI_MIK, index=8)
MON = dict(MONITOR, index=5)


def calan(*a):
    return coz(uygulama_dokumu(a, (), [HOP]), {}).calanlar


class Uygulamalar(unittest.TestCase):
    def test_alsa_eklenti_adi_sadelesir(self):
        u, = calan(akis(3, "ALSA plug-in [sober]", 5, sessiz=True,
                        pipewire__access__portal__app_id="org.vinegarhq.Sober"))
        self.assertEqual((u.etiket, u.simge, u.hedef, u.sessiz, u.ses),
                         ("Sober", "org.vinegarhq.Sober", "hop", True, 100))

    def test_ayni_uygulamanin_akislari_tek_satir(self):
        u, = calan(akis(3, "Zen", 5, ses=(40, 40), sessiz=True), akis(4, "Zen", 5, ses=(70, 70)))
        self.assertEqual((u.akislar, u.ses, u.sessiz), ([3, 4], 70, False))

    def test_kendi_araclarimiz_ve_bildirimler_gizli(self):
        self.assertEqual(calan(akis(1, "paplay"), akis(2, "x", node__name="output.pw-loopback-12"),
                               akis(3, "Sistem", media__role="event")), [])

    def test_mikrofon_dinleyen_gorunur_ekran_sesi_kaydeden_gorunmez(self):
        d = coz(uygulama_dokumu((), [akis(1, "Discord", 8, False), akis(2, "OBS", 9, False)],
                                [HOP], [MIK, dict(MON, index=9)]), {})
        self.assertEqual([(u.etiket, u.hedef, u.cikis) for u in d.dinleyenler], [("Discord", "mik1", False)])

    def test_adsiz_uygulama(self):
        a = akis(1, "", 5, application__process__binary="oyun")
        self.assertEqual(calan(a)[0].etiket, "Oyun")
        self.assertEqual(calan(akis(1, "", 5))[0].etiket, "Bilinmeyen uygulama")

    def test_komutlar_tum_akislara_gider(self):
        u, = calan(akis(3, "Zen", 5), akis(4, "Zen", 5))
        self.assertEqual(uygulama_ses_komutlari(u, 30), [["set-sink-input-volume", "3", "30%"],
                                                         ["set-sink-input-volume", "4", "30%"]])
        self.assertEqual(uygulama_sessiz_komutlari(u, True)[1], ["set-sink-input-mute", "4", "1"])
        self.assertEqual(uygulama_tasi_komutlari(u, "hop")[0], ["move-sink-input", "3", "hop"])

    def test_uygulama_olaylari_yenileme_yapar(self):
        self.assertTrue(olay_onemli_mi("Event 'new' on sink-input #7"))
        self.assertTrue(olay_onemli_mi("Event 'remove' on source-output #7"))
        self.assertFalse(olay_onemli_mi("Event 'new' on client #7"))


if __name__ == "__main__":
    unittest.main()
