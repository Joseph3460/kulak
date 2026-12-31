"""Windows sürümü. Cihaz kararları ve arayüz her sistemde, gerçek ses sistemi yalnızca Windows'ta denenir."""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from kulak import sistem
from kulak.arayuz import Pencere
from kulak.ayarlar import Ayarlar
from kulak.cozumleyici import Tur
from kulak.windows_model import HamCihaz, HamOturum, durum_kur, kanal_degerleri

uyg = QApplication.instance() or QApplication([])
WIN = sys.platform == "win32"
JBL, USB, IC = "{aaaa1111-0000-0000-0000-000000000001}", "{bbbb1111-0000-0000-0000-000000000002}", \
    "{00000000-0000-0000-FFFF-FFFFFFFFFFFF}"


def ham(kimlik, urun, bicim, veriyolu, kap=IC, cikis=True, aciklama="", sesler=(50, 50), **k):
    return HamCihaz(kimlik, f"{aciklama} ({urun})", aciklama, urun, bicim, veriyolu, kap, list(sesler),
                    k.get("sessiz", False), k.get("varsayilan", False), cikis)


HOPARLOR = ham("h", "Realtek(R) Audio", 1, "HDAUDIO", aciklama="Hoparlör", varsayilan=True)
DIZI = ham("d", "Realtek(R) Audio", 4, "HDAUDIO", cikis=False, aciklama="Mikrofon Dizisi", varsayilan=True)
JBL_C = ham("jc", "JBL Tune 530BT", 3, "BTHENUM", JBL, aciklama="Kulaklık")
JBL_G = ham("jg", "JBL Tune 530BT", 5, "BTHHFENUM", JBL, False, "Kulaklıklı Mikrofon", (80,))


def oturum(no, yol, cihaz="h", cikis=True, ses=100, sessiz=False, ad=""):
    return HamOturum(no, yol, ad, ses, sessiz, cihaz, cikis)


def bekle(ms):
    dongu = QEventLoop()
    QTimer.singleShot(ms, dongu.quit)
    dongu.exec()


class Model(unittest.TestCase):
    def turler(self, *c):
        d = durum_kur(c, [])
        return {x.ad: (x.tur, x.baglanti, x.etiket) for x in d.cikislar + d.girisler}

    def test_dahili_ve_bluetooth(self):
        self.assertEqual(self.turler(HOPARLOR, DIZI, JBL_C, JBL_G), {
            "h": (Tur.HOPARLOR, "Dahili", "Hoparlör"),
            "d": (Tur.DAHILI_MIKROFON, "Dahili", "Dahili mikrofon"),
            "jc": (Tur.KULAKLIK, "Bluetooth", "JBL Tune 530BT"),
            "jg": (Tur.KULAKLIK_MIKROFONU, "Bluetooth", "JBL Tune 530BT")})

    def test_mikrofonlu_kulaklik_eslenir_dahililer_eslenmez(self):
        d = durum_kur([HOPARLOR, DIZI, JBL_C, JBL_G], [])
        es = {c.ad: c.es for c in d.cikislar + d.girisler}
        self.assertEqual(es, {"h": None, "d": None, "jc": "jg", "jg": "jc"})

    def test_usb_kulaklik_kendini_hoparlor_sansa_da_taninir(self):
        t = self.turler(ham("uc", "2- HyperX Cloud", 1, "USB", USB), ham("ug", "2- HyperX Cloud", 4, "USB", USB, False))
        self.assertEqual(t["uc"], (Tur.KULAKLIK, "USB", "HyperX Cloud"))
        self.assertEqual(t["ug"], (Tur.KULAKLIK_MIKROFONU, "USB", "HyperX Cloud"))

    def test_digerleri(self):
        t = self.turler(ham("k", "Realtek(R) Audio", 3, "HDAUDIO"), ham("e", "NVIDIA High Definition Audio", 9, "HDAUDIO"),
                        ham("m", "Fifine", 4, "USB", USB, False), ham("v", "VB-Audio Cable", 1, "ROOT", aciklama="CABLE Input"))
        self.assertEqual(t["k"], (Tur.KULAKLIK, "Kablolu", "Kablolu kulaklık"))
        self.assertEqual(t["e"][:2], (Tur.EKRAN, "HDMI"))
        self.assertEqual(t["m"], (Tur.HARICI_MIKROFON, "USB", "Fifine"))
        self.assertEqual(t["v"], (Tur.HOPARLOR, "Sanal", "CABLE Input (VB-Audio Cable)"))

    def test_ayni_etiketler_ayirt_edilir(self):
        t = self.turler(ham("a", "NVIDIA Audio", 9, "HDAUDIO", aciklama="LG"), ham("b", "NVIDIA Audio", 9, "HDAUDIO", aciklama="Dell"))
        self.assertEqual((t["a"][2], t["b"][2]), ("LG (NVIDIA Audio)", "Dell (NVIDIA Audio)"))

    def test_eski_windows_bluetooth_ekleri_silinir(self):
        t = self.turler(ham("a", "JBL Tune 530BT Stereo", 3, "BTHENUM", JBL),
                        ham("b", "JBL Tune 530BT Hands-Free AG Audio", 5, "BTHHFENUM", JBL, False))
        self.assertEqual((t["a"][2], t["b"][2]), ("JBL Tune 530BT", "JBL Tune 530BT"))

    def test_ses_ve_denge(self):
        c = durum_kur([ham("x", "A", 1, "USB", sesler=(80, 40))], []).cikislar[0]
        self.assertEqual((c.ses, c.denge, c.kanal_sayisi), (80, -50, 2))
        c = durum_kur([ham("x", "A", 1, "USB", sesler=(80,))], []).cikislar[0]
        self.assertEqual((c.ses, c.denge, c.kanal_sayisi), (80, None, 1))

    def test_cok_kanalli_cihazda_denge(self):
        self.assertEqual(kanal_degerleri(1, [70]), [70])
        self.assertEqual(kanal_degerleri(2, [70]), [70, 70])
        self.assertEqual(kanal_degerleri(2, [70, 30]), [70, 30])
        self.assertEqual(kanal_degerleri(4, [70, 30]), [70, 30, 70, 30])
        # 7.1: ön sol, ön sağ, orta, bas, arka sol, arka sağ, yan sol, yan sağ
        self.assertEqual(kanal_degerleri(8, [70, 30]), [70, 30, 70, 70, 70, 30, 70, 30])

    def test_uygulama_oturumlari_birlesir(self):
        d = durum_kur([HOPARLOR, DIZI], [oturum(1, r"C:\D\Discord.exe", ad="Discord", ses=40, sessiz=True),
                                         oturum(2, r"C:\D\Discord.exe", ad="Discord", ses=70),
                                         oturum(3, r"C:\O\oyun.exe"), oturum(4, r"C:\D\Discord.exe", "d", False, ad="Discord")])
        self.assertEqual([(u.etiket, u.akislar, u.ses, u.sessiz) for u in d.calanlar],
                         [("Discord", [1, 2], 70, False), ("Oyun", [3], 100, False)])
        self.assertEqual([(u.etiket, u.hedef) for u in d.dinleyenler], [("Discord", "d")])


class TemelArayuz(unittest.TestCase):
    """Filtre altyapısı olmayan sistemde yalnızca çalışan özellikler görünür."""

    def setUp(self):
        for ad, deger in (("FILTRE", False), ("UYGULAMA_TASIMA", False), ("MIKROFON_EN_COK", 100)):
            y = mock.patch.object(sistem, ad, deger)
            y.start()
            self.addCleanup(y.stop)
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.komutlar = []
        self.p = Pencere(durum_al=lambda: None, uygula=self.komutlar.append, izle=False,
                         ayarlar=Ayarlar(Path(k.name) / "a.json"))
        self.addCleanup(self.p.close)
        self.p.goster(durum_kur([HOPARLOR, DIZI, JBL_C, JBL_G], [oturum(1, "oyun.exe")]))

    def test_filtre_isteyenler_gizli(self):
        for k in self.p.kartlar.values():
            self.assertEqual((k.eq, k.gurultu, k.efekt_d, k.panel_d), (None, None, None, None))
        self.assertEqual(self.p.kartlar["jg"].ses.maximum(), 100)
        self.assertTrue(next(iter(self.p.calan_panel.satirlar.values())).hedef.isHidden())

    def test_yalniz_kullanici_profilleri(self):
        self.assertEqual(self.p.profil_adlari(), [])
        self.assertTrue(self.p.profil_kaydet("Gece"))
        self.p.profil_uygula("Gece")
        bekle(80)
        self.assertIn(["set-sink-volume", "h", "50%", "50%"], self.komutlar)

    def test_temel_komutlar(self):
        self.p.kartlar["jc"].ses.setValue(30)
        self.assertTrue(self.p.mikrofonu_sustur())
        bekle(80)
        self.assertEqual(self.komutlar, [["set-sink-volume", "jc", "30%", "30%"], ["set-source-mute", "d", "1"]])


class Gosterge(unittest.TestCase):
    def test_kisa_sure_gorunur_odagi_almaz(self):
        from PySide6.QtCore import Qt
        from kulak import windows_masaustu as m
        m.ekranda_goster("", "Mikrofon kapalı", 60)
        self.assertEqual(m._gosterge.text(), "Mikrofon kapalı")
        self.assertTrue(m._gosterge.isVisible())
        self.assertTrue(m._gosterge.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))
        bekle(150)
        self.assertFalse(m._gosterge.isVisible())


@unittest.skipUnless(WIN, "Windows gerekir")
class GercekWindows(unittest.TestCase):
    def durum(self):
        from kulak import windows_ses
        d = windows_ses.durum_al()
        if not d.cikislar or not d.girisler:
            self.assertFalse(os.environ.get("KULAK_SES_SART"), "Sanal ses kartı kurulu olmalıydı")
            self.skipTest("Ses cihazı yok")
        return windows_ses, d

    def test_ses_denge_ve_susturma(self):
        w, d = self.durum()
        for liste, tur in (("cikislar", "sink"), ("girisler", "source")):
            c = getattr(d, liste)[0]
            degerler = ["40%", "20%"] if c.kanal_sayisi == 2 else ["40%"]
            w.uygula([f"set-{tur}-volume", c.ad, *degerler])
            w.uygula([f"set-{tur}-mute", c.ad, "1"])
            y = getattr(w.durum_al(), liste)[0]
            self.assertEqual((y.ses, y.denge, y.sessiz), (40, -50 if c.kanal_sayisi == 2 else None, True))
            w.uygula([f"set-{tur}-mute", c.ad, "0"])
            self.assertFalse(getattr(w.durum_al(), liste)[0].sessiz)

    def test_varsayilan(self):
        w, d = self.durum()
        for c, tur in ((d.cikislar[-1], "sink"), (d.girisler[-1], "source")):
            w.uygula([f"set-default-{tur}", c.ad])
            y = w.durum_al()
            self.assertEqual([x.ad for x in (y.cikislar if c.cikis else y.girisler) if x.varsayilan], [c.ad])

    def test_uygulama_sesi(self):
        import subprocess
        w, d = self.durum()
        s = subprocess.Popen([sys.executable, "-c", "import winsound,time\nfor _ in range(20): winsound.PlaySound("
                              "r'C:\\Windows\\Media\\Alarm01.wav', winsound.SND_FILENAME)"])
        self.addCleanup(s.wait)
        self.addCleanup(s.kill)
        son = time.time() + 15
        while not (calan := w.durum_al().calanlar) and time.time() < son:
            time.sleep(.3)
        self.assertEqual(len(calan), 1)
        no = str(calan[0].akislar[0])
        w.uygula(["set-sink-input-volume", no, "35%"])
        w.uygula(["set-sink-input-mute", no, "1"])
        u = w.durum_al().calanlar[0]
        self.assertEqual((u.ses, u.sessiz), (35, True))
        self.assertTrue(u.simge.lower().endswith(".exe"))
        w.uygula(["set-sink-input-mute", no, "0"])

    def test_izleyici_degisikligi_gorur(self):
        w, d = self.durum()
        geldi = []
        i = w.Izleyici()
        i.degisti.connect(lambda: geldi.append(1))
        bekle(1500)
        geldi.clear()
        bekle(1500)
        self.assertEqual(geldi, [])
        w.uygula(["set-sink-mute", d.cikislar[0].ad, "1"])
        bekle(1800)
        w.uygula(["set-sink-mute", d.cikislar[0].ad, "0"])
        i.kapat()
        self.assertTrue(geldi)

    def test_ses_denemesi_mikrofona_ulasir(self):
        """Sanal kabloda çıkışa verilen ses mikrofondan duyulur."""
        from kulak import qt_ses
        from kulak.sinama import test_sesi
        w, d = self.durum()
        c = next((x for x in d.cikislar if x.etiket.startswith("Speakers (VB-Audio")), None)
        g = next((x for x in d.girisler if "CABLE Output" in x.etiket), None)
        if not (c and g):
            self.assertFalse(os.environ.get("KULAK_SES_SART"), "Sanal kablo bulunamadı")
            self.skipTest("Sanal kablo yok")
        self.assertEqual(c.kanal_sayisi, 2)
        w.uygula(["set-sink-volume", c.ad, "100%", "100%"])
        w.uygula(["set-source-volume", g.ad, "100%", "100%"])
        seviyeler, hatalar = [], []
        o = qt_ses.Olcer(None, g.ad, seviyeler.append, hatalar.append)
        bekle(500)
        self.assertEqual(max(seviyeler, default=0), 0)
        for sag in (False, True):
            seviyeler.clear()
            qt_ses.cal(uyg, c.ad, test_sesi(sag), hatalar.append)
            bekle(1500)
            self.assertGreater(max(seviyeler, default=0), .5)
        o.durdur()
        self.assertEqual(hatalar, [])

    def test_dinleme_baslar(self):
        from kulak import qt_ses
        _, d = self.durum()
        hatalar = []
        s = qt_ses.Dinleyici(None, d.girisler[0].ad, d.cikislar[0].ad, hatalar.append)
        bekle(800)
        self.assertTrue(s.calisiyor)
        s.durdur()
        self.assertEqual(hatalar, [])

    def test_kisayol(self):
        import ctypes
        k = sistem.Kisayol("deneme")
        geldi = []
        k.basildi.connect(lambda: geldi.append(1))
        self.assertTrue(k.kaydol())
        self.assertEqual(k.tus, "Ctrl+Shift+F9")
        for bayrak in (0, 2):
            for tus in (0x11, 0x10, 0x78):
                ctypes.windll.user32.keybd_event(tus, 0, bayrak, 0)
        bekle(500)
        k.birak()
        self.assertEqual(geldi, [1])

    def test_oturum_acilisi(self):
        from kulak import windows_masaustu as m
        self.assertFalse(m.acik_mi("KulakDeneme"))
        m.ayarla(True, "KulakDeneme")
        self.assertTrue(m.acik_mi("KulakDeneme"))
        m.ayarla(False, "KulakDeneme")
        self.assertFalse(m.acik_mi("KulakDeneme"))


if __name__ == "__main__":
    unittest.main()
