"""Pil, oturum açılışı, kısayol adı ve arka planda çalışma."""

import tempfile
import unittest
from pathlib import Path

from kulak import baslangic, tema
from kulak.ayarlar import Ayarlar
from kulak.cozumleyici import coz
from kulak.kisayol import tus_adi
from kulak.pil import Pil, pil_bul
from tests.ornekler import *
from tests.test_arayuz import bekle
from tests.test_ekolayzer import SahteSurec
from kulak.arayuz import Pencere

JBL = Pil("AA:BB:CC:DD:EE:01", "JBL Tune 530BT", 80)


class PilTesti(unittest.TestCase):
    def test_adresle_eslesir(self):
        c = coz(dokum([BT_CIKIS, HOPARLOR], [], [BT_KART, kart(44)]), {}).cikislar
        self.assertEqual([pil_bul(x, [JBL]) for x in c], [80, None])

    def test_usb_kulaklik_model_adiyla_eslesir(self):
        c = coz(dokum([dugum("u", "HyperX Cloud", 7, device__bus="usb")], [], [kart(7)]), {}).cikislar[0]
        self.assertEqual(pil_bul(c, [Pil("", "HyperX Cloud", 40)]), 40)
        self.assertIsNone(pil_bul(c, [Pil("", "", 40), JBL]))


class Baslangic(unittest.TestCase):
    def test_ac_kapat(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "autostart" / "kulak.desktop"
            self.assertFalse(baslangic.acik_mi(yol))
            baslangic.ayarla(True, yol)
            self.assertTrue(baslangic.acik_mi(yol))
            m = yol.read_text()
            self.assertIn("Name=Kulak", m)
            self.assertRegex(m, r'Exec=".*/kulak-ac" --gizli')
            baslangic.ayarla(False, yol)
            baslangic.ayarla(False, yol)
            self.assertFalse(yol.exists())


    def test_menuye_ekle(self):
        with tempfile.TemporaryDirectory() as k:
            baslangic.menuye_ekle(Path(k))
            m = (Path(k) / "applications" / "kulak.desktop").read_text()
            self.assertRegex(m, r'Exec=".*/kulak-ac"\n')
            self.assertIn("Icon=kulak\n", m)
            self.assertIn("<svg", (Path(k) / "icons/hicolor/scalable/apps/kulak.svg").read_text())


class Simge(unittest.TestCase):
    def test_simgeler_cizilir_ve_farklidir(self):
        a, b = (tema.uygulama_simgesi(s).pixmap(22, 22).toImage() for s in (False, True))
        self.assertGreater(a.pixelColor(11, 2).alpha(), 200)
        self.assertNotEqual(a, b)


class Kisayol(unittest.TestCase):
    def test_tus_adi(self):
        self.assertEqual(tus_adi(0x1200004D), "Meta+Shift+M")
        self.assertEqual(tus_adi(0), "")


class ArkaPlan(unittest.TestCase):
    def setUp(self):
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        self.komutlar, self.durumlar = [], []
        self.p = Pencere(uygula=self.komutlar.append, izle=False, eq_baslat=lambda *_: SahteSurec(),
                         ayarlar=Ayarlar(Path(self.k.name) / "a.json"))
        self.addCleanup(self.p.cik)
        self.p.mikrofon_degisti.connect(self.durumlar.append)

    def goster(self, sessiz=False):
        self.p.goster(coz(dokum([BT_CIKIS], [dict(DAHILI_MIK, mute=sessiz)], [BT_KART]), {"default_source_name": "mik1"}))

    def test_pencere_kapaninca_filtre_surer_cikinca_durur(self):
        self.p.arka_planda = True
        self.goster()
        self.p.show()
        self.p.kartlar[BT_CIKIS["name"]].eq.acik.click()
        surec = next(iter(self.p._eq._surecler.values()))
        self.p.close()
        self.assertTrue(self.p.isHidden() and surec.calisiyor)
        self.p.cik()
        self.assertFalse(surec.calisiyor)

    def test_ciktiktan_sonra_gelen_haber_filtreyi_yeniden_baslatmaz(self):
        self.goster()
        self.p.kartlar[BT_CIKIS["name"]].eq.acik.click()
        self.p.cik()
        self.goster()
        self.p.yenile()
        self.assertEqual(self.p._eq._surecler, {})

    def test_gizlenince_mikrofon_denemesi_biter(self):
        self.p.arka_planda = True
        self.goster()
        self.p.show()
        s = SahteQ()
        self.p._surec = lambda _: s
        self.p.kartlar["mik1"].olc.click()
        self.assertIsNotNone(self.p._olcum)
        self.p.close()
        self.assertIsNone(self.p._olcum)
        self.assertFalse(self.p.kartlar["mik1"].olc.isChecked())

    def test_kisayol_varsayilan_mikrofonu_susturur_ve_acar(self):
        self.goster()
        self.assertEqual(self.p.mikrofonu_sustur(), True)
        self.assertEqual(self.p.mikrofonu_sustur(), False)
        bekle(120)
        self.assertEqual(self.komutlar[-1], ["set-source-mute", "mik1", "0"])
        self.assertEqual(self.durumlar, [False, True, False])

    def test_tepsiden_kulaklik_susturma(self):
        from kulak.kisayol import Kisayol
        from kulak.tepsi import Tepsi
        t = Tepsi(self.p, Kisayol("deneme"))
        yazilar = [a.text() for a in t.menu.actions()]
        self.assertEqual(yazilar.index("Kulaklığı sustur"), yazilar.index("Mikrofonu sustur") + 1)
        self.assertFalse(t.cikis.isEnabled())
        for cihaz, yazi in ((BT_CIKIS, "Kulaklığı sustur"), (HOPARLOR, "Hoparlörü sustur")):
            self.p.goster(coz(dokum([cihaz], [], [BT_KART]), {"default_sink_name": cihaz["name"]}))
            self.assertEqual((t.cikis.text(), t.cikis.isChecked()), (yazi, False))
            t.cikis.trigger()
            self.assertTrue(t.cikis.isChecked())
            bekle(80)
            self.assertEqual(self.komutlar[-1], ["set-sink-mute", cihaz["name"], "1"])

    def test_mikrofon_yoksa_susturma_bir_sey_yapmaz(self):
        self.p.goster(coz(dokum([HOPARLOR]), {}))
        self.assertIsNone(self.p.mikrofonu_sustur())
        self.assertEqual(self.durumlar, [None])

    def test_pil_kartta_gorunur(self):
        self.goster()
        self.p.pilleri_goster([JBL])
        self.assertIn("pil %80", self.p.kartlar[BT_CIKIS["name"]].alt.text())
        self.goster()
        self.assertIn("pil %80", self.p.kartlar[BT_CIKIS["name"]].alt.text())


class SahteQ:
    """Pencerenin kullandığı QProcess yüzeyi."""

    class _Sinyal:
        def connect(self, _):
            pass

    readyReadStandardOutput = finished = _Sinyal()

    def blockSignals(self, _):
        pass

    kill = deleteLater = lambda self: None

    def waitForFinished(self, _):
        return True


if __name__ == "__main__":
    unittest.main()
