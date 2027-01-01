"""Tuş atama: hangi tuşlar kabul edilir, çakışmalar ve kalıcılık."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QMessageBox

from kulak import panel_sesleri, sistem, tuslar
from kulak.arayuz import Pencere
from kulak.ayarlar import Ayarlar
from kulak.panel import Panel
from kulak.tuslar import CIKIS, DUR, MIKROFON, Kisayollar, coz, ses_eylemi, yazi
from kulak.windows_model import durum_kur
from tests.test_windows import DIZI, HOPARLOR

K, M = Qt.Key, Qt.KeyboardModifier
C, S, A, W = M.ControlModifier, M.ShiftModifier, M.AltModifier, M.MetaModifier


class Cozum(unittest.TestCase):
    def ad(self, *a, **k):
        return coz(*a, **k)[0]

    def test_kabul_edilenler(self):
        for olay, ad in (((K.Key_M, W | S), "Meta+Shift+M"), ((K.Key_F9, M.NoModifier), "F9"),
                         ((K.Key_1, C | M.KeypadModifier), "Ctrl+Num+1"), ((K.Key_Pause, M.NoModifier), "Pause"),
                         ((K.Key_Left, C | A), "Ctrl+Alt+Left")):
            self.assertEqual(self.ad(*olay), ad)

    def test_degistirici_tek_basina_beklenir(self):
        self.assertEqual(coz(K.Key_Control, C), (None, ""))

    def test_yazi_tusu_tek_basina_reddedilir(self):
        for olay in ((K.Key_A, M.NoModifier), (K.Key_A, S), (K.Key_Space, M.NoModifier), (K.Key_1, M.KeypadModifier),
                     (K.Key_Return, M.NoModifier), (K.Key_Left, M.NoModifier)):
            ad, sorun = coz(*olay)
            self.assertIsNone(ad)
            self.assertIn("Ctrl", sorun)

    def test_windowsta_altgr_yazisi_reddedilir(self):
        self.assertIsNone(self.ad(K.Key_At, C | A, "@", 0x51, True))
        self.assertEqual(self.ad(K.Key_F5, C | A, "", 0x74, True), "Ctrl+Alt+F5")

    def test_shift_ve_rakam(self):
        self.assertEqual(self.ad(K.Key_Exclam, C | S, "!", 0x31, True), "Ctrl+Shift+1")  # Windows fiziksel tuşa bakar
        if sys.platform != "win32":
            self.assertEqual(self.ad(K.Key_Exclam, C | S), "Ctrl+!")  # KDE üretilen karaktere bakar

    def test_windows_kodlari(self):
        for ad, kod in (("Ctrl+Shift+F9", (6, 0x78)), ("Ctrl+Num+1", (2, 0x61)), ("Meta+A", (8, 0x41)),
                        ("Ctrl+Alt+Left", (3, 0x25)), ("Pause", (0, 0x13))):
            self.assertEqual(tuslar.windows_kodu(ad), kod)


class Sahte(Kisayollar):
    """İşletim sistemi yerine geçer; `dolu` tuşlar başka programındır."""

    varsayilan = "Meta+Shift+M"
    dolu = {"Meta+L": "KWin"}

    def _baslat(self):
        self.bagli = {}
        return True

    def _bagla(self, eylem, tus):
        if tus in self.dolu:
            return False
        self.bagli[eylem] = tus
        return True

    def _birak(self, eylem):
        self.bagli.pop(eylem, None)

    def _sahibi(self, tus):
        return self.dolu.get(tus, "")


class Atama(unittest.TestCase):
    def setUp(self):
        self.kayit = []
        self.k = self.kur({})

    def kur(self, atamalar):
        k = Sahte()
        k.degisti.connect(lambda: self.kayit.append(dict(k.tuslar)))
        k.kaydol(atamalar)
        return k

    def test_ilk_acilista_yalniz_mikrofonun_tusu_var(self):
        self.assertEqual(self.k.tuslar, {MIKROFON: "Meta+Shift+M"})

    def test_ata_ve_kaldir(self):
        self.assertEqual(self.k.ata(CIKIS, "Ctrl+F8"), (True, ""))
        self.assertEqual(self.k.bagli[CIKIS], "Ctrl+F8")
        self.assertEqual(self.k.ata(CIKIS, ""), (True, ""))
        self.assertNotIn(CIKIS, self.k.bagli)

    def test_kaldirilan_mikrofon_tusu_acilista_geri_gelmez(self):
        self.k.ata(MIKROFON, "")
        self.assertEqual(self.kur(self.kayit[-1]).bagli, {})

    def test_baska_programin_tusu_verilmez_eskisi_kalir(self):
        tamam, mesaj = self.k.ata(MIKROFON, "Meta+L")
        self.assertFalse(tamam)
        self.assertIn("KWin", mesaj)
        self.assertEqual(self.k.bagli, {MIKROFON: "Meta+Shift+M"})

    def test_kulaktaki_cakisma_yenisine_gecer(self):
        alkis = ses_eylemi("Alkış")
        tamam, mesaj = self.k.ata(alkis, "Meta+Shift+M")
        self.assertTrue(tamam)
        self.assertIn("Mikrofonu sustur", mesaj)
        self.assertEqual(self.k.bagli, {alkis: "Meta+Shift+M"})
        self.assertEqual(self.k.tuslar[MIKROFON], "")

    def test_yazilisi_farkli_ayni_tus_cakisir(self):
        self.k.ata(CIKIS, "Ctrl+Meta+A")
        self.assertIn("Kulaklığı", self.k.ata(DUR, "Meta+Ctrl+A")[1])

    def test_kayit_sirasinda_duraklar(self):
        self.k.ata(DUR, "F7")
        self.k.duraklat(True)
        self.assertEqual(self.k.bagli, {})
        self.k.duraklat(False)
        self.assertEqual(self.k.bagli, {MIKROFON: "Meta+Shift+M", DUR: "F7"})

    def test_duraklamisken_atanan_bir_kez_baglanir(self):
        self.k.duraklat(True)
        self.assertTrue(self.k.ata(DUR, "F7")[0])
        self.k.duraklat(False)
        self.assertEqual(self.k.bagli, {MIKROFON: "Meta+Shift+M", DUR: "F7"})

    def test_bozuk_kayit_atlanir(self):
        k = self.kur({MIKROFON: 5, CIKIS: "F6", "ses:X": None})
        self.assertEqual(k.bagli, {MIKROFON: "Meta+Shift+M", CIKIS: "F6"})


class Pencerede(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.panel_hazir = True
        panel = Panel(Path(k.name) / "panel")
        self.addCleanup(panel.kapat)
        for hedef, ad, deger in ((panel_sesleri, "veri_klasoru", lambda: Path(k.name)),
                                 (sistem, "panel_ac", lambda _: panel if self.panel_hazir else None)):
            y = mock.patch.object(hedef, ad, deger)
            y.start()
            self.addCleanup(y.stop)
        self.ayarlar = Ayarlar(Path(k.name) / "a.json")
        self.k = Sahte()
        self.p = self.pencere()
        self.p.goster(durum_kur([HOPARLOR, DIZI], []))

    def pencere(self):
        p = Pencere(durum_al=lambda: None, uygula=lambda _: None, izle=False, ayarlar=self.ayarlar,
                    eq_baslat=lambda *_: mock.Mock(calisiyor=True))
        self.addCleanup(p.cik)
        p.kisayollari_bagla(self.k)
        return p

    def ac(self):
        self.p.kisayol_d.click()
        return self.p.acilir

    def bas(self, dugme, tus, d=M.NoModifier, yazi=""):
        for tur in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            QApplication.sendEvent(dugme, QKeyEvent(tur, tus, d, yazi))

    def test_tusa_basip_atanir_ve_saklanir(self):
        w = self.ac()
        d = w.satirlar[CIKIS].dugme
        self.assertEqual(d.text(), "Tuş ata")
        d.click()
        self.assertEqual(self.k.bagli, {})  # beklerken eski kısayol çalışmaz
        self.bas(d, K.Key_Control)  # Qt, basılan değiştiriciyi kendisi ekler
        self.assertEqual(d.text(), "Ctrl+…")
        self.bas(d, K.Key_F8, C)
        self.assertEqual(d.text(), "Ctrl+F8")
        self.assertEqual(self.k.bagli, {MIKROFON: "Meta+Shift+M", CIKIS: "Ctrl+F8"})
        self.assertEqual(Ayarlar(self.ayarlar.yol).tuslar(), {MIKROFON: "Meta+Shift+M", CIKIS: "Ctrl+F8"})

    def test_vazgecme_silme_ve_uyari(self):
        w = self.ac()
        s = w.satirlar[MIKROFON]
        s.dugme.click()
        self.bas(s.dugme, K.Key_A, yazi="a")
        self.assertIn("Ctrl", w.mesaj.text())
        self.bas(s.dugme, K.Key_L, W)
        self.assertIn("KWin", w.mesaj.text())
        self.assertEqual(s.dugme.text(), yazi("Meta+Shift+M"))
        s.dugme.click()
        self.bas(s.dugme, K.Key_Escape)
        self.assertEqual(self.k.bagli, {MIKROFON: "Meta+Shift+M"})
        self.assertTrue(w.isVisible())
        s.kaldir.click()
        self.assertEqual((self.k.bagli, s.dugme.text(), s.kaldir.isEnabled()), ({}, "Tuş ata", False))

    def test_pencere_kapaninca_beklemez(self):
        w = self.ac()
        w.satirlar[CIKIS].dugme.click()
        w.close()
        self.assertEqual(self.k.bagli, {MIKROFON: "Meta+Shift+M"})

    def test_tasinan_tus_iki_satirda_da_guncellenir(self):
        w = self.ac()
        e = ses_eylemi("Alkış")
        w.satirlar[e].dugme.click()
        self.bas(w.satirlar[e].dugme, K.Key_M, W | S)
        self.assertEqual((w.satirlar[e].dugme.text(), w.satirlar[MIKROFON].dugme.text()), (yazi("Meta+Shift+M"), "Tuş ata"))
        self.assertIn("tuşsuz", w.mesaj.text())

    def test_ses_tusu_pencere_acilmadan_calar(self):
        e = ses_eylemi("Alkış")
        self.assertFalse(self.p.kartlar["d"].gurultu.panel)
        self.k.ata(e, "Ctrl+F1")
        self.assertTrue(self.p.kartlar["d"].gurultu.panel)  # ilk basışta gecikmesin
        with mock.patch.object(self.p._panel, "cal") as cal, mock.patch.object(self.p, "_surec"):
            self.k.basildi.emit(e)
            self.assertEqual((len(cal.call_args[0][0]) > 48000, cal.call_args[0][1]), (True, .6))
        with mock.patch.object(self.p._panel, "dur") as dur:
            self.k.basildi.emit(DUR)
            dur.assert_called()

    def test_filtre_sonradan_hazir_olunca_ses_tusu_da_hazirlanir(self):
        self.panel_hazir = False  # Windows'ta ilk açılış
        self.k.ata(ses_eylemi("Alkış"), "Ctrl+F1")
        self.assertFalse(self.p.kartlar["d"].gurultu.panel)
        self.panel_hazir = True
        self.p._ses_durumu("")
        self.assertTrue(self.p.kartlar["d"].gurultu.panel)

    def test_panel_duzeyi_tusta_da_gecerli(self):
        self.p._panel_ac("d")
        self.p.acilir.guc.setValue(30)
        self.p.acilir.bana.setChecked(False)
        self.assertEqual(self.pencere()._panel_ayari(), (30, False))

    def test_silinen_sesin_tusu_da_gider(self):
        (Path(panel_sesleri.veri_klasoru()) / "sesler").mkdir()
        (Path(panel_sesleri.veri_klasoru()) / "sesler" / "Miyav.f32").write_bytes(bytes(400))
        e = ses_eylemi("Miyav")
        self.k.ata(e, "Ctrl+F2")
        self.p._panel_ac("d")
        self.assertIn("Ctrl+F2", self.p.acilir.dugmeler["Miyav"].toolTip())
        self.p.acilir.sil.setChecked(True)
        with mock.patch("kulak.acilir.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            self.p.acilir.dugmeler["Miyav"].click()
        self.assertNotIn(e, self.k.tuslar)

    def test_genel_kisayol_yoksa_neden_yazar(self):
        self.k.calisiyor, self.k.nerede = False, "Yalnızca KDE'de çalışır."
        w = self.ac()
        self.assertIn("KDE", w.mesaj.text())
        self.assertFalse(w.satirlar[MIKROFON].dugme.isEnabled())


@unittest.skipUnless(sys.platform == "win32", "Windows gerekir")
class Windows(unittest.TestCase):
    def test_birden_cok_tus(self):
        import ctypes
        from kulak import sistem
        from tests.test_windows import bekle
        k, geldi = sistem.Kisayol("deneme"), []
        k.basildi.connect(geldi.append)
        self.assertTrue(k.kaydol({}))
        self.assertEqual(k.tuslar, {MIKROFON: "Ctrl+Shift+F9"})
        self.assertEqual(k.ata(ses_eylemi("Alkış"), "Ctrl+Num+1"), (True, ""))
        self.assertFalse(k.ata(DUR, "Meta+L")[0])  # Windows'un kendi tuşu
        u = ctypes.windll.user32

        def bas(*kodlar):
            for bayrak in (0, 2):
                for t in kodlar:
                    u.keybd_event(t, 0, bayrak, 0)
            bekle(400)
        bas(0x11, 0x10, 0x78)
        bas(0x11, 0x61)
        self.assertEqual(geldi, [MIKROFON, "ses:Alkış"])
        k.duraklat(True)
        bas(0x11, 0x61)
        k.duraklat(False)
        bas(0x11, 0x61)
        self.assertEqual(geldi, [MIKROFON, "ses:Alkış", "ses:Alkış"])
        k.birak()
        bas(0x11, 0x61)
        self.assertEqual(len(geldi), 3)


if __name__ == "__main__":
    unittest.main()
