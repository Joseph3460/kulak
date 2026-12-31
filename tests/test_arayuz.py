import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from kulak.acilir import PanelPenceresi
from kulak.arayuz import Kablo, Pencere
from kulak.ayarlar import Ayarlar
from kulak.cozumleyici import coz
from kulak.ekolayzer import HAZIR
from kulak.gurultu import GurultuAyar
from tests.ornekler import *
from tests.test_ekolayzer import SahteSurec

uyg = QApplication.instance() or QApplication([])
BT_AD, BT_MIK_AD = BT_CIKIS["name"], BT_MIK["name"]


def bekle(ms):
    """QTest.qWait arka plan iş parçacıklarını durdurduğu için gerçek olay döngüsü kullanılır."""
    dongu = QEventLoop()
    QTimer.singleShot(ms, dongu.quit)
    dongu.exec()


class Arayuz(unittest.TestCase):
    def setUp(self):
        self.komutlar, self.eq = [], []
        self.k = tempfile.TemporaryDirectory()
        self.addCleanup(self.k.cleanup)
        self.p = Pencere(durum_al=lambda: self.durum([HOPARLOR]), uygula=self.komutlar.append, izle=False,
                         eq_baslat=self.eq_baslat, ayarlar=Ayarlar(Path(self.k.name) / "a.json"))
        self.addCleanup(self.p.close)

    def eq_baslat(self, cihaz, metin):
        self.eq.append(cihaz)
        return SahteSurec()

    def durum(self, c=(), g=(), k=()):
        return coz(dokum(c, g, k), {})

    def test_mikrofonlu_kulaklik_kabloyla_baglanir(self):
        self.p.goster(self.durum([BT_CIKIS, HOPARLOR], [BT_MIK, DAHILI_MIK], [BT_KART, kart(44)]))
        self.assertEqual(len(self.p.kartlar), 4)
        self.assertEqual(len([w for w in self.p._ic.findChildren(Kablo) if not w.isHidden()]), 1)

    def test_kulaklik_yoksa_dinleme_kapali(self):
        self.p.goster(self.durum([HOPARLOR], [DAHILI_MIK]))
        self.assertFalse(self.p.kartlar["mik1"].dinle.isEnabled())
        self.p.goster(self.durum([HOPARLOR, BT_CIKIS], [DAHILI_MIK], [BT_KART]))
        self.assertTrue(self.p.kartlar["mik1"].dinle.isEnabled())

    def test_guncelleme_komut_gondermez(self):
        self.p.goster(self.durum([HOPARLOR]))
        self.p.goster(self.durum([dict(HOPARLOR, volume=dugum("x", "x", ses=(30, 30))["volume"])]))
        bekle(120)
        self.assertEqual(self.p.kartlar["hop"].ses.value(), 30)
        self.assertEqual(self.komutlar, [])

    def test_surgu_yalniz_son_degeri_gonderir(self):
        self.p.goster(self.durum([HOPARLOR]))
        for v in (60, 65, 70):
            self.p.kartlar["hop"].ses.setValue(v)
        bekle(120)
        self.assertEqual(self.komutlar, [["set-sink-volume", "hop", "70%", "70%"]])

    def test_bluetooth_mikrofon_acma_dugmesi(self):
        self.p.goster(self.durum([BT_CIKIS], [], [BT_KART]))
        self.p.kartlar[BT_AD].profil.click()
        bekle(120)
        self.assertEqual(self.komutlar, [["set-card-profile", "kart90", "headset-head-unit"]])

    def test_basarisiz_komut_hatayi_gosterir(self):
        def patla(_):
            raise RuntimeError("olmadı")
        self.p._uygula = patla
        self.p.goster(self.durum([HOPARLOR]))
        self.p.kartlar["hop"].ses.setValue(90)
        bekle(150)
        self.assertEqual(self.p.hata.text(), "olmadı")
        self.assertFalse(self.p.hata.isHidden())

    def uygulamali(self, *calan):
        self.p.goster(coz(uygulama_dokumu(calan, (), [dict(HOPARLOR, index=5), dict(BT_CIKIS, index=6)]), {}))
        return self.p.calan_panel.satirlar

    def test_uygulama_acilinca_cihaz_kartlari_yeniden_kurulmaz(self):
        self.uygulamali()
        kart_once = self.p.kartlar["hop"]
        self.assertEqual(len(self.uygulamali(akis(3, "Zen", 5))), 1)
        self.assertIs(self.p.kartlar["hop"], kart_once)
        self.assertEqual(len(self.uygulamali()), 0)

    def test_uygulama_sesi_ve_tasima(self):
        satir, = self.uygulamali(akis(3, "Zen", 5)).values()
        self.assertEqual(satir.hedef.currentData(), "hop")
        satir.ses.setValue(25)
        satir.hedef.setCurrentIndex(satir.hedef.findData(BT_AD))
        satir.hedef.activated.emit(satir.hedef.currentIndex())
        bekle(120)
        self.assertEqual(self.komutlar, [["set-sink-input-volume", "3", "25%"], ["move-sink-input", "3", BT_AD]])

    def test_kapanmis_uygulamaya_komut_hata_gostermez(self):
        def yok(_):
            raise RuntimeError("Failure: No such entity")
        self.p._uygula = yok
        satir, = self.uygulamali(akis(3, "Zen", 5)).values()
        satir.ses.setValue(25)
        bekle(150)
        self.assertTrue(self.p.hata.isHidden())

    def test_ekolayzer_acma_hazir_ayar_ve_kayit(self):
        self.p.goster(self.durum([HOPARLOR]))
        k = self.p.kartlar["hop"].eq
        self.assertEqual(self.eq, [])
        k.acik.click()
        self.assertEqual(self.eq, ["hop"])
        k.hazir.setCurrentText("Oyun")
        k.hazir.textActivated.emit("Oyun")
        self.assertEqual([b.value() for b in k.bantlar], HAZIR["Oyun"])
        k.bantlar[0].setValue(9)
        self.assertEqual(k.hazir.currentText(), "Özel")
        self.p.close()
        a = Ayarlar(Path(self.k.name) / "a.json").ekolayzer()["hop"]
        self.assertEqual((a.acik, a.hazir, a.kazanclar), (True, "Özel", [9] + HAZIR["Oyun"][1:]))

    def test_mikrofonda_ekolayzer_yok(self):
        self.p.goster(self.durum([], [DAHILI_MIK]))
        self.assertIsNone(self.p.kartlar["mik1"].eq)

    def test_gurultu_engelleme_acma(self):
        self.p.goster(self.durum([], [DAHILI_MIK]))
        g = self.p.kartlar["mik1"].gurultu
        g.kurulu_goster(True)
        g.acik.click()
        self.assertEqual(self.eq, ["mik1"])
        self.assertTrue(self.p._ge.ayarlar["mik1"].acik)

    def test_ses_degistirici_dugmeleri(self):
        self.p.goster(self.durum([], [DAHILI_MIK]))
        g = self.p.kartlar["mik1"].gurultu
        g.ses_durumu("")
        self.assertEqual(list(g.sesler), ["Kendi sesim", "Kalın", "İnce", "Robot", "Telsiz"])
        g.sesler["Robot"].click()
        self.assertEqual(self.p._ge.ayarlar["mik1"].ses, "Robot")
        self.assertEqual([a for a, b in g.sesler.items() if b.isChecked()], ["Robot"])
        g.ses_durumu("gcc paketini kur")
        self.assertFalse(g.sesler["Kalın"].isEnabled())
        self.assertIn("gcc", g.ses_uyari.text())

    def test_acilista_kendi_sesinle_baslar(self):
        a = Ayarlar(Path(self.k.name) / "b.json")
        a.kaydet(gurultu={"mik1": GurultuAyar(True, "Güçlü", "Robot")})
        p = Pencere(izle=False, ayarlar=a, eq_baslat=self.eq_baslat)
        self.addCleanup(p.cik)
        self.assertEqual(p._ge.ayarlar["mik1"], GurultuAyar(True, "Güçlü"))

    def test_eklenti_yoksa_gurultu_engelleme_kapali(self):
        self.p.goster(self.durum([], [DAHILI_MIK]))
        g = self.p.kartlar["mik1"].gurultu
        g.kurulu_goster(False)
        self.assertFalse(g.acik.isEnabled())
        self.assertIn("noise-suppression-for-voice", g.toolTip())

    def test_profil_kaydet_uygula_sil(self):
        d = coz(dokum([HOPARLOR], [DAHILI_MIK]), {"default_sink_name": "hop", "default_source_name": "mik1"})
        self.p.goster(d)
        eq = self.p.kartlar["hop"].eq
        self.p.profil_uygula("Oyun")
        self.assertEqual((eq.acik.isChecked(), eq.hazir.currentText()), (True, "Oyun"))
        self.assertEqual(self.p.profil.currentText(), "Oyun")
        self.assertTrue(self.p.profil_kaydet("Gece"))
        self.assertFalse(self.p.profil_kaydet("Oyun"))
        self.assertFalse(self.p.profil_kaydet("  "))
        eq.acik.click()
        self.assertEqual(self.p.profil.currentIndex(), -1)
        self.p.profil_uygula("Gece")
        self.assertTrue(eq.acik.isChecked())
        bekle(120)
        self.assertIn(["set-default-sink", "hop"], self.komutlar)
        self.p.profil_sil("Gece")
        self.assertEqual(self.p.profil.findText("Gece"), -1)

    def test_kulaklik_efekt_penceresi(self):
        self.p.goster(self.durum([HOPARLOR]))
        k = self.p.kartlar["hop"]
        k.efekt_d.click()
        w = self.p.acilir
        self.assertEqual(list(w.satirlar), ["dengele", "sinirla", "bas", "crossfeed"])
        w.satirlar["bas"][0].click()
        w.satirlar["bas"][1].setValue(80)
        self.assertEqual(self.p._eq.ayarlar["hop"].efektler["bas"], [True, 80])
        self.assertEqual(k.efekt_d.text(), "Efektler (1)")
        k.eq.acik.click()  # ekolayzer değişince efektler kaybolmamalı
        self.assertEqual(self.p._eq.ayarlar["hop"].efektler["bas"], [True, 80])
        self.p.goster(self.durum())
        self.assertIsNone(self.p.acilir)

    def test_mikrofon_efekt_penceresi(self):
        self.p.goster(self.durum([], [DAHILI_MIK]))
        k = self.p.kartlar["mik1"]
        k.efekt_d.click()
        self.assertEqual(self.p.acilir.satirlar["yanki"][1], None)
        self.p.acilir.satirlar["yanki"][0].click()
        k.gurultu.sesler["Robot"].click()
        a = self.p._ge.ayarlar["mik1"]
        self.assertEqual((a.ses, a.efektler["yanki"][0]), ("Robot", True))

    def test_ses_paneli(self):
        self.p.goster(coz(dokum([HOPARLOR], [DAHILI_MIK]), {"default_source_name": "mik1", "default_sink_name": "hop"}))
        surecler = []
        self.p._surec = lambda k: surecler.append(k) or SahteQ()
        self.p.kartlar["mik1"].panel_d.click()
        self.assertTrue(self.p._ge.ayarlar["mik1"].panel)
        self.assertEqual(self.eq, ["mik1"])
        self.p.acilir.dugmeler["Doğru"].click()
        self.assertEqual(self.p._panel._sira, 1)
        self.assertIn("hop", surecler[0])
        yol = self.p._panel.yol
        self.p.cik()
        self.assertFalse(yol.exists())

    def test_ses_bul_dugmesi_freesound_acar(self):
        w = PanelPenceresi(self.p, "mik1")
        self.addCleanup(w.close)
        with mock.patch("kulak.acilir.QDesktopServices.openUrl") as ac:
            w.bul.click()
        adres = ac.call_args.args[0]
        self.assertEqual((adres.scheme(), adres.host()), ("https", "freesound.org"))
        self.assertIn("Creative+Commons+0", adres.toString())

    def test_sohbet_dengesi(self):
        satir = self.uygulamali(akis(3, "Oyun", 5, ses=(80, 80)), akis(4, "Discord", 5, ses=(60, 60)))
        self.p.denge_kaydir.setValue(50)
        bekle(120)
        self.assertIn(["set-sink-input-volume", "3", "40%"], self.komutlar)
        next(v for k, v in satir.items() if "Oyun" in k).sohbet.click()
        bekle(120)
        self.assertIn(["set-sink-input-volume", "3", "80%"], self.komutlar)
        self.assertEqual(Ayarlar(Path(self.k.name) / "a.json").sohbet(), {"Oyun": True})
        self.p.denge_kaydir.setValue(4)  # ortaya yakınken ortaya oturur
        self.assertEqual(self.p.denge_kaydir.value(), 0)

    def test_sohbet_surgusunun_tutamagi_gorunur(self):
        self.uygulamali(akis(3, "Oyun", 5))
        self.p.show()
        bekle(50)
        s = self.p.denge_kaydir
        r = s.grab().toImage()
        orta = r.pixelColor(r.width() // 2, r.height() // 2)
        kenar = r.pixelColor(r.width() // 4, r.height() // 2)
        self.assertNotEqual(orta, kenar)

    def test_cikista_sohbet_dengesi_geri_alinir(self):
        self.uygulamali(akis(3, "Oyun", 5, ses=(80, 80)))
        self.p.denge_kaydir.setValue(50)
        bekle(120)
        self.p.cik()
        self.assertEqual(self.komutlar[-1], ["set-sink-input-volume", "3", "80%"])


class SahteQ:
    class _Sinyal:
        def connect(self, _):
            pass

    finished = readyReadStandardOutput = _Sinyal()
    blockSignals = lambda self, _: None
    kill = deleteLater = lambda self: None
    waitForFinished = lambda self, _: True


if __name__ == "__main__":
    unittest.main()
