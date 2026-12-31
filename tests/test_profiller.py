import tempfile
import unittest
from pathlib import Path

from kulak.ayarlar import Ayarlar
from kulak.cozumleyici import coz
from kulak.ekolayzer import HAZIR, EkAyar
from kulak.gurultu import GurultuAyar
from kulak.profiller import HAZIR_PROFILLER, hazir_profil, komutlar, yakala
from tests.ornekler import *

DURUM = coz(dokum([HOPARLOR, JAK_KULAKLIK], [DAHILI_MIK, JAK_MIK], [kart(44)]),
            {"default_sink_name": "jak", "default_source_name": "mik2"})
EQ = {"jak": EkAyar(True, "Oyun", HAZIR["Oyun"])}
GE = {"mik2": GurultuAyar(True, "Güçlü")}


class Profiller(unittest.TestCase):
    def test_yakala_ve_uygula(self):
        p = yakala(DURUM, EQ, GE)
        self.assertEqual((p.cikis, p.giris), ("jak", "mik2"))
        k = komutlar(p, DURUM)
        self.assertIn(["set-default-sink", "jak"], k)
        self.assertIn(["set-default-source", "mik2"], k)
        self.assertIn(["set-sink-volume", "hop", "50%", "50%"], k)
        self.assertEqual((p.ekolayzer["jak"], p.gurultu["mik2"]), (EQ["jak"], GE["mik2"]))

    def test_kapali_filtreler_de_kaydedilir(self):
        p = yakala(DURUM, {}, {})
        self.assertEqual({c: a.acik for c, a in p.ekolayzer.items()}, {"jak": False, "hop": False})
        self.assertEqual({c: a.acik for c, a in p.gurultu.items()}, {"mik1": False, "mik2": False})

    def test_takili_olmayan_cihaz_atlanir(self):
        k = komutlar(yakala(DURUM, EQ, GE), coz(dokum([HOPARLOR]), {}))
        self.assertEqual(k, [["set-sink-volume", "hop", "50%", "50%"]])

    def test_yakalanan_profil_sonraki_degisiklikten_etkilenmez(self):
        eq = {"jak": EkAyar(True, "Özel", [1] * 10)}
        p = yakala(DURUM, eq, {})
        eq["jak"].kazanclar[0] = 9
        self.assertEqual(p.ekolayzer["jak"].kazanclar[0], 1)

    def test_hazir_profil_kullanilan_cihaza_uygulanir_sese_dokunmaz(self):
        self.assertEqual(list(HAZIR_PROFILLER), ["Oyun", "Toplantı", "Müzik"])
        p = hazir_profil("Toplantı", DURUM)
        self.assertEqual(p.ekolayzer, {"jak": EkAyar(True, "Konuşma", HAZIR["Konuşma"])})
        self.assertEqual(p.gurultu, {"mik2": GurultuAyar(True, "Güçlü")})
        self.assertEqual(p.sesler, {})
        self.assertFalse(hazir_profil("Müzik", DURUM).gurultu["mik2"].acik)

    def test_kaydet_oku_ve_bozuk_kayit(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "a.json"
            p = yakala(DURUM, EQ, GE)
            Ayarlar(yol).kaydet(profiller={"Akşam": p}, gurultu=GE)
            self.assertEqual(Ayarlar(yol).profiller(), {"Akşam": p})
            self.assertEqual(Ayarlar(yol).gurultu(), GE)
            for bozuk in ('{"profiller": {"x": 3, "y": {"sesler": {"a": ["b", 1]}}}}', '{"profiller": 5, "gurultu": {"m": 1}}'):
                yol.write_text(bozuk)
                self.assertEqual((Ayarlar(yol).profiller(), Ayarlar(yol).gurultu()), ({}, {}))


if __name__ == "__main__":
    unittest.main()
