"""Windows sürümü. Cihaz kararları ve arayüz her sistemde, gerçek ses sistemi yalnızca Windows'ta denenir."""

import os
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from kulak import sistem
from kulak.arayuz import Kablo, Pencere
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

    def test_pil_kulakligin_iki_parcasini_da_bulur(self):
        from kulak.pil import Pil, pil_bul
        d = durum_kur([HOPARLOR, JBL_C, JBL_G], [])
        piller = [Pil("", "", 80, JBL.upper())]
        self.assertEqual([pil_bul(c, piller) for c in (*d.cikislar, *d.girisler)], [80, None, 80])

    def test_tasinan_uygulama_yeni_cihazinda_gorunur(self):
        eski, yeni = oturum(1, "oyun.exe", "h"), oturum(2, "oyun.exe", "jc")
        eski.aktif = False
        u = durum_kur([HOPARLOR, JBL_C], [eski, yeni]).calanlar[0]
        self.assertEqual((u.hedef, u.akislar), ("jc", [1, 2]))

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


class KullanilmayanCihaz(unittest.TestCase):
    """Kullanılmayan cihaz yalnızca adı ve “Bunu kullan” düğmesiyle görünür."""

    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.komutlar = []
        self.p = Pencere(durum_al=lambda: None, uygula=self.komutlar.append, izle=False,
                         ayarlar=Ayarlar(Path(k.name) / "a.json"))
        self.addCleanup(self.p.close)

    def goster(self, *varsayilanlar):
        self.p.goster(durum_kur([replace(h, varsayilan=h.kimlik in varsayilanlar)
                                 for h in (HOPARLOR, DIZI, JBL_C, JBL_G)], []))

    def acik(self):
        return {ad for ad, k in self.p.kartlar.items() if not k.govde.isHidden()}

    def test_yalniz_kullanilan_acik(self):
        self.goster("h", "d")
        self.assertEqual(self.acik(), {"h", "d"})
        self.assertFalse(self.p.kartlar["jc"].kullan.isHidden())
        self.p.kartlar["jc"].kullan.click()
        bekle(80)
        self.assertEqual(self.komutlar, [["set-default-sink", "jc"]])
        self.goster("jc", "d")
        self.assertEqual(self.acik(), {"jc", "d"})

    def test_sutunlar_bosluksuz_dizilir(self):
        self.goster("jc", "d")  # kulaklığın kartı açık, eşi olan mikrofon tek satır
        self.p.show()
        bekle(100)
        k = self.p.kartlar
        for ust, alt in (("jc", "h"), ("jg", "d")):
            self.assertEqual(k[alt].y() - k[ust].geometry().bottom() - 1, 14)
        self.assertEqual(k["jc"].y(), k["jg"].y())
        kablo = self.p._ic.findChild(Kablo)
        self.assertEqual(kablo.uclar(), [(k["jc"].y() - kablo.y() + 38,) * 2])

    def test_daralan_mikrofonun_denemesi_durur(self):
        self.goster("h", "d")
        with mock.patch.object(self.p, "_olcum_degis"), mock.patch.object(self.p, "_dinleme_degis"):
            k = self.p.kartlar["d"]
            k.olc.setChecked(True)
            self.goster("h", "jg")
            self.assertFalse(k.olc.isChecked())


class MikrofonKisayolu(unittest.TestCase):
    """Kısayol, görüşmedeki uygulama varsayılandan başka mikrofon dinlese de sesi keser."""

    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.komutlar, self.bildirilen = [], []
        self.p = Pencere(durum_al=lambda: None, uygula=self.komutlar.append, izle=False,
                         ayarlar=Ayarlar(Path(k.name) / "a.json"))
        self.addCleanup(self.p.close)
        self.p.mikrofon_degisti.connect(self.bildirilen.append)

    def goster(self, *sessizler, dinleyen=True):
        self.p.goster(durum_kur([HOPARLOR, *(replace(g, sessiz=g.kimlik in sessizler) for g in (DIZI, JBL_G))],
                                [oturum(1, "Discord.exe", "jg", False)] if dinleyen else []))

    def bas(self):
        self.komutlar.clear()
        sonuc = self.p.mikrofonu_sustur()
        bekle(80)
        return sonuc, sorted((k[1], k[2]) for k in self.komutlar)

    def test_dinlenen_ve_varsayilan_birlikte_susar_ve_acilir(self):
        self.goster()
        self.assertEqual(self.bas(), (True, [("d", "1"), ("jg", "1")]))
        self.goster("d", "jg")
        self.assertEqual(self.bas(), (False, [("d", "0"), ("jg", "0")]))

    def test_biri_aciksa_once_hepsi_susar(self):
        self.goster("d")
        self.assertEqual(self.bildirilen[-1:], [False])  # tepside kapalı görünüp ses gitmesin
        self.assertEqual(self.bas(), (True, [("jg", "1")]))
        self.assertEqual(self.bildirilen[-1], True)

    def test_gorusme_bitince_de_susturdugunu_acar(self):
        self.goster()
        self.bas()
        self.goster("d", "jg", dinleyen=False)
        self.assertEqual(self.bas(), (False, [("d", "0"), ("jg", "0")]))

    def test_dinleyen_yoksa_yalniz_varsayilan(self):
        self.goster(dinleyen=False)
        self.assertEqual(self.bas(), (True, [("d", "1")]))


class SesCalma(unittest.TestCase):
    def test_anlik_bosalma_sesi_kesmez(self):
        """Yavaş bilgisayarda akış veri bitmeden boşalabilir; ses ancak veri bitince durdurulur."""
        from PySide6.QtCore import QObject, Signal
        from PySide6.QtMultimedia import QAudio
        from kulak import qt_ses

        class SahteCikis(QObject):
            stateChanged = Signal(object)
            duran = 0

            def __init__(self, _aygit, _bicim, ust):
                super().__init__(ust)
                SahteCikis.son = self

            def start(self, veri):
                self.veri = veri

            def stop(self):
                self.duran += 1

        hatalar = []
        with mock.patch.object(qt_ses, "QAudioSink", SahteCikis), mock.patch.object(qt_ses, "_aygit", return_value=True):
            qt_ses.cal(uyg, "x", bytes(44 + 4000), hatalar.append)
            c = SahteCikis.son
            c.stateChanged.emit(QAudio.State.ActiveState)
            c.veri.read(1000)
            c.stateChanged.emit(QAudio.State.IdleState)
            self.assertEqual(c.duran, 0)
            c.stateChanged.emit(QAudio.State.ActiveState)
            c.veri.read(3000)
            c.stateChanged.emit(QAudio.State.IdleState)
            self.assertEqual(c.duran, 1)
        self.assertEqual(hatalar, [])


class ApoArayuz(unittest.TestCase):
    """Equalizer APO eksikken filtreler kapalı durur ve ne yapılacağı yazar."""

    def setUp(self):
        self.sorun = {}
        for ad, deger in (("filtre_sorunu", lambda c: self.sorun.get(c, "kur")), ("MIKROFON_EN_COK", 100)):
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

    def test_eksik_adim_gorunur_ve_giderilince_kaybolur(self):
        c, g = self.p.kartlar["jc"], self.p.kartlar["jg"]
        for k in (c, g):
            self.assertFalse((k.eq or k.gurultu).isEnabled() or k.efekt_d.isEnabled())
            self.assertFalse(k.sorun_kutusu.isHidden())
        self.assertFalse(g.panel_d.isEnabled())
        self.sorun = {"jc": "", "jg": "ac", "h": "yeniden", "d": ""}
        self.p._sorunlari_goster()
        self.assertTrue(c.eq.isEnabled() and c.efekt_d.isEnabled() and c.sorun_kutusu.isHidden())
        self.assertFalse(g.gurultu.isEnabled())
        self.assertIn("bu cihazda", g.sorun_yazi.text())
        h = self.p.kartlar["h"]
        self.assertTrue(h.eq.isEnabled() and h.sorun_d.isHidden() and not h.sorun_kutusu.isHidden())

    def test_yardim_penceresi(self):
        self.p.kartlar["jc"].sorun_d.click()
        self.assertEqual(self.p.acilir.ac.text(), "İndirme sayfasını aç")
        self.p.goster(durum_kur([HOPARLOR, DIZI, JBL_C, JBL_G], []))
        self.assertTrue(self.p.acilir)  # durum yenilenince kapanmaz
        self.p.acilir.close()
        self.sorun = {"jc": "ac"}
        self.p._sorunlari_goster()
        self.p.kartlar["jc"].sorun_d.click()
        with mock.patch.object(sistem, "cihaz_secici_ac", return_value=False):
            self.p.acilir.ac.click()
        self.assertIn("Device Selector", self.p.hata.text())

    def test_uygulama_baska_cihaza_verilir(self):
        satir = next(iter(self.p.calan_panel.satirlar.values()))
        self.assertFalse(satir.hedef.isHidden())
        self.assertEqual(self.p.kartlar["jg"].ses.maximum(), 100)

    def test_kullanici_profili(self):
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

    def assertSessiz(self, seviyeler):
        """Sanal kablo, tamponunda kalan 10 ms'lik eski parçayı arada bir yineler; süren ses ise hatadır."""
        self.assertGreater(len(seviyeler), 10)
        sesli = sum(x > 0 for x in seviyeler)
        self.assertLess(sesli, len(seviyeler) * .15, [round(x, 2) for x in seviyeler])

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

    def test_uygulama_baska_cihaza_tasinir(self):
        import subprocess
        w, d = self.durum()
        if len(d.cikislar) < 2:
            self.skipTest("Tek çıkış var")
        s = subprocess.Popen([sys.executable, "-c", "import winsound\nfor _ in range(20): winsound.PlaySound("
                              "r'C:\\Windows\\Media\\Alarm01.wav', winsound.SND_FILENAME)"])
        self.addCleanup(s.wait)
        self.addCleanup(s.kill)

        def bul(kosul):
            son = time.time() + 15
            while not (u := next((u for u in w.durum_al().calanlar if kosul(u)), None)) and time.time() < son:
                time.sleep(.3)
            return u
        u = bul(lambda u: True)
        self.assertTrue(u)
        hedef = next(c.ad for c in d.cikislar if c.ad != u.hedef)
        w.uygula(["move-sink-input", str(u.akislar[0]), hedef])
        # Eski ses arayüzünü kullanan program (bu da öyle) yeni cihaza ancak yeniden açılınca geçer
        s.kill()
        s.wait()
        time.sleep(1)
        y = subprocess.Popen(s.args)
        self.addCleanup(y.wait)
        self.addCleanup(y.kill)
        self.assertTrue(bul(lambda u: u.hedef == hedef), [(u.hedef, u.akislar) for u in w.durum_al().calanlar])

    def test_ses_dosyasi_eklenir(self):
        from kulak import panel_sesleri
        with tempfile.TemporaryDirectory() as k:
            ad = panel_sesleri.ekle(Path(__file__).parent.parent / "kulak" / "sesler" / "korna.wav", k)
            v = panel_sesleri.yukle(ad, k)
            self.assertAlmostEqual(max(map(abs, v)), .7, places=3)
            self.assertGreater(len(v), 48000)
            (Path(k) / "yazi.mp3").write_text("ses değil")
            with self.assertRaises(panel_sesleri.SesDosyasiHatasi):
                panel_sesleri.ekle(Path(k) / "yazi.mp3", k)

    def test_onizleme_durdurulunca_hemen_susar(self):
        import math
        from kulak import qt_ses
        w, d = self.durum()
        c = next((x for x in d.cikislar if x.etiket.startswith("Speakers (VB-Audio")), None)
        g = next((x for x in d.girisler if "CABLE Output" in x.etiket), None)
        if not (c and g):
            self.skipTest("Sanal kablo yok")
        w.uygula(["set-sink-volume", c.ad, "100%", "100%"])
        w.uygula(["set-source-volume", g.ad, "100%", "100%"])
        seviyeler, hatalar = [], []
        o = qt_ses.Olcer(None, g.ad, seviyeler.append, hatalar.append)
        ton = [.2 * math.sin(.05 * i) for i in range(48000 * 4)]
        for _ in range(3):
            s = qt_ses.onizle(uyg, c.ad, ton, .5, hatalar.append)
            bekle(700)
            self.assertGreater(max(seviyeler, default=0), .3)
            s.durdur()
            s.durdur()
            bekle(250)
            seviyeler.clear()
            bekle(600)
            self.assertSessiz(seviyeler)
        o.durdur()
        self.assertEqual(hatalar, [])

    def test_pil_sorgusu(self):
        self.assertEqual(sistem.piller(), [])  # bu makinede Bluetooth yok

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
        seviyeler.clear()  # sanal kablo, önceki denemeden kalan son parçayı bir kez daha verir
        bekle(500)
        self.assertSessiz(seviyeler)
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

    def test_oturum_acilisi(self):
        from kulak import windows_masaustu as m
        self.assertFalse(m.acik_mi("KulakDeneme"))
        m.ayarla(True, "KulakDeneme")
        self.assertTrue(m.acik_mi("KulakDeneme"))
        m.ayarla(False, "KulakDeneme")
        self.assertFalse(m.acik_mi("KulakDeneme"))


if __name__ == "__main__":
    unittest.main()
