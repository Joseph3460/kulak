"""Windows'ta filtreleri Equalizer APO'ya bağlayan kısım. Eklentiyle birlikte deneme için KULAK_VST gerekir."""

import array
import tempfile
import unittest
from pathlib import Path

from kulak import windows_filtre as wf
from kulak.cozumleyici import Durum
from kulak.ekolayzer import EkAyar
from kulak.gurultu import GurultuAyar
from kulak.windows_model import durum_kur
from tests.test_windows import ham

K1, K2, M1 = ("{0.0.%d.00000000}.{%s}" % (y, g) for y, g in (
    (0, "11111111-1111-1111-1111-111111111111"), (0, "22222222-2222-2222-2222-222222222222"),
    (1, "33333333-3333-3333-3333-333333333333")))
ILK_AYAR = b"Preamp: -6 dB\r\nInclude: example.txt\r\nGraphicEQ: 25 0; 40 0; 16000 0"


def durum(*kimlikler):
    return durum_kur([ham(k, "Kulaklık", 3, "USB", cikis=k is not M1, sesler=(50, 50) if k is not M1 else (50,))
                      for k in kimlikler], [])


class SahteApo:
    def __init__(self, klasor):
        self.ayar_klasoru = klasor
        self.acik = {K1, K2, M1}
        self.yeni = set()

    def durum(self, cihaz):
        return wf.YENIDEN if cihaz in self.yeni else "" if cihaz in self.acik else wf.AC


class Baglanti(unittest.TestCase):
    def setUp(self):
        k = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(k.cleanup)
        self.k = Path(k.name)
        (self.k / "apo").mkdir()
        (self.k / "kaynak.dll").write_bytes(b"dll")
        self.ayar = self.k / "apo" / "config.txt"
        self.ayar.write_bytes(ILK_AYAR)
        self.b = self.kur()

    def kur(self):
        b = wf.Baglanti(SahteApo(self.k / "apo"), self.k / "veri", self.k / "kaynak.dll")
        self.addCleanup(b.kapat)
        b.hazirla()
        self.eq, self.ge = wf.WindowsFiltre(b, True), wf.WindowsFiltre(b, False)
        return b

    def kulak_txt(self):
        return (self.k / "apo" / "kulak.txt").read_text()

    def test_ayar_dosyasi(self):
        self.eq.denkle(durum(K1, M1))
        self.ge.denkle(durum(K1, M1))
        metin = self.kulak_txt()
        self.assertEqual(metin.count("VSTPlugin:"), 4)
        self.assertIn("Device: {11111111-1111-1111-1111-111111111111}\n", metin)
        self.assertIn(f'Library "{self.b.eklenti}" Yuva ', metin)
        self.assertEqual(self.b.eklenti.read_bytes(), b"dll")

    def test_ilk_ayardaki_kisma_kapatilir_yedegi_kalir(self):
        self.eq.denkle(durum(K1))
        satirlar = self.ayar.read_text().split("\n")
        self.assertEqual(satirlar[0].strip(), "Include: kulak.txt")
        self.assertTrue(all(s.startswith("# ") for s in satirlar[1:] if s.strip()))
        self.assertEqual((self.k / "apo" / wf.YEDEK).read_bytes(), ILK_AYAR)

    def test_kullanicinin_ayari_korunur(self):
        kendi = "\ufeffPreamp: -3 dB\r\n# notum: şu\r\n".encode()
        self.ayar.write_bytes(kendi)
        for _ in range(2):
            self.kur()
            self.eq.denkle(durum(K1))
        yeni = self.ayar.read_bytes()
        self.assertEqual(yeni, "\ufeffInclude: kulak.txt\r\nPreamp: -3 dB\r\n# notum: şu\r\n".encode())

    def test_yuvalar_acilista_degismez(self):
        self.eq.denkle(durum(K2, K1))
        once = self.kulak_txt()
        self.b.kapat()
        self.kur()
        self.eq.denkle(durum(K1))
        self.assertEqual(self.kulak_txt(), once)

    def test_degerler(self):
        self.eq.ayarla(K1, EkAyar(True, "Özel", [6] + [0] * 9, {"bas": [True, 40], "sinirla": [False, 90]}))
        self.eq.denkle(durum(K1))
        y = self.b.oku(K1)
        self.assertEqual(y[wf.EQ], 1)
        self.assertLess(y[wf.ON], -5)
        self.assertEqual(list(y[wf.BANT:wf.BANT + 2]), [6, 0])
        self.assertAlmostEqual(y[wf.BAS], .4, 5)
        self.assertEqual((y[wf.SINIRLA], y[wf.GIRIS]), (0, 0))
        self.ge.ayarla(M1, GurultuAyar(True, "Güçlü", "İnce", {"kompresor": [True, 50], "yanki": [True, 50]}, True))
        self.ge.denkle(durum(K1, M1))
        y = self.b.oku(M1)
        self.assertEqual([y[i] for i in (wf.PERDE, wf.ROBOT, wf.RNN, wf.VAD, wf.KOMPRESOR, wf.YANKI, wf.PANEL, wf.GIRIS)],
                         [7, 0, 1, 80, .5, .5, 1, 1])

    def test_kapaninca_eklenti_devre_disi_kalir(self):
        self.eq.ayarla(K1, EkAyar(True))
        self.eq.denkle(durum(K1))
        self.assertGreater(self.b.kalp(), 0)
        self.b.kapat()
        self.b.kapat()
        alan = self.b.eklenti.with_name("alan.bin").read_bytes()
        self.assertEqual(alan[8:12], bytes(4))
        self.b = self.kur()
        self.assertGreater(self.b.kalp(), 0)
        self.assertEqual(set(self.b.alan_yuvalari()), {0.0})

    def test_sorunlar(self):
        self.b.apo.acik = {K1}
        self.b.apo.yeni = {K2}
        self.assertEqual([self.b.sorun(c) for c in (K1, K2, M1)], ["", wf.YENIDEN, wf.AC])
        self.b.apo.ayar_klasoru = None
        self.assertEqual(self.b.sorun(K1), wf.KUR)
        self.assertEqual(self.eq.denkle(durum(K1)), [])
        self.assertFalse(self.eq.basarisiz())

    def test_yazilamayan_ayar_bildirilir(self):
        self.ayar.unlink()
        self.ayar.mkdir()
        self.eq.denkle(durum(K1))
        self.assertTrue(self.eq.basarisiz())

    def test_ayni_boyda_baska_eklenti_kabul_edilmez(self):
        self.b.kapat()
        self.b.eklenti.write_bytes(b"kot")
        self.b = self.kur()
        self.assertEqual(self.b.eklenti.read_bytes(), b"dll")

    def test_hazirlanmadan_hicbir_sey_yazilmaz(self):
        b = wf.Baglanti(SahteApo(self.k / "apo"), self.k / "veri2", self.k / "kaynak.dll")
        wf.WindowsFiltre(b, True).denkle(durum(K1))
        self.assertFalse((self.k / "apo" / "kulak.txt").exists())
        self.assertFalse((self.k / "veri2").exists())


from tests.test_vst import VST, Vst as _Vst, guc, ton  # noqa: E402


@unittest.skipUnless(VST, "KULAK_VST verilmedi")
class EklentiyleBirlikte(Baglanti):
    """Python'un yazdığını gerçek eklenti okur."""

    def setUp(self):
        super().setUp()
        import ctypes as c
        from tests.test_vst import DAGIT, Etki
        self.b.kapat()
        self.b = wf.Baglanti(SahteApo(self.k / "apo"), self.k / "gercek", Path(VST))
        self.addCleanup(self.b.kapat)
        self.b.hazirla()
        self.eq, self.ge = wf.WindowsFiltre(self.b, True), wf.WindowsFiltre(self.b, False)
        self.kit = c.CDLL(str(self.b.eklenti))
        self.kit.VSTPluginMain.restype = c.POINTER(Etki)
        self.kanal = 2
        self._b = DAGIT(lambda e, op, i, *_: int(i >= self.kanal) if op == 4 else 0)

    alan, acik = lambda self, *_: None, 1
    ac, isle = _Vst.ac, _Vst.isle

    def test_ekolayzer_ve_panel_uctan_uca(self):
        self.eq.ayarla(K1, EkAyar(True, "Özel", [0] * 5 + [-12] + [0] * 4))
        self.ge.ayarla(M1, GurultuAyar(panel=True))
        for f in (self.eq, self.ge):
            f.denkle(durum(K1, M1))
        e, m = self.ac(self.b.yuva(K1)), self.ac(self.b.yuva(M1), 16000, 1)
        x = ton(1000, 24000)
        self.assertAlmostEqual(guc(self.isle(e, x, x)[0][9600:]) / guc(x), 10 ** (-12 / 20), delta=.02)
        self.isle(m, [0.0] * 960)
        self.b.panel.cal(array.array("f", ton(400, 48000, g=.5)))
        y = self.isle(m, [0.0] * 16000)[0]  # 16 kHz mikrofonda da ses kendi hızında çalar
        gecis = sum(a < 0 <= b for a, b in zip(y, y[1:]))
        self.assertAlmostEqual(gecis, 396, delta=2)  # 33 tam blok = 0,99 sn


del _Vst
for _ad in [a for a in dir(Baglanti) if a.startswith("test_")]:
    setattr(EklentiyleBirlikte, _ad, None)  # yalnızca kendi testi

if __name__ == "__main__":
    unittest.main()
