"""Tek dosyalık paketin (AppImage) kaynak kurulumdan ayrılan yanları."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kulak import baslangic, eklenti, gurultu, paket


class Paket(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory()
        self.addCleanup(k.cleanup)
        self.k = Path(k.name)

    def test_hazir_derlenmis_eklenti_derlemeden_kopyalanir(self):
        hazir = self.k / "paket.so"
        hazir.write_bytes(b"hazir")
        with mock.patch.object(eklenti, "HAZIR", hazir), mock.patch("subprocess.run") as cc:
            yol = eklenti.hazirla(self.k / "veri")
        self.assertEqual(yol.read_bytes(), b"hazir")
        cc.assert_not_called()

    def test_paketteki_rnnoise_sistemde_yoksa_kullanilir(self):
        paketteki = self.k / "librnnoise_ladspa.so"
        ortam = {"LADSPA_PATH": str(self.k / "sistem"), "XDG_DATA_HOME": str(self.k / "veri")}
        with mock.patch.dict(os.environ, ortam), mock.patch.object(gurultu, "PAKETTEKI", paketteki):
            self.assertIsNone(gurultu.eklenti_adi())
            paketteki.write_bytes(b"rnnoise")
            (self.k / "libatomic.so.1").write_bytes(b"atomic")
            yol = self.k / "veri" / "kulak" / "librnnoise_ladspa.so"
            self.assertEqual(gurultu.eklenti_adi(), str(yol))
            self.assertEqual(yol.read_bytes(), b"rnnoise")
            # Temiz Arch ve Fedora'da bu kitaplık kurulu değil
            self.assertEqual(yol.with_name("libatomic.so.1").read_bytes(), b"atomic")
            (self.k / "sistem").mkdir()
            (self.k / "sistem" / "librnnoise_ladspa.so").touch()
            self.assertEqual(gurultu.eklenti_adi(), "librnnoise_ladspa")

    def test_menu_ve_baslangic_appimage_dosyasini_gosterir(self):
        with mock.patch.dict(os.environ, {"APPIMAGE": "/ev/Kulak.AppImage"}):
            baslangic.menuye_ekle(self.k)
            baslangic.ayarla(True, self.k / "a.desktop")
        self.assertIn('Exec="/ev/Kulak.AppImage"\n', (self.k / "applications/kulak.desktop").read_text())
        a = (self.k / "a.desktop").read_text()
        self.assertIn('Exec="/ev/Kulak.AppImage" --gizli\n', a)
        self.assertIn("Icon=kulak\n", a)  # paketin içindeki yol her açılışta değişir

    def test_sistem_araclari_paketin_kitapliklarini_gormez(self):
        with mock.patch.dict(os.environ, {"LD_LIBRARY_PATH": "/paket", "GIO_MODULE_DIR": "/paket/gio"}):
            os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
            paket.ortami_duzelt()
            self.assertNotIn("LD_LIBRARY_PATH", os.environ)
            self.assertNotIn("GIO_MODULE_DIR", os.environ)
        with mock.patch.dict(os.environ, {"LD_LIBRARY_PATH": "/paket", "LD_LIBRARY_PATH_ORIG": "/kullanici"}):
            paket.ortami_duzelt()
            self.assertEqual(os.environ["LD_LIBRARY_PATH"], "/kullanici")


if __name__ == "__main__":
    unittest.main()
